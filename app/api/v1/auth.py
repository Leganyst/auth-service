from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_db
from app.middleware import get_current_user
from app.models import RefreshToken, User
from app.schemas import (
    IntrospectRequest,
    IntrospectResponse,
    LoginRequest,
    LogoutRequest,
    MeResponse,
    RefreshRequest,
    RegisterRequest,
    RegisterResponse,
    TokenResponse,
)
from app.security.jwt import decode_token
from app.services import authenticate_user, logout, logout_all, refresh_tokens, register_user

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def _get_request_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    user, access_token, refresh_token = register_user(
        db,
        settings=settings,
        email=payload.email,
        password=payload.password,
        role=payload.role,
        user_agent=request.headers.get("User-Agent"),
        ip=_get_request_ip(request),
    )
    return RegisterResponse(user=user, access_token=access_token, refresh_token=refresh_token, token_type="bearer") # type: ignore


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    user, access_token, refresh_token = authenticate_user(
        db,
        settings=settings,
        email=payload.email,
        password=payload.password,
        user_agent=request.headers.get("User-Agent"),
        ip=_get_request_ip(request),
    )
    return TokenResponse(access_token=access_token, refresh_token=refresh_token, token_type="bearer")


@router.post("/refresh", response_model=TokenResponse)
def refresh(
    payload: RefreshRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    user, access_token, refresh_token = refresh_tokens(
        db,
        settings=settings,
        refresh_token_str=payload.refresh_token,
        user_agent=request.headers.get("User-Agent"),
        ip=_get_request_ip(request),
    )
    return TokenResponse(access_token=access_token, refresh_token=refresh_token, token_type="bearer")


@router.post("/logout")
def logout_view(
    payload: LogoutRequest,
    db: Session = Depends(get_db),
):
    logout(db, refresh_token_str=payload.refresh_token)
    return {"detail": "Logged out"}


@router.post("/logout_all")
def logout_all_view(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    logout_all(db, user_id=current_user.id)
    return {"detail": "Logged out from all devices"}


@router.get("/me", response_model=MeResponse)
def me(current_user: User = Depends(get_current_user)) -> User:
    return current_user


def _introspect_token_value(
    token: str, db: Session, settings: Settings
) -> IntrospectResponse:
    try:
        payload = decode_token(token, settings.jwt_secret)
        return IntrospectResponse(
            active=True,
            sub=payload.get("sub"),
            email=payload.get("email"),
            role=payload.get("role"),
            exp=payload.get("exp"),
            iat=payload.get("iat"),
        )
    except HTTPException:
        pass

    refresh = db.query(RefreshToken).filter(RefreshToken.token == token).first()
    now = datetime.now(timezone.utc)
    if not refresh or refresh.revoked or refresh.expires_at <= now:
        return IntrospectResponse(active=False)

    user = db.query(User).filter(User.id == refresh.user_id).first()
    return IntrospectResponse(
        active=True,
        sub=refresh.user_id,
        email=user.email if user else None,
        role=user.role if user else None,
        exp=int(refresh.expires_at.timestamp()),
    )


@router.get("/introspect", response_model=IntrospectResponse)
def introspect_get(
    token: str = Query(..., description="Access or refresh token"),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return _introspect_token_value(token, db, settings)


@router.post("/introspect", response_model=IntrospectResponse)
def introspect_post(
    payload: IntrospectRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return _introspect_token_value(payload.token, db, settings)
