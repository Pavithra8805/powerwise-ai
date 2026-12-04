import hashlib
import math
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import AuthRateLimit

RATE_LIMIT_WINDOW = timedelta(minutes=15)
RATE_LIMIT_ATTEMPTS = 10


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def enforce_rate_limit(
    db: Session,
    identities: list[str],
    *,
    attempts: int = RATE_LIMIT_ATTEMPTS,
    window: timedelta = RATE_LIMIT_WINDOW,
) -> None:
    now = datetime.now(timezone.utc)
    retry_after = 0

    for identity in identities:
        key_hash = hashlib.sha256(identity.encode("utf-8")).hexdigest()
        record = db.scalar(
            select(AuthRateLimit)
            .where(AuthRateLimit.key_hash == key_hash)
            .with_for_update()
        )
        if record is None:
            db.add(
                AuthRateLimit(
                    key_hash=key_hash,
                    window_started_at=now,
                    attempt_count=1,
                )
            )
            try:
                db.flush()
            except IntegrityError:
                db.rollback()
                enforce_rate_limit(db, identities, attempts=attempts, window=window)
                return
            continue

        elapsed = now - _utc(record.window_started_at)
        if elapsed >= window:
            record.window_started_at = now
            record.attempt_count = 1
        elif record.attempt_count >= attempts:
            retry_after = max(
                retry_after,
                math.ceil((window - elapsed).total_seconds()),
            )
        else:
            record.attempt_count += 1

    db.execute(
        delete(AuthRateLimit).where(
            AuthRateLimit.window_started_at < now - timedelta(days=1)
        ).execution_options(synchronize_session=False)
    )
    db.commit()

    if retry_after:
        raise HTTPException(
            status_code=429,
            detail="Too many authentication attempts. Try again later.",
            headers={"Retry-After": str(retry_after)},
        )
