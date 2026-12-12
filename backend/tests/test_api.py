"""API integration tests for all /api/v1 endpoints with mocked Gemini & Groq providers."""

from __future__ import annotations

import io
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlmodel import SQLModel, create_engine

import backend.app.db as db_mod
from backend.app.main import app
from backend.app.services.groq_chat import GROQ_SYSTEM_INSTRUCTION

EXPECTED_GROQ_PROMPT = """You are an AI Heritage Guide for historical places of Pakistan.
- Answer only about Pakistani historical places, their history, timings, tickets and how to reach them.
- Reply in the same language as the user: Urdu (Roman) or English.
- Keep answers short and interesting, like a friendly tour guide.
- If the user asks something unrelated, politely bring them back to heritage places.
- Never invent facts. If unsure, say you are not sure."""


def _make_jpeg_bytes(color: tuple[int, int, int] = (15, 76, 58)) -> bytes:
    img = Image.new("RGB", (64, 64), color)
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "api_test.db"
    test_engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    monkeypatch.setattr(db_mod, "engine", test_engine)
    SQLModel.metadata.create_all(test_engine)
    db_mod.init_db_and_seed()

    with TestClient(app) as tc:
        yield tc


def _get_token(client: TestClient) -> str:
    r = client.post("/api/v1/installs", json={"install_uuid": "test-device-uuid-12345"})
    assert r.status_code == 200
    data = r.json()
    assert "token" in data
    assert data["limits"]["recognize_per_day"] > 0
    return data["token"]


def test_groq_system_instruction_is_exact_verbatim():
    assert GROQ_SYSTEM_INSTRUCTION == EXPECTED_GROQ_PROMPT


def test_health_manifest_packs_and_places(client: TestClient):
    h = client.get("/api/v1/health")
    assert h.status_code == 200
    h_data = h.json()
    assert h_data["ok"] is True
    assert h_data["bundled_count"] >= 50
    assert h_data["total_count"] >= h_data["bundled_count"]

    m = client.get("/api/v1/dataset/manifest")
    assert m.status_code == 200
    packs = m.json()["packs"]
    assert len(packs) == 4
    assert all(p["size_bytes"] > 0 and len(p["sha256"]) == 64 for p in packs)

    # Protected route rejects missing token
    unauth = client.get("/api/v1/dataset/packs/punjab-heritage")
    assert unauth.status_code == 401
    assert unauth.json()["error"]["code"] == "unauthorized"

    token = _get_token(client)
    headers = {"Authorization": f"Bearer {token}"}

    pk = client.get("/api/v1/dataset/packs/punjab-heritage", headers=headers)
    assert pk.status_code == 200
    assert len(pk.json()["places"]) >= 2

    pk_404 = client.get("/api/v1/dataset/packs/nonexistent", headers=headers)
    assert pk_404.status_code == 404
    assert pk_404.json()["error"]["code"] == "pack_not_found"

    pl = client.get("/api/v1/places?q=Rohtas", headers=headers)
    assert pl.status_code == 200
    assert any(p["id"] == "rohtas-fort" for p in pl.json()["places"])

    maps = client.get("/api/v1/maps/config", headers=headers)
    assert maps.status_code == 200
    assert "maps_js_api_key" in maps.json()


