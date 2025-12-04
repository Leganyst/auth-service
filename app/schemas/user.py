from datetime import datetime
from pydantic import BaseModel, EmailStr


class UserCreate(BaseModel):
    email: EmailStr
    password: str
    role: str | None = None


class UserRead(BaseModel):
    id: str
    email: EmailStr
    role: str
    is_active: bool
    is_email_verified: bool
    created_at: datetime

    class Config:
        orm_mode = True
