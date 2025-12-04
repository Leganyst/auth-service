from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import User
from app.security.jwt import create_access_token
from app.security.password import hash_password, verify_password
from app.services import token_service


def _issue_tokens(
    db: Session,
    *,
    user: User,
    settings: Settings,
    user_agent: str | None = None,
    ip: str | None = None,
) -> tuple[str, str]:
    access_token = create_access_token(
        subject=user.id,
        email=user.email,
        role=user.role,
        secret=settings.jwt_secret,
        expires_minutes=settings.access_token_expire_minutes,
    )
    refresh_token_str, _ = token_service.create_refresh_token(
        db, user=user, settings=settings, user_agent=user_agent, ip=ip
    )
    return access_token, refresh_token_str


def register_user(
    db: Session,
    *,
    settings: Settings,
    email: str,
    password: str,
    role: str | None = None,
    user_agent: str | None = None,
    ip: str | None = None,
) -> tuple[User, str, str]:
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User with this email already exists")
    user = User(
        email=email,
        password_hash=hash_password(password),
        role=role or "USER",
    )
    db.add(user)
    db.flush()
    access_token, refresh_token_str = _issue_tokens(db, user=user, settings=settings, user_agent=user_agent, ip=ip)
    db.commit()
    db.refresh(user)
    return user, access_token, refresh_token_str


def authenticate_user(
    db: Session,
    *,
    settings: Settings,
    email: str,
    password: str,
    user_agent: str | None = None,
    ip: str | None = None,
) -> tuple[User, str, str]:
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User is inactive")
    access_token, refresh_token_str = _issue_tokens(db, user=user, settings=settings, user_agent=user_agent, ip=ip)
    db.commit()
    return user, access_token, refresh_token_str


def refresh_tokens(
    db: Session, *, settings: Settings, refresh_token_str: str, user_agent: str | None = None, ip: str | None = None
) -> tuple[User, str, str]:
    token = token_service.validate_refresh_token(db, token_str=refresh_token_str)
    user = db.query(User).filter(User.id == token.user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User is inactive")
    token_service.revoke_refresh_token(db, token=token)
    access_token, new_refresh_token_str = _issue_tokens(
        db, user=user, settings=settings, user_agent=user_agent, ip=ip
    )
    db.commit()
    return user, access_token, new_refresh_token_str


def logout(db: Session, *, refresh_token_str: str) -> None:
    token = token_service.validate_refresh_token(db, token_str=refresh_token_str)
    token_service.revoke_refresh_token(db, token=token)
    db.commit()


def logout_all(db: Session, *, user_id: str) -> int:
    updated = token_service.revoke_all_for_user(db, user_id=user_id)
    db.commit()
    return updated


def get_user_by_id(db: Session, *, user_id: str) -> User | None:
    return db.query(User).filter(User.id == user_id).first()
