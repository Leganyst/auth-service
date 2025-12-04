from datetime import datetime
from pydantic import BaseModel, EmailStr

from app.schemas.user import UserRead


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    role: str | None = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RegisterResponse(TokenResponse):
    user: UserRead

    class Config:
        orm_mode = True


class MeResponse(UserRead):
    pass


class IntrospectRequest(BaseModel):
    token: str


class IntrospectResponse(BaseModel):
    active: bool
    sub: str | None = None
    email: EmailStr | None = None
    role: str | None = None
    exp: int | None = None
    iat: int | None = None
    iss: str | None = None
    nbf: int | None = None
    scope: str | None = None
    token_type: str | None = None
    token_use: str | None = None
    updated_at: datetime | None = None
