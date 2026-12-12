"""Unit tests for client offline SQLite DB, pack SHA-256 verification, and rollback."""

from __future__ import annotations

import pytest

from app.src.db import ClientDB


def test_client_db_seeds_offline_and_verifies_pack_integrity(tmp_path):
    db = ClientDB(db_path=tmp_path / "client.db")
    places = db.get_all_places()
    assert len(places) >= 50

    # Favourites & settings persistence
    assert db.toggle_favourite("badshahi-mosque") is True
    assert db.is_favourite("badshahi-mosque") is True
    assert db.toggle_favourite("badshahi-mosque") is False

    # Corrupted pack hash must raise and roll back transactionally
    bad_payload = {
        "pack": {
            "id": "punjab-heritage",
            "title_en": "Punjab",
            "title_ur": "پنجاب",
            "description_en": "Desc",
            "description_ur": "تفصیل",
            "province": "Punjab",
            "version": 1,
            "place_ids": ["derawar-fort"],
            "sha256": "0" * 64,
        },
        "places": [
            {
                **places[0],
                "id": "derawar-fort",
                "slug": "derawar-fort",
                "pack_id": "punjab-heritage",
                "bundled": False,
            }
        ],
    }
    with pytest.raises(ValueError, match="SHA-256"):
        db.install_pack_verified(bad_payload)

    assert db.get_place("derawar-fort") is None
