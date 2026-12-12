"""Dataset manifest and downloadable pack endpoints."""

from __future__ import annotations

import json
from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from ..db import get_session, place_to_dict
from ..deps import require_install_token
from ..models import Pack, Place
from ..schemas import APIError, PackResponse

router = APIRouter(prefix="/dataset", tags=["dataset"])


@router.get("/manifest")
def get_manifest(session: Session = Depends(get_session)) -> dict:
    places = session.exec(select(Place)).all()
    packs = session.exec(select(Pack)).all()
    dataset_version = max((p.dataset_version for p in places), default=1)
    bundled_count = sum(1 for p in places if p.bundled)
    return {
        "dataset_version": dataset_version,
        "bundled_count": bundled_count,
        "total_count": len(places),
        "packs": [
            {
                "id": pk.id,
                "title_en": pk.title_en,
                "title_ur": pk.title_ur,
                "description_en": pk.description_en,
                "description_ur": pk.description_ur,
                "province": pk.province,
                "version": pk.version,
                "size_bytes": pk.size_bytes,
                "sha256": pk.sha256,
                "place_ids": json.loads(pk.place_ids_json),
            }
            for pk in packs
        ],
    }


@router.get("/packs/{pack_id}", response_model=PackResponse)
def get_pack(
    pack_id: str,
    _: str = Depends(require_install_token),
    session: Session = Depends(get_session),
) -> PackResponse:
    pack = session.get(Pack, pack_id)
    if pack is None:
        raise APIError(404, "pack_not_found", f"Dataset pack '{pack_id}' was not found.")

    place_ids = json.loads(pack.place_ids_json)
    places = []
    for pid in place_ids:
        place = session.get(Place, pid)
        if place is not None:
            places.append(place_to_dict(place, session))

    return PackResponse(
        pack={
            "id": pack.id,
            "title_en": pack.title_en,
            "title_ur": pack.title_ur,
            "description_en": pack.description_en,
            "description_ur": pack.description_ur,
            "province": pack.province,
            "version": pack.version,
            "size_bytes": pack.size_bytes,
            "sha256": pack.sha256,
            "place_ids": place_ids,
        },
        places=places,
    )
