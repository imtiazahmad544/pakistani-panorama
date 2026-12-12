"""Maps config endpoint serving only restricted Maps JS key at runtime."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from ..config import settings
from ..deps import require_install_token
from ..schemas import MapsConfigResponse

router = APIRouter(prefix="/maps", tags=["maps"])


@router.get("/config", response_model=MapsConfigResponse)
def get_maps_config(_: str = Depends(require_install_token)) -> MapsConfigResponse:
    return MapsConfigResponse(
        maps_js_api_key=settings.google_maps_api_key.strip(),
        map_id=settings.google_maps_map_id,
    )
