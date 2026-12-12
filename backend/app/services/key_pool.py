"""API key pool with auto-detection and rotation.

Naming scheme (Imtiaz's convention): the first key uses the base env name,
the 2nd and beyond use suffix _n-1::

    GEMINI_API_KEY, GEMINI_API_KEY_1, GEMINI_API_KEY_2, ...
    GROQ_API_KEY,   GROQ_API_KEY_1,   GROQ_API_KEY_2,   ...
    GOOGLE_MAPS_API_KEY, GOOGLE_MAPS_API_KEY_1, ...

He just adds keys; the pool auto-detects how many exist (0..n), tolerating
gaps and duplicates. Requests rotate round-robin; a key that returns a
quota/auth error (429/401/403) is parked for a cooldown and the request
fails over to the next key. Key values are never logged or returned —
only counts are exposed.

State is in-memory per serverless instance, which is fine: rotation and
parking are best-effort load spreading, not billing state.
"""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path
from typing import Callable, Iterable, Mapping, TypeVar

MAX_SUFFIX = 50
QUOTA_COOLDOWN_SECONDS = 300.0  # 429 / quota: park 5 minutes
AUTH_COOLDOWN_SECONDS = 3600.0  # 401/403 invalid key: park 1 hour

T = TypeVar("T")


def _parse_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return values
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, _, value = line.partition("=")
        values[name.strip()] = value.strip().strip("\"'")
    return values


def load_key_pool(
    base_name: str,
    environ: Mapping[str, str] | None = None,
    *,
    fallback_value: str = "",
    env_files: Iterable[Path] = (),
    max_suffix: int = MAX_SUFFIX,
) -> list[str]:
    """Collect base + _1.._max_suffix keys, non-empty, deduped, order kept.

    With ``environ=None`` the real process env is scanned, merged over any
    ``env_files`` (process env wins). ``fallback_value`` (e.g. the pydantic
    settings base value) is used for the base name only if nothing else
    provides it.
    """
    if environ is None:
        merged: dict[str, str] = {}
        for path in env_files:
            merged.update(_parse_env_file(path))
        merged.update(os.environ)
        environ = merged

    keys: list[str] = []
    seen: set[str] = set()
    names = [base_name] + [f"{base_name}_{i}" for i in range(1, max_suffix + 1)]
    for name in names:
        value = (environ.get(name) or "").strip()
        if name == base_name and not value:
            value = fallback_value.strip()
        if value and value not in seen:
            seen.add(value)
            keys.append(value)
    return keys


def classify_key_error(exc: Exception) -> str | None:
    """Return 'quota', 'auth', or None if the error is not key-related."""
    status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    msg = str(exc).lower()
    if status == 429 or "429" in msg or "quota" in msg or "resource_exhausted" in msg \
            or "rate limit" in msg or "rate_limit" in msg:
        return "quota"
    if status in (401, 403) or "401" in msg or "403" in msg \
            or "api key" in msg or "api_key" in msg or "invalid key" in msg:
        return "auth"
    return None


class KeyPool:
    """Round-robin pool with parked-key failover. Thread-safe."""

    def __init__(self, name: str, keys: list[str]) -> None:
        self.name = name
        self._keys = list(keys)
        self._index = 0
        self._parked_until: dict[int, float] = {}
        self._lock = threading.Lock()

    @property
    def count(self) -> int:
        return len(self._keys)

    @property
    def configured(self) -> bool:
        return bool(self._keys)

    def candidates(self) -> list[tuple[int, str]]:
        """Unparked (index, key) pairs in round-robin order for one request.

        Advances the round-robin cursor so consecutive requests start on
        different keys. If every key is parked, returns [].
        """
        now = time.monotonic()
        with self._lock:
            n = len(self._keys)
            if n == 0:
                return []
            order = [(self._index + i) % n for i in range(n)]
            self._index = (self._index + 1) % n
            return [
                (i, self._keys[i])
                for i in order
                if self._parked_until.get(i, 0.0) <= now
            ]

    def next_key(self) -> str:
        """Single round-robin key (e.g. Maps config); '' when pool empty.

        Falls back to the earliest-unparking key if all are parked, since
        there is no failure signal to react to here.
        """
        cands = self.candidates()
        if cands:
            return cands[0][1]
        with self._lock:
            if not self._keys:
                return ""
            idx = min(range(len(self._keys)),
                      key=lambda i: self._parked_until.get(i, 0.0))
            return self._keys[idx]

    def park(self, index: int, kind: str) -> None:
        cooldown = QUOTA_COOLDOWN_SECONDS if kind == "quota" else AUTH_COOLDOWN_SECONDS
        with self._lock:
            self._parked_until[index] = time.monotonic() + cooldown

    def run(self, fn: Callable[[str], T]) -> T:
        """Run fn(key), failing over across keys on quota/auth errors.

        Non-key errors propagate immediately. Raises the last key error
        when every candidate key is exhausted; raises KeyError-free
        RuntimeError when the pool is empty or fully parked — callers
        check ``configured`` first and map errors themselves, so this
        helper is mainly for tests/simple call sites.
        """
        cands = self.candidates()
        if not cands:
            raise RuntimeError(f"No available {self.name} API keys")
        last_exc: Exception | None = None
        for index, key in cands:
            try:
                return fn(key)
            except Exception as exc:
                kind = classify_key_error(exc)
                if kind is None:
                    raise
                self.park(index, kind)
                last_exc = exc
        assert last_exc is not None
        raise last_exc


# --- Process-wide pools, rebuilt automatically when env keys change -------

_pools: dict[str, KeyPool] = {}
_pools_lock = threading.Lock()


def get_pool(
    name: str,
    base_env_name: str,
    fallback_value: str = "",
    env_files: Iterable[Path] = (),
) -> KeyPool:
    """Return the cached pool for ``name``, refreshing if env keys changed."""
    keys = load_key_pool(base_env_name, fallback_value=fallback_value,
                         env_files=env_files)
    with _pools_lock:
        pool = _pools.get(name)
        if pool is None or pool._keys != keys:
            pool = KeyPool(name, keys)
            _pools[name] = pool
        return pool
