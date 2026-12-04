"""Sessions, citizen context, rate limiting and upload validation.

Citizen identity is ALWAYS taken from the server-side session bound to the bearer token.
Citizen IDs sent by the frontend are never trusted.
"""
from __future__ import annotations

import secrets
import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Any

from fastapi import Depends, Header, HTTPException, status

from app.core.config import get_settings


@dataclass
class CitizenContext:
    """Loaded server-side from GetCitizenById when the session starts."""
    citizen_id: int
    name: str
    mobile: str
    email: str
    wallet_id: str
    house_id: str
    address: str = ""
    ward_name: str = ""
    zone_name: str = ""


@dataclass
class Session:
    token: str
    citizen: CitizenContext
    created_at: float = field(default_factory=time.time)
    last_seen: float = field(default_factory=time.time)
    # conversation_id -> list of message dicts
    conversations: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    # action_id -> pending action dict
    actions: dict[str, dict[str, Any]] = field(default_factory=dict)
    # upload_id -> {"filename", "content_type", "data"}
    uploads: dict[str, dict[str, Any]] = field(default_factory=dict)
    # per-session working state (e.g. duplicate-submission fingerprints)
    state: dict[str, Any] = field(default_factory=dict)
    lock: threading.Lock = field(default_factory=threading.Lock)


class SessionStore:
    def __init__(self) -> None:
        self._sessions: dict[str, Session] = {}
        self._lock = threading.Lock()

    def create(self, citizen: CitizenContext) -> Session:
        token = secrets.token_urlsafe(32)
        session = Session(token=token, citizen=citizen)
        with self._lock:
            self._sessions[token] = session
        return session

    def get(self, token: str) -> Session | None:
        ttl = get_settings().session_ttl_minutes * 60
        with self._lock:
            session = self._sessions.get(token)
            if session and time.time() - session.last_seen > ttl:
                del self._sessions[token]
                return None
            if session:
                session.last_seen = time.time()
            return session

    def delete(self, token: str) -> None:
        with self._lock:
            self._sessions.pop(token, None)


sessions = SessionStore()


def require_session(authorization: str = Header(default="")) -> Session:
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in required")
    session = sessions.get(token.strip())
    if not session:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired. Please sign in again.")
    return session


class RateLimiter:
    """Sliding-window limiter keyed by session token."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str, limit: int, window: float = 60.0) -> None:
        now = time.time()
        with self._lock:
            hits = self._hits[key]
            while hits and now - hits[0] > window:
                hits.popleft()
            if len(hits) >= limit:
                raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many requests. Please wait a moment.")
            hits.append(now)


rate_limiter = RateLimiter()


def chat_rate_limited(session: Session = Depends(require_session)) -> Session:
    rate_limiter.check(session.token, get_settings().chat_rate_limit_per_minute)
    return session


_IMAGE_SIGNATURES = {
    b"\xff\xd8\xff": "image/jpeg",
    b"\x89PNG\r\n\x1a\n": "image/png",
}


def validate_image(data: bytes, declared_type: str | None) -> str:
    """Validate an uploaded complaint photo by size and magic bytes. Returns the real content type."""
    max_bytes = int(get_settings().max_upload_mb * 1024 * 1024)
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The uploaded file is empty.")
    if len(data) > max_bytes:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"Photo must be under {get_settings().max_upload_mb:g} MB.")
    for sig, ctype in _IMAGE_SIGNATURES.items():
        if data.startswith(sig):
            return ctype
    raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Only JPEG or PNG photos are accepted.")
