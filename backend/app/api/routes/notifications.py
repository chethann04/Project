from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_permissions
from app.core.database import get_db
from app.models.auth import User
from app.models.operations import AuditLog, Notification
from app.schemas.operations import AuditLogOut, NotificationOut

router = APIRouter(tags=["Notifications & Audit Logs"])


@router.get("/notifications", response_model=List[NotificationOut])
def list_notifications(
    unread_only: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role_name = current_user.role.name if current_user.role else ""
    q = select(Notification).where(
        or_(
            Notification.target_user_id == current_user.id,
            Notification.target_role == role_name,
            Notification.target_role.is_(None),
        )
    )
    if unread_only:
        q = q.where(Notification.is_read == False)  # noqa: E712
    return db.execute(q.order_by(Notification.created_at.desc())).scalars().all()[:50]


@router.post("/notifications/{notification_id}/read", response_model=NotificationOut)
def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notif = db.get(Notification, notification_id)
    if not notif:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    notif.is_read = True
    db.commit()
    db.refresh(notif)
    return notif


@router.post("/notifications/read-all")
def mark_all_notifications_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role_name = current_user.role.name if current_user.role else ""
    items = db.execute(
        select(Notification).where(
            Notification.is_read == False,  # noqa: E712
            or_(
                Notification.target_user_id == current_user.id,
                Notification.target_role == role_name,
                Notification.target_role.is_(None),
            ),
        )
    ).scalars().all()
    for n in items:
        n.is_read = True
    db.commit()
    return {"marked_read": len(items)}


@router.get("/audit-logs", response_model=List[AuditLogOut])
def list_audit_logs(
    entity_type: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    _user: User = Depends(require_permissions("audit:view")),
    db: Session = Depends(get_db),
):
    q = select(AuditLog)
    if entity_type:
        q = q.where(AuditLog.entity_type == entity_type)
    return db.execute(q.order_by(AuditLog.created_at.desc())).scalars().all()[:limit]
