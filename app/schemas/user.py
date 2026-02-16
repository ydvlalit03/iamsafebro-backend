from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import Optional
from uuid import UUID
from datetime import datetime
from app.models.user import UserRole, KYCStatus


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8)
    full_name: str = Field(..., min_length=2, max_length=255)
    phone: Optional[str] = None
    role: UserRole = UserRole.BOTH

    @field_validator('phone', mode='before')
    @classmethod
    def validate_phone(cls, v):
        if v is None or v == '':
            return None
        # Remove spaces and dashes for storage
        cleaned = str(v).replace(' ', '').replace('-', '')
        return cleaned if cleaned else None


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=255)
    phone: Optional[str] = Field(None, pattern=r"^\+?[0-9]{10,15}$")
    role: Optional[UserRole] = None


class UserResponse(BaseModel):
    id: UUID
    email: str
    phone: Optional[str]
    full_name: str
    role: UserRole
    kyc_status: KYCStatus
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class TokenPayload(BaseModel):
    sub: str  # user id
    exp: datetime
    type: str  # "access" or "refresh"


class RefreshToken(BaseModel):
    refresh_token: str
