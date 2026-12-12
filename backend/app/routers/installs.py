"""Anonymous install registration endpoint."""

from __future__ import annotations

import hashlib
from fastapi import APIRouter, Depends
from sqlmodel import Session

from ..config import settings
from ..db import get_session
from ..deps import create_install_token
from ..models import Install
from ..schemas import InstallLimits, InstallRequest, InstallResponse

router = APIRouter(tags=["installs"])


@router.post("/installs", response_model=InstallResponse)
def register_install(
    payload: InstallRequest,
    session: Session = Depends(get_session),
) -> InstallResponse:
    token = create_install_token(payload.install_uuid)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    uuid_hash = hashlib.sha256(payload.install_uuid.encode("utf-8")).hexdigest()

    if session.get(Install, token_hash) is None:
        session.add(Install(token_hash=token_hash, install_uuid_hash=uuid_hash))
        session.commit()

    return InstallResponse(
        token=token,
        limits=InstallLimits(
            recognize_per_day=settings.rate_limit_recognize_per_day,
            chat_per_day=settings.rate_limit_chat_per_day,
        ),
    )
