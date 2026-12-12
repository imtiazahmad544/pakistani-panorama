"""Validate data/places/*.json and build seed, pack payloads, hashes, and manifest.

Produces:
- data/built_packs/<pack_id>.json
- data/manifest.json
- data/full_catalog.json (backend seed with all places, packs, Q&A, reference cities)
- app/assets/seed/places_seed.json (bundled offline seed for the Flet mobile app)
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLACES_DIR = ROOT / "data" / "places"
PACKS_FILE = ROOT / "data" / "packs.json"
CITIES_FILE = ROOT / "data" / "reference_cities.json"
GENERAL_QA_FILE = ROOT / "data" / "qa" / "general_qa.json"
BUILT_PACKS_DIR = ROOT / "data" / "built_packs"
MANIFEST_FILE = ROOT / "data" / "manifest.json"
FULL_CATALOG_FILE = ROOT / "data" / "full_catalog.json"
APP_SEED_FILE = ROOT / "app" / "assets" / "seed" / "places_seed.json"

DATASET_VERSION = 1

REQUIRED_STR_FIELDS = [
    "id",
    "slug",
    "name_en",
    "name_ur",
    "city_en",
    "city_ur",
    "province",
    "era_en",
    "era_ur",
    "built_period",
    "builder_en",
    "builder_ur",
    "architecture_style_en",
    "architecture_style_ur",
    "material_en",
    "material_ur",
    "famous_for_en",
    "famous_for_ur",
    "summary_en",
    "summary_ur",
    "description_en",
    "description_ur",
    "audio_script_en",
    "audio_script_ur",
    "timings_en",
    "timings_ur",
    "ticket_en",
    "ticket_ur",
    "how_to_reach_en",
    "how_to_reach_ur",
    "visiting_notes_en",
    "visiting_notes_ur",
    "visiting_last_verified",
]


def validate_place(place: dict) -> list[str]:
    errors: list[str] = []
    pid = place.get("id", "<unknown>")
    for field in REQUIRED_STR_FIELDS:
        val = place.get(field)
        if not isinstance(val, str) or not val.strip():
            errors.append(f"{pid}: missing or empty '{field}'")

    lat = place.get("latitude")
    lng = place.get("longitude")
    if not isinstance(lat, (int, float)) or not (23.5 <= lat <= 37.5):
        errors.append(f"{pid}: latitude {lat!r} out of Pakistan bounds [23.5, 37.5]")
    if not isinstance(lng, (int, float)) or not (60.5 <= lng <= 77.9):
        errors.append(f"{pid}: longitude {lng!r} out of Pakistan bounds [60.5, 77.9]")

    if not place.get("categories"):
        errors.append(f"{pid}: categories must be non-empty")
    if not place.get("facts_en") or not place.get("facts_ur"):
        errors.append(f"{pid}: facts_en and facts_ur must be non-empty")

    images = place.get("images", [])
    if not images:
        errors.append(f"{pid}: must include at least one image/plate entry")
    for idx, img in enumerate(images):
        if not img.get("credit") or not img.get("licence"):
            errors.append(f"{pid}: image[{idx}] missing credit or licence")

    sources = place.get("sources", [])
    if not sources:
        errors.append(f"{pid}: must include at least one source")
    return errors


def build_core_qa(place: dict) -> list[dict]:
    """Generate the 8-intent bilingual Q&A items per place (matches §2.1 & §11.2)."""
    pid = place["id"]
    name_en = place["name_en"]
    name_ur = place["name_ur"]
    short_en = name_en.split("(")[0].strip()

    intents = [
        (
            "history",
            f"Tell me about the history of {name_en}.",
            f"{name_ur} کی تاریخ کیا ہے؟",
            [
                f"history of {short_en}",
                f"about {short_en}",
                f"{short_en} history",
                f"{short_en} ki tareekh",
                f"{short_en} kya hai",
                f"tell me about {short_en}",
            ],
            f"{place['summary_en']} {place['description_en']}",
            f"{place['summary_ur']} {place['description_ur']}",
        ),
        (
            "built_in",
            f"When was {name_en} built?",
            f"{name_ur} کب تعمیر ہوا؟",
            [
                f"when was {short_en} built",
                f"{short_en} built year",
                f"{short_en} kab bana",
                f"{short_en} kab tameer hua",
                f"era of {short_en}",
            ],
            f"{name_en} dates to {place['built_period']} ({place['era_en']}).",
            f"{name_ur} کی تعمیر {place['built_period']} ({place['era_ur']}) میں ہوئی۔",
        ),
        (
            "builder",
            f"Who built {name_en}?",
            f"{name_ur} کس نے بنوایا؟",
            [
                f"who built {short_en}",
                f"builder of {short_en}",
                f"{short_en} kis ne banwaya",
                f"who constructed {short_en}",
            ],
            f"{name_en} is associated with: {place['builder_en']}.",
            f"{name_ur} کی تعمیر {place['builder_ur']} سے منسوب ہے۔",
        ),
        (
            "famous_for",
            f"What is {name_en} famous for?",
            f"{name_ur} کس لیے مشہور ہے؟",
            [
                f"what is {short_en} famous for",
                f"famous for {short_en}",
                f"{short_en} kyun mashhoor hai",
                f"highlights of {short_en}",
            ],
            place["famous_for_en"],
            place["famous_for_ur"],
        ),
        (
            "architecture",
            f"What is the architecture and material of {name_en}?",
            f"{name_ur} کا طرزِ تعمیر اور تعمیراتی سامان کیا ہے؟",
            [
                f"{short_en} architecture",
                f"{short_en} style",
                f"{short_en} material",
                f"{short_en} kis cheez se bana hai",
            ],
            f"Style: {place['architecture_style_en']}. Materials: {place['material_en']}.",
            f"طرزِ تعمیر: {place['architecture_style_ur']}۔ تعمیراتی مواد: {place['material_ur']}۔",
        ),
        (
            "timings",
            f"What are the visiting timings of {name_en}?",
            f"{name_ur} کے سیر و سیاحت کے اوقات کیا ہیں؟",
            [
                f"{short_en} timings",
                f"{short_en} opening hours",
                f"{short_en} kab khulta hai",
                f"when to visit {short_en}",
            ],
            f"{place['timings_en']} (Last verified: {place['visiting_last_verified']})",
            f"{place['timings_ur']} (آخری تصدیق: {place['visiting_last_verified']})",
        ),
        (
            "ticket",
            f"What is the ticket price for {name_en}?",
            f"{name_ur} کا داخلہ ٹکٹ کتنا ہے؟",
            [
                f"{short_en} ticket",
                f"{short_en} ticket price",
                f"{short_en} entry fee",
                f"{short_en} ka ticket",
            ],
            f"{place['ticket_en']} (Last verified: {place['visiting_last_verified']})",
            f"{place['ticket_ur']} (آخری تصدیق: {place['visiting_last_verified']})",
        ),
        (
            "how_to_reach",
            f"How to reach {name_en}?",
            f"{name_ur} کیسے پہنچا جا سکتا ہے؟",
            [
                f"how to reach {short_en}",
                f"directions to {short_en}",
                f"where is {short_en}",
                f"{short_en} kaise jayen",
                f"{short_en} kahan hai",
            ],
            f"Located in {place['city_en']}, {place['province']}. {place['how_to_reach_en']}",
            f"{place['city_ur']}، {place['province']} میں واقع ہے۔ {place['how_to_reach_ur']}",
        ),
    ]

    qa_list: list[dict] = []
    for intent, q_en, q_ur, aliases, a_en, a_ur in intents:
        qa_list.append(
            {
                "id": f"{pid}__{intent}",
                "place_id": pid,
                "intent": intent,
                "question_en": q_en,
                "question_ur": q_ur,
                "aliases": aliases,
                "answer_en": a_en,
                "answer_ur": a_ur,
                "origin": "generated",
            }
        )
    return qa_list


def build() -> int:
    place_files = sorted(PLACES_DIR.glob("*.json"))
    if not place_files:
        print("ERROR: No place JSON files found under data/places/", file=sys.stderr)
        return 1

    places: list[dict] = []
    all_errors: list[str] = []
    for pf in place_files:
        data = json.loads(pf.read_text(encoding="utf-8"))
        all_errors.extend(validate_place(data))
        data["qa_items"] = build_core_qa(data)
        places.append(data)

    if all_errors:
        print("Validation errors found:", file=sys.stderr)
        for err in all_errors:
            print("  -", err, file=sys.stderr)
        return 1

    packs_def = json.loads(PACKS_FILE.read_text(encoding="utf-8"))
    cities = json.loads(CITIES_FILE.read_text(encoding="utf-8"))
    general_qa = json.loads(GENERAL_QA_FILE.read_text(encoding="utf-8"))

    places_by_id = {p["id"]: p for p in places}
    BUILT_PACKS_DIR.mkdir(parents=True, exist_ok=True)
    APP_SEED_FILE.parent.mkdir(parents=True, exist_ok=True)

    built_packs_meta: list[dict] = []
    for pack in packs_def:
        pack_places = []
        for pid in pack["place_ids"]:
            if pid not in places_by_id:
                print(f"ERROR: Pack {pack['id']} references missing place {pid}", file=sys.stderr)
                return 1
            pack_places.append(places_by_id[pid])

        pack_meta = {
            "id": pack["id"],
            "title_en": pack["title_en"],
            "title_ur": pack["title_ur"],
            "description_en": pack["description_en"],
            "description_ur": pack["description_ur"],
            "province": pack["province"],
            "version": pack["version"],
            "place_ids": pack["place_ids"],
        }
        # Canonical deterministic JSON for hash + size calculation
        pack_payload = {"pack": pack_meta, "places": pack_places}
        raw_bytes = json.dumps(pack_payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        digest = hashlib.sha256(raw_bytes).hexdigest()

        pack_meta["size_bytes"] = len(raw_bytes)
        pack_meta["sha256"] = digest
        built_packs_meta.append(pack_meta)

        # Write pack payload with complete metadata
        full_pack_payload = {"pack": pack_meta, "places": pack_places}
        (BUILT_PACKS_DIR / f"{pack['id']}.json").write_text(
            json.dumps(full_pack_payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    bundled_places = [p for p in places if p.get("bundled", True)]
    manifest = {
        "dataset_version": DATASET_VERSION,
        "bundled_count": len(bundled_places),
        "total_count": len(places),
        "packs": built_packs_meta,
    }
    MANIFEST_FILE.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    full_catalog = {
        "dataset_version": DATASET_VERSION,
        "places": places,
        "packs": built_packs_meta,
        "reference_cities": cities,
        "general_qa": general_qa,
    }
    FULL_CATALOG_FILE.write_text(json.dumps(full_catalog, ensure_ascii=False, indent=2), encoding="utf-8")

    app_seed = {
        "dataset_version": DATASET_VERSION,
        "places": bundled_places,
        "packs": built_packs_meta,
        "reference_cities": cities,
        "general_qa": general_qa,
    }
    APP_SEED_FILE.write_text(json.dumps(app_seed, ensure_ascii=False, indent=2), encoding="utf-8")

    total_qa = sum(len(p["qa_items"]) for p in places) + len(general_qa)
    print(
        f"Seed build OK: {len(places)} total places "
        f"({len(bundled_places)} bundled, {len(places) - len(bundled_places)} in {len(built_packs_meta)} packs), "
        f"{total_qa} Q&A items, {len(cities)} reference cities."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(build())
