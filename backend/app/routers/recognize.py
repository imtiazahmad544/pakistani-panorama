"""Image recognition endpoint (Gemini ONLY)."""

from __future__ import annotations

import hashlib
import io
import time

from fastapi import APIRouter, Depends, File, UploadFile
from PIL import Image, UnidentifiedImageError
from sqlmodel import Session

from ..config import settings
from ..db import get_session
from ..deps import check_and_increment_quota, require_install_token
from ..models import RecognitionLog
from ..schemas import APIError, RecognitionResponse
from ..services.cache import get_cached, set_cached
from ..services.gemini_recognize import call_gemini_recognize, reconcile_recognition

router = APIRouter(tags=["recognize"])

ALLOWED_FORMATS = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp",
}


@router.post("/recognize", response_model=RecognitionResponse)
async def recognize_place(
    image: UploadFile = File(...),
    install_id: str = Depends(require_install_token),
    session: Session = Depends(get_session),
) -> RecognitionResponse:
    t0 = time.perf_counter()
    raw_bytes = await image.read()
    if not raw_bytes:
        raise APIError(400, "invalid_image", "Uploaded image file is empty.")
    if len(raw_bytes) > settings.max_image_bytes:
        raise APIError(
            413,
            "image_too_large",
            f"Image exceeds maximum allowed size of {settings.max_image_bytes // (1024 * 1024)} MB.",
        )

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.verify()
        with Image.open(io.BytesIO(raw_bytes)) as img2:
            fmt = (img2.format or "").upper()
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise APIError(400, "invalid_image", "Invalid or corrupted image file.") from exc

    if fmt not in ALLOWED_FORMATS:
        raise APIError(
            400,
            "invalid_image",
            "Unsupported image type. Please upload a JPEG, PNG, or WebP photo.",
        )
    mime_type = ALLOWED_FORMATS[fmt]

    img_sha = hashlib.sha256(raw_bytes).hexdigest()
    cache_key = f"recognize:{img_sha}"
    cached = get_cached(session, cache_key)
    if cached is not None:
        resp = RecognitionResponse(**cached)
        session.add(
            RecognitionLog(
                install_id=install_id,
                image_sha256=img_sha,
                result_name=resp.name,
                confidence=resp.confidence,
                place_id=resp.place_id,
                latency_ms=int((time.perf_counter() - t0) * 1000),
            )
        )
        session.commit()
        return resp

    check_and_increment_quota(session, install_id, "recognize")

    raw_result = call_gemini_recognize(raw_bytes, mime_type)
    resp = reconcile_recognition(raw_result, session)

    set_cached(session, cache_key, "recognize", resp.model_dump())
    session.add(
        RecognitionLog(
            install_id=install_id,
            image_sha256=img_sha,
            result_name=resp.name,
            confidence=resp.confidence,
            place_id=resp.place_id,
            latency_ms=int((time.perf_counter() - t0) * 1000),
        )
    )
    session.commit()
    return resp
