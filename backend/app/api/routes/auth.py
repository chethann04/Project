from datetime import datetime, timezone
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_permissions, user_permissions
from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import enforce_rate_limit
from app.core.security import create_access_token, hash_password, verify_password
from app.models.auth import Role, User
from app.schemas.auth import (
    LoginRequest,
    RoleOut,
    TokenResponse,
    UserCreate,
    UserOut,
    UserUpdate,
)
from app.services.audit import log_audit

router = APIRouter(tags=["Authentication & Users"])


def _to_user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role.name if user.role else "unknown",
        role_display_name=user.role.display_name if user.role else "Unknown",
        permissions=sorted(user_permissions(user)),
        hospital_id=user.hospital_id,
        department_id=user.department_id,
        ward_id=user.ward_id,
        is_active=user.is_active,
        last_login_at=user.last_login_at,
    )


@router.post("/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    settings = get_settings()
    enforce_rate_limit(request, bucket="login", max_requests=settings.LOGIN_RATE_LIMIT_PER_MINUTE)

    user = db.execute(select(User).where(User.email == payload.email.lower())).scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.hashed_password):
        log_audit(
            db,
            user_id=user.id if user else None,
            user_email=payload.email,
            action="LOGIN_FAILED",
            entity_type="auth",
            ip_address=request.client.host if request.client else None,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled. Contact Hospital Administrator.",
        )

    user.last_login_at = datetime.now(timezone.utc)
    role_name = user.role.name if user.role else "user"
    token = create_access_token(subject=str(user.id), role=role_name, extra_claims={"email": user.email})
    log_audit(
        db,
        user_id=user.id,
        user_email=user.email,
        action="USER_LOGIN",
        entity_type="user",
        entity_id=user.id,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(user)
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        user=_to_user_out(user),
    )


@router.post("/auth/logout")
def logout(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    log_audit(
        db,
        user_id=current_user.id,
        user_email=current_user.email,
        action="USER_LOGOUT",
        entity_type="user",
        entity_id=current_user.id,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return {"message": "Logged out successfully."}


@router.get("/auth/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return _to_user_out(current_user)


@router.get("/roles", response_model=List[RoleOut])
def list_roles(
    _user: User = Depends(require_permissions("users:manage")),
    db: Session = Depends(get_db),
):
    roles = db.execute(select(Role).order_by(Role.id)).scalars().all()
    return [
        RoleOut(
            id=r.id,
            name=r.name,
            display_name=r.display_name,
            permissions=sorted([p.code for p in r.permissions]),
        )
        for r in roles
    ]


@router.get("/users", response_model=List[UserOut])
def list_users(
    _user: User = Depends(require_permissions("users:manage")),
    db: Session = Depends(get_db),
):
    users = db.execute(select(User).order_by(User.id)).scalars().all()
    return [_to_user_out(u) for u in users]


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    admin: User = Depends(require_permissions("users:manage")),
    db: Session = Depends(get_db),
):
    existing = db.execute(select(User).where(User.email == payload.email.lower())).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered.")
    role = db.execute(select(Role).where(Role.name == payload.role_name)).scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown role: {payload.role_name}")

    new_user = User(
        email=payload.email.lower(),
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role_id=role.id,
        hospital_id=payload.hospital_id,
        department_id=payload.department_id,
        ward_id=payload.ward_id,
        is_active=True,
    )
    db.add(new_user)
    db.flush()
    log_audit(
        db,
        user_id=admin.id,
        user_email=admin.email,
        action="USER_CREATED",
        entity_type="user",
        entity_id=new_user.id,
        details={"email": new_user.email, "role": role.name},
    )
    db.commit()
    db.refresh(new_user)
    return _to_user_out(new_user)


@router.put("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    payload: UserUpdate,
    admin: User = Depends(require_permissions("users:manage")),
    db: Session = Depends(get_db),
):
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if payload.full_name is not None:
        target.full_name = payload.full_name
    if payload.role_name is not None:
        role = db.execute(select(Role).where(Role.name == payload.role_name)).scalar_one_or_none()
        if not role:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown role: {payload.role_name}")
        target.role_id = role.id
    if payload.department_id is not None:
        target.department_id = payload.department_id
    if payload.ward_id is not None:
        target.ward_id = payload.ward_id
    if payload.is_active is not None:
        target.is_active = payload.is_active

    log_audit(
        db,
        user_id=admin.id,
        user_email=admin.email,
        action="USER_UPDATED",
        entity_type="user",
        entity_id=target.id,
    )
    db.commit()
    db.refresh(target)
    return _to_user_out(target)
