"""Unit tests for Q&A matcher, bilingual search, geo utilities, and speech splitting."""

from __future__ import annotations

import json
from pathlib import Path

from app.src.geo import build_directions_url, haversine_km, sort_places_nearby
from app.src.qa_matcher import match_local_qa as client_match_local_qa
from app.src.search import search_places
from app.src.tts import split_sentences_for_speech
from backend.app.services.qa_matcher import match_local_qa, normalize_query

SEED_FILE = Path(__file__).resolve().parent.parent.parent / "app" / "assets" / "seed" / "places_seed.json"


def _load_seed() -> dict:
    return json.loads(SEED_FILE.read_text(encoding="utf-8"))


def test_normalize_query_strips_punctuation_and_diacritics():
    assert normalize_query("  Badshahi Mosque?! ") == "badshahi mosque"
    assert normalize_query("Takht-i-Bahi's history") == "takht i bahi s history"


def test_qa_matcher_exact_alias_and_roman_urdu():
    seed = _load_seed()
    badshahi = next(p for p in seed["places"] if p["id"] == "badshahi-mosque")
    qa_items = badshahi["qa_items"]

    # Exact English
    hit1 = match_local_qa("Who built Badshahi Mosque?", qa_items)
    assert hit1 is not None
    assert hit1["tier"] == "exact_local"
    assert hit1["qa"]["intent"] == "builder"

    # Roman Urdu alias
    hit2 = match_local_qa("Badshahi Mosque ki tareekh", qa_items)
    assert hit2 is not None
    assert hit2["qa"]["intent"] == "history"

    # Fuzzy Roman Urdu question
    hit3 = match_local_qa("Badshahi masjid kab banwaya gaya", qa_items)
    assert hit3 is not None
    assert hit3["qa"]["intent"] in {"built_in", "builder"}

    # Client parity
    client_hit = client_match_local_qa("Badshahi Mosque ticket price", qa_items)
    assert client_hit is not None
    assert client_hit["qa"]["intent"] == "ticket"


def test_qa_matcher_misses_unrelated_question():
    seed = _load_seed()
    badshahi = next(p for p in seed["places"] if p["id"] == "badshahi-mosque")
    miss = match_local_qa("What is the capital of Brazil?", badshahi["qa_items"])
    assert miss is None


def test_haversine_and_nearby_sorting():
    # Lahore to Islamabad (~260-290 km straight line)
    dist = haversine_km(31.5497, 74.3436, 33.6844, 73.0479)
    assert 240.0 < dist < 310.0

    seed = _load_seed()
    sorted_list = sort_places_nearby(seed["places"], 31.5880, 74.3106)
    assert sorted_list[0][1]["id"] == "badshahi-mosque"
    assert sorted_list[0][0] == 0.0


def test_directions_url():
    url = build_directions_url(31.5880, 74.3106, "Badshahi Mosque")
    assert "https://www.google.com/maps/dir/" in url
    assert "31.588000,74.310600" in url


def test_bilingual_and_roman_urdu_search():
    seed = _load_seed()
    places = seed["places"]

    res_en = search_places(places, query="Rohtas")
    assert any(p["id"] == "rohtas-fort" for p in res_en)

    res_ur = search_places(places, query="بادشاہی")
    assert any(p["id"] == "badshahi-mosque" for p in res_ur)

    res_roman = search_places(places, query="qila lahore")
    assert any(p["id"] == "lahore-fort" for p in res_roman)

    res_unesco = search_places(places, category="unesco")
    assert len(res_unesco) >= 5
    assert all(p["unesco"] for p in res_unesco)


def test_sentence_splitting_en_and_ur():
    en = split_sentences_for_speech("Built in 1673. It stands in Lahore! Isn't it grand?")
    assert len(en) == 3

    ur = split_sentences_for_speech("یہ مسجد لاہور میں واقع ہے۔ اسے اورنگزیب نے بنوایا۔")
    assert len(ur) == 2
