from datetime import datetime, timedelta, timezone
import secrets
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import RefreshToken, User


def _generate_refresh_token_string() -> str:
    return secrets.token_urlsafe(48)


def create_refresh_token(
    db: Session,
    *,
    user: User,
    settings: Settings,
    user_agent: str | None = None,
    ip: str | None = None,
) -> tuple[str, RefreshToken]:
    token_str = _generate_refresh_token_string()
    expires_at = datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days)
    refresh = RefreshToken(
        user_id=user.id,
        token=token_str,
        user_agent=user_agent,
        ip=ip,
        expires_at=expires_at,
    )
    db.add(refresh)
    return token_str, refresh


def validate_refresh_token(db: Session, *, token_str: str) -> RefreshToken:
    token = db.query(RefreshToken).filter(RefreshToken.token == token_str).first()
    now = datetime.now(timezone.utc)
    if not token or token.revoked or token.expires_at <= now:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
    return token


def revoke_refresh_token(db: Session, *, token: RefreshToken) -> None:
    token.revoked = True


def revoke_all_for_user(db: Session, *, user_id: str) -> int:
    updated = (
        db.query(RefreshToken)
        .filter(RefreshToken.user_id == user_id, RefreshToken.revoked.is_(False))
        .update({"revoked": True})
    )
    return updated
