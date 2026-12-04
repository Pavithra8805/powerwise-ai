import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from pwdlib import PasswordHash
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import AuthActionToken, UserCredential, UserEmailStatus, UserSession

SESSION_DURATION = timedelta(days=14)
EMAIL_VERIFICATION_DURATION = timedelta(hours=24)
PASSWORD_RESET_DURATION = timedelta(hours=1)
password_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return password_hasher.verify(password, password_hash)


def create_session(db: Session, user_id: int) -> tuple[str, datetime]:
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    expires_at = now + SESSION_DURATION
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    db.execute(delete(UserSession).where(UserSession.expires_at <= now))
    db.add(UserSession(user_id=user_id, token_hash=token_hash, expires_at=expires_at))
    return token, expires_at


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_action_token(
    db: Session,
    user_id: int,
    purpose: str,
    duration: timedelta,
) -> str:
    token = secrets.token_urlsafe(32)
    token_hash = hash_session_token(token)
    now = datetime.now(timezone.utc)
    db.execute(
        delete(AuthActionToken).where(
            (AuthActionToken.user_id == user_id)
            & (AuthActionToken.purpose == purpose)
        )
    )
    db.execute(
        delete(AuthActionToken)
        .where(AuthActionToken.expires_at <= now)
        .execution_options(synchronize_session=False)
    )
    db.add(
        AuthActionToken(
            token_hash=token_hash,
            user_id=user_id,
            purpose=purpose,
            expires_at=now + duration,
        )
    )
    return token


def ensure_legacy_email_statuses(db: Session) -> None:
    legacy_user_ids = db.scalars(
        select(UserCredential.user_id)
        .outerjoin(
            UserEmailStatus,
            UserEmailStatus.user_id == UserCredential.user_id,
        )
        .where(UserEmailStatus.user_id.is_(None))
    ).all()
    if not legacy_user_ids:
        return

    now = datetime.now(timezone.utc)
    db.add_all(
        [
            UserEmailStatus(user_id=user_id, verified_at=now)
            for user_id in legacy_user_ids
        ]
    )
    db.commit()
