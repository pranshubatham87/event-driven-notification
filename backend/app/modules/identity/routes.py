from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.core.config import get_settings
from app.infrastructure.database.engine import get_db_session
from app.infrastructure.database.models import OneTimeToken, RefreshToken, Session, User
from app.modules.identity.schemas import (
    LoginRequest,
    RegisterRequest,
    SessionResponse,
    TokenResponse,
    UserResponse,
    PasswordResetConfirm,
    PasswordResetRequest,
)
from app.modules.identity.security import (
    create_access_token,
    hash_password,
    hash_token,
    new_opaque_token,
    verify_password,
)

router = APIRouter(prefix="/api/v1/auth", tags=["authentication"])
user_router = APIRouter(prefix="/api/v1/users", tags=["users"])


def _set_refresh_cookies(response: Response, refresh_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        "refresh_token",
        refresh_token,
        httponly=True,
        secure=settings.environment != "development",
        samesite="lax",
        max_age=settings.refresh_token_ttl_days * 86400,
        path="/api/v1/auth",
    )
    response.set_cookie(
        "csrf_token",
        new_opaque_token(),
        httponly=False,
        secure=settings.environment != "development",
        samesite="lax",
        max_age=settings.refresh_token_ttl_days * 86400,
        path="/api/v1/auth",
    )


async def _issue_session(
    user: User,
    request: Request,
    response: Response,
    db: AsyncSession,
) -> TokenResponse:
    settings = get_settings()
    now = datetime.now(UTC)
    session = Session(
        user_id=user.id,
        expires_at=now + timedelta(days=settings.refresh_token_ttl_days),
        user_agent=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
    )
    raw_refresh = new_opaque_token()
    db.add(session)
    await db.flush()
    db.add(
        RefreshToken(
            session_id=session.id,
            token_hash=hash_token(raw_refresh),
            family_id=uuid4(),
            expires_at=session.expires_at,
        )
    )
    access_token, _, expires_at = create_access_token(user.id, session.id)
    await db.commit()
    _set_refresh_cookies(response, raw_refresh)
    return TokenResponse(access_token=access_token, expires_at=expires_at)


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    db: AsyncSession = Depends(get_db_session),
) -> User:
    email = str(payload.email).lower()
    if await db.scalar(select(User).where(User.email == email)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Unable to register account")
    user = User(email=email, password_hash=hash_password(payload.password), display_name=payload.display_name)
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db_session),
) -> TokenResponse:
    user = await db.scalar(select(User).where(User.email == str(payload.email).lower()))
    if user is None or not verify_password(payload.password, user.password_hash) or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    return await _issue_session(user, request, response, db)


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
async def forgot_password(
    payload: PasswordResetRequest,
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, str]:
    user = await db.scalar(select(User).where(User.email == str(payload.email).lower()))
    if user is not None and user.is_active:
        token = new_opaque_token()
        db.add(OneTimeToken(
            user_id=user.id,
            token_hash=hash_token(token),
            purpose="password_reset",
            expires_at=datetime.now(UTC) + timedelta(minutes=30),
        ))
        await db.commit()
    return {"message": "If the account exists, reset instructions will be sent"}


@router.post("/reset-password", status_code=status.HTTP_204_NO_CONTENT)
async def reset_password(
    payload: PasswordResetConfirm,
    db: AsyncSession = Depends(get_db_session),
) -> None:
    token = await db.scalar(
        select(OneTimeToken).where(
            OneTimeToken.token_hash == hash_token(payload.token),
            OneTimeToken.purpose == "password_reset",
            OneTimeToken.used_at.is_(None),
            OneTimeToken.expires_at > datetime.now(UTC),
        ).with_for_update()
    )
    if token is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset token")
    user = await db.get(User, token.user_id, with_for_update=True)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset token")
    user.password_hash = hash_password(payload.password)
    token.used_at = datetime.now(UTC)
    await db.execute(update(Session).where(Session.user_id == user.id).values(revoked_at=datetime.now(UTC)))
    await db.commit()


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db_session),
) -> TokenResponse:
    raw_token = request.cookies.get("refresh_token")
    csrf_cookie = request.cookies.get("csrf_token")
    csrf_header = request.headers.get("x-csrf-token")
    if not raw_token or not csrf_cookie or csrf_cookie != csrf_header:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="CSRF validation failed")

    token = await db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_token)).with_for_update()
    )
    now = datetime.now(UTC)
    if token is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
    session = await db.get(Session, token.session_id, with_for_update=True)
    if (
        session is None
        or session.revoked_at is not None
        or session.expires_at <= now
        or token.expires_at <= now
    ):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh session is unavailable")
    if token.used_at is not None or token.revoked_at is not None:
        session.revoked_at = now
        await db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token reuse detected")

    token.used_at = now
    replacement = new_opaque_token()
    db.add(
        RefreshToken(
            session_id=session.id,
            token_hash=hash_token(replacement),
            family_id=token.family_id,
            expires_at=session.expires_at,
        )
    )
    user = await db.get(User, session.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User is unavailable")
    access_token, _, expires_at = create_access_token(user.id, session.id)
    await db.commit()
    _set_refresh_cookies(response, replacement)
    return TokenResponse(access_token=access_token, expires_at=expires_at)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> None:
    session_id = getattr(request.state, "session_id", None)
    await db.execute(
        update(Session)
        .where(Session.id == session_id, Session.user_id == user.id, Session.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    await db.commit()
    response.delete_cookie("refresh_token", path="/api/v1/auth")
    response.delete_cookie("csrf_token", path="/api/v1/auth")


@router.post("/logout-all", status_code=status.HTTP_204_NO_CONTENT)
async def logout_all(
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> None:
    await db.execute(update(Session).where(Session.user_id == user.id, Session.revoked_at.is_(None)).values(revoked_at=datetime.now(UTC)))
    await db.commit()
    response.delete_cookie("refresh_token", path="/api/v1/auth")
    response.delete_cookie("csrf_token", path="/api/v1/auth")


@router.get("/sessions", response_model=list[SessionResponse])
async def list_sessions(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[Session]:
    return list((await db.scalars(select(Session).where(Session.user_id == user.id).order_by(Session.created_at.desc()))).all())


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_session(
    session_id: str,
    response: Response,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> None:
    session = await db.scalar(select(Session).where(Session.id == session_id, Session.user_id == user.id))
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    session.revoked_at = datetime.now(UTC)
    await db.commit()


@user_router.get("/me", response_model=UserResponse)
async def me(user: User = Depends(get_current_user)) -> User:
    return user