def test_recognize_endpoint_mocked_gemini_and_cache(client: TestClient, monkeypatch):
    token = _get_token(client)
    headers = {"Authorization": f"Bearer {token}"}

    mock_gemini = MagicMock(
        return_value={
            "name": "Badshahi Mosque",
            "city": "Lahore",
            "province": "Punjab",
            "confidence": "high",
            "history": "Built by Aurangzeb in 1673 in Lahore.",
            "built_in": "1671-1673",
            "famous_for": "Red sandstone courtyard and marble domes",
        }
    )
    monkeypatch.setattr("backend.app.routers.recognize.call_gemini_recognize", mock_gemini)

    jpeg = _make_jpeg_bytes((15, 76, 58))
    r1 = client.post(
        "/api/v1/recognize",
        headers=headers,
        files={"image": ("mosque.jpg", jpeg, "image/jpeg")},
    )
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["place_id"] == "badshahi-mosque"
    assert d1["catalogued"] is True
    assert d1["confidence"] == "high"
    assert mock_gemini.call_count == 1

    # Second identical upload hits cache without calling Gemini again
    r2 = client.post(
        "/api/v1/recognize",
        headers=headers,
        files={"image": ("mosque.jpg", jpeg, "image/jpeg")},
    )
    assert r2.status_code == 200
    assert mock_gemini.call_count == 1

    # Invalid image rejected cleanly
    bad = client.post(
        "/api/v1/recognize",
        headers=headers,
        files={"image": ("fake.jpg", b"not-an-image", "image/jpeg")},
    )
    assert bad.status_code == 400
    assert bad.json()["error"]["code"] == "invalid_image"


def test_recognize_unknown_branch(client: TestClient, monkeypatch):
    token = _get_token(client)
    headers = {"Authorization": f"Bearer {token}"}

    monkeypatch.setattr(
        "backend.app.routers.recognize.call_gemini_recognize",
        lambda *_args, **_kwargs: {
            "name": "Unknown",
            "city": "",
            "province": "",
            "confidence": "low",
            "history": "This does not appear to be a historical place of Pakistan.",
            "built_in": "",
            "famous_for": "",
        },
    )

    jpeg = _make_jpeg_bytes((200, 120, 40))
    r = client.post(
        "/api/v1/recognize",
        headers=headers,
        files={"image": ("food.jpg", jpeg, "image/jpeg")},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["name"] == "Unknown"
    assert data["confidence"] == "low"
    assert data["place_id"] is None
    assert data["catalogued"] is False


def test_chat_qa_first_groq_miss_cache_and_unknown_guardrail(client: TestClient, monkeypatch):
    token = _get_token(client)
    headers = {"Authorization": f"Bearer {token}"}

    groq_mock = MagicMock(return_value="Badshahi Mosque has four iconic minarets and a vast red sandstone courtyard.")
    monkeypatch.setattr("backend.app.routers.chat.complete_groq_answer", groq_mock)

    # 1. Predefined Q&A hit MUST NOT call Groq
    qa_resp = client.post(
        "/api/v1/chat",
        headers=headers,
        json={
            "place_id": "badshahi-mosque",
            "language": "en",
            "question": "Who built Badshahi Mosque?",
            "history": [],
        },
    )
    assert qa_resp.status_code == 200
    assert qa_resp.json()["source"] == "local_qa"
    assert "Aurangzeb" in qa_resp.json()["answer"]
    assert groq_mock.call_count == 0

    # 2. Unknown / low confidence recognition MUST NEVER feed guessed place to Groq
    unk_resp = client.post(
        "/api/v1/chat",
        headers=headers,
        json={
            "place_id": None,
            "recognized": {
                "name": "Unknown",
                "confidence": "low",
                "history": "This does not appear to be a historical place of Pakistan.",
            },
            "language": "en",
            "question": "Tell me about this place",
            "history": [],
        },
    )
    assert unk_resp.status_code == 200
    assert "clearer photo" in unk_resp.json()["answer"].lower()
    assert groq_mock.call_count == 0

    # 3. Q&A miss calls Groq once, then caches subsequent identical question
    miss1 = client.post(
        "/api/v1/chat",
        headers=headers,
        json={
            "place_id": "badshahi-mosque",
            "language": "en",
            "question": "Is photography allowed inside the courtyard during golden hour?",
            "history": [],
        },
    )
    assert miss1.status_code == 200
    assert miss1.json()["source"] == "groq"
    assert groq_mock.call_count == 1

    miss2 = client.post(
        "/api/v1/chat",
        headers=headers,
        json={
            "place_id": "badshahi-mosque",
            "language": "en",
            "question": "Is photography allowed inside the courtyard during golden hour?",
            "history": [],
        },
    )
    assert miss2.status_code == 200
    assert miss2.json()["source"] == "cache"
    assert groq_mock.call_count == 1
