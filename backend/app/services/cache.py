"""SQLite-backed TTL response cache for recognition and chat responses."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from sqlmodel import Session

from ..config import settings
from ..models import ResponseCache


def get_cached(session: Session, cache_key: str) -> dict | None:
    row = session.get(ResponseCache, cache_key)
    if row is None:
        return None
    expires = row.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires <= datetime.now(timezone.utc):
        session.delete(row)
        session.commit()
        return None
    return json.loads(row.payload_json)


def set_cached(session: Session, cache_key: str, kind: str, payload: dict) -> None:
    now = datetime.now(timezone.utc)
    expires = now + timedelta(hours=settings.cache_ttl_hours)
    row = session.get(ResponseCache, cache_key)
    encoded = json.dumps(payload, ensure_ascii=False)
    if row is None:
        row = ResponseCache(
            cache_key=cache_key,
            kind=kind,
            payload_json=encoded,
            created_at=now,
            expires_at=expires,
        )
        session.add(row)
    else:
        row.payload_json = encoded
        row.created_at = now
        row.expires_at = expires
    session.commit()
