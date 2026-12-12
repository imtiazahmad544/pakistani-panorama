"""Authentication (HMAC install tokens) and daily rate-limit / budget dependencies."""

from __future__ import annotations

import base64
import hashlib
import hmac
from datetime import datetime, timezone

from fastapi import Depends, Header
from sqlmodel import Session, func, select

from .config import settings
from .db import get_session
from .models import Install, UsageCounter
from .schemas import APIError


def _hash_value(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def create_install_token(install_uuid: str) -> str:
    """Create an HMAC-SHA256 signed anonymous install token."""
    uuid_hash = _hash_value(install_uuid)
    sig = hmac.new(
        settings.app_shared_secret.encode("utf-8"),
        uuid_hash.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    raw = f"{uuid_hash}.{sig}".encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def verify_install_token(token: str) -> str:
    """Verify HMAC signature and return the install_uuid_hash."""
    try:
        decoded = base64.urlsafe_b64decode(token.encode("ascii")).decode("utf-8")
        uuid_hash, sig = decoded.split(".", 1)
    except Exception as exc:
        raise APIError(401, "invalid_token", "Invalid or malformed install token.") from exc

    expected = hmac.new(
        settings.app_shared_secret.encode("utf-8"),
        uuid_hash.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(sig, expected):
        raise APIError(401, "invalid_token", "Install token signature verification failed.")
    return uuid_hash


def require_install_token(
    authorization: str | None = Header(default=None),
    session: Session = Depends(get_session),
) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise APIError(401, "unauthorized", "Missing Bearer install token.")
    token = authorization.removeprefix("Bearer ").strip()
    install_id = verify_install_token(token)

    token_hash = _hash_value(token)
    install = session.get(Install, token_hash)
    now = datetime.now(timezone.utc)
    if install is None:
        install = Install(token_hash=token_hash, install_uuid_hash=install_id, last_seen=now)
        session.add(install)
    else:
        install.last_seen = now
    session.commit()
    return install_id


def check_and_increment_quota(
    session: Session,
    install_id: str,
    kind: str,
) -> None:
    """Enforce per-install daily cap and global daily budget breaker."""
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    # Global daily breaker
    if kind == "recognize":
        total = session.exec(
            select(func.coalesce(func.sum(UsageCounter.recognize_count), 0)).where(
                UsageCounter.day == day
            )
        ).one()
        if int(total) >= settings.global_daily_recognize_limit:
            raise APIError(
                429,
                "daily_budget_exhausted",
                "Image recognition has reached today's global quota. Please try manual search or retry tomorrow.",
                headers={"Retry-After": "3600"},
            )
    else:
        total = session.exec(
            select(func.coalesce(func.sum(UsageCounter.chat_count), 0)).where(
                UsageCounter.day == day
            )
        ).one()
        if int(total) >= settings.global_daily_chat_limit:
            raise APIError(
                429,
                "daily_budget_exhausted",
                "AI guide has reached today's global quota. Suggested Q&A remains available offline.",
                headers={"Retry-After": "3600"},
            )

    row_id = f"{install_id}:{day}"
    counter = session.get(UsageCounter, row_id)
    if counter is None:
        counter = UsageCounter(id=row_id, install_id=install_id, day=day)
        session.add(counter)

    if kind == "recognize":
        if counter.recognize_count >= settings.rate_limit_recognize_per_day:
            raise APIError(
                429,
                "rate_limited",
                "Daily recognition limit reached for this device. You can still search the offline catalogue.",
                headers={"Retry-After": "3600"},
            )
        counter.recognize_count += 1
    else:
        if counter.chat_count >= settings.rate_limit_chat_per_day:
            raise APIError(
                429,
                "rate_limited",
                "Daily AI guide limit reached for this device. Try the suggested Q&A questions below.",
                headers={"Retry-After": "3600"},
            )
        counter.chat_count += 1

    session.commit()
