from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=4, max_length=128)


class RoleOut(BaseModel):
    id: int
    name: str
    display_name: str
    permissions: List[str] = []


class UserOut(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    role: str
    role_display_name: str
    permissions: List[str]
    hospital_id: Optional[int] = None
    department_id: Optional[int] = None
    ward_id: Optional[int] = None
    is_active: bool
    last_login_at: Optional[datetime] = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserOut


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=8, max_length=128)
    role_name: str
    hospital_id: Optional[int] = 1
    department_id: Optional[int] = None
    ward_id: Optional[int] = None


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    role_name: Optional[str] = None
    department_id: Optional[int] = None
    ward_id: Optional[int] = None
    is_active: Optional[bool] = None
