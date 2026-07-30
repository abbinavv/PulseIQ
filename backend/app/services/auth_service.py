import uuid

from jose import JWTError
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    verify_password,
)
from app.models.audit_log import AuditLog
from app.models.user import User
from app.schemas.auth import TokenResponse


def authenticate_user(
    db: Session, email: str, password: str, ip_address: str | None = None
) -> User | None:
    user = db.query(User).filter(User.email == email, User.is_active.is_(True)).first()
    if user is None or not verify_password(password, user.hashed_password):
        db.add(
            AuditLog(
                user_id=user.user_id if user is not None else None,
                action="login_failed",
                ip_address=ip_address,
            )
        )
        db.commit()
        return None
    return user


def issue_tokens_for_user(db: Session, user: User, ip_address: str | None) -> TokenResponse:
    access_token = create_access_token(
        user_id=user.user_id, role=user.role.value, department_id=user.department_id
    )
    refresh_token = create_refresh_token(user_id=user.user_id)

    db.add(
        AuditLog(
            user_id=user.user_id,
            action="login",
            ip_address=ip_address,
        )
    )
    db.commit()

    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


def refresh_access_token(db: Session, refresh_token: str) -> TokenResponse:
    try:
        payload = decode_token(refresh_token)
    except JWTError as exc:
        raise ValueError("Invalid or expired refresh token") from exc

    if payload.get("type") != "refresh":
        raise ValueError("Token is not a refresh token")

    try:
        user_id = uuid.UUID(payload["sub"])
    except (KeyError, ValueError, TypeError, AttributeError) as exc:
        raise ValueError("Invalid or expired refresh token") from exc

    user = db.query(User).filter(User.user_id == user_id, User.is_active.is_(True)).first()
    if user is None:
        raise ValueError("User not found or inactive")

    new_access_token = create_access_token(
        user_id=user.user_id, role=user.role.value, department_id=user.department_id
    )
    new_refresh_token = create_refresh_token(user_id=user.user_id)

    db.add(AuditLog(user_id=user.user_id, action="token_refresh"))
    db.commit()

    return TokenResponse(access_token=new_access_token, refresh_token=new_refresh_token)
