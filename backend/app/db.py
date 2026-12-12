"""SQLite engine, session helper, and catalogue seeding from data/full_catalog.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterator

from sqlmodel import Session, SQLModel, create_engine, select

from .config import settings
from .models import Pack, Place, PlaceImage, PlaceSource, QAItem, ReferenceCity

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
FULL_CATALOG_FILE = DATA_DIR / "full_catalog.json"

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, echo=False, connect_args=connect_args)


def get_session() -> Iterator[Session]:
    with Session(engine) as session:
        yield session


def _load_catalog():
    """Load catalogue from JSON, or reassemble gzipped base64 parts (Vercel bundle)."""
    if FULL_CATALOG_FILE.exists():
        return json.loads(FULL_CATALOG_FILE.read_text(encoding="utf-8"))
    parts = sorted(DATA_DIR.glob("catalog.gz.b64.part*"))
    if not parts:
        return None
    import base64, gzip
    raw = gzip.decompress(base64.b64decode("".join(p.read_text() for p in parts)))
    return json.loads(raw.decode("utf-8"))


def init_db_and_seed() -> None:
    SQLModel.metadata.create_all(engine)
    catalog = _load_catalog()
    if catalog is None:
        return
    with Session(engine) as session:
        existing_count = len(session.exec(select(Place.id)).all())
        if existing_count >= len(catalog.get("places", [])):
            return

        # Clear static catalogue tables and re-seed cleanly
        for model in (PlaceImage, PlaceSource, QAItem, Place, Pack, ReferenceCity):
            rows = session.exec(select(model)).all()
            for r in rows:
                session.delete(r)
        session.commit()

        for p in catalog.get("places", []):
            session.add(
                Place(
                    id=p["id"],
                    slug=p["slug"],
                    pack_id=p.get("pack_id"),
                    bundled=p.get("bundled", True),
                    unesco=p.get("unesco", False),
                    name_en=p["name_en"],
                    name_ur=p["name_ur"],
                    aliases_json=json.dumps(p.get("aliases", []), ensure_ascii=False),
                    city_en=p["city_en"],
                    city_ur=p["city_ur"],
                    province=p["province"],
                    latitude=p["latitude"],
                    longitude=p["longitude"],
                    categories_json=json.dumps(p.get("categories", []), ensure_ascii=False),
                    era_en=p["era_en"],
                    era_ur=p["era_ur"],
                    built_period=p["built_period"],
                    builder_en=p["builder_en"],
                    builder_ur=p["builder_ur"],
                    architecture_style_en=p["architecture_style_en"],
                    architecture_style_ur=p["architecture_style_ur"],
                    material_en=p["material_en"],
                    material_ur=p["material_ur"],
                    famous_for_en=p.get("famous_for_en", ""),
                    famous_for_ur=p.get("famous_for_ur", ""),
                    summary_en=p["summary_en"],
                    summary_ur=p["summary_ur"],
                    description_en=p["description_en"],
                    description_ur=p["description_ur"],
                    facts_en_json=json.dumps(p.get("facts_en", []), ensure_ascii=False),
                    facts_ur_json=json.dumps(p.get("facts_ur", []), ensure_ascii=False),
                    audio_script_en=p["audio_script_en"],
                    audio_script_ur=p["audio_script_ur"],
                    timings_en=p.get("timings_en", ""),
                    timings_ur=p.get("timings_ur", ""),
                    ticket_en=p.get("ticket_en", ""),
                    ticket_ur=p.get("ticket_ur", ""),
                    how_to_reach_en=p.get("how_to_reach_en", ""),
                    how_to_reach_ur=p.get("how_to_reach_ur", ""),
                    visiting_notes_en=p["visiting_notes_en"],
                    visiting_notes_ur=p["visiting_notes_ur"],
                    visiting_last_verified=p["visiting_last_verified"],
                    dataset_version=p.get("dataset_version", catalog.get("dataset_version", 1)),
                )
            )
            for idx, img in enumerate(p.get("images", [])):
                session.add(
                    PlaceImage(
                        place_id=p["id"],
                        kind=img.get("kind", "hero"),
                        url_or_path=img.get("url_or_path"),
                        motif=img.get("motif", "monument"),
                        caption_en=img.get("caption_en", ""),
                        caption_ur=img.get("caption_ur", ""),
                        credit=img.get("credit", ""),
                        licence=img.get("licence", ""),
                        sort_order=img.get("sort_order", idx),
                    )
                )
            for src in p.get("sources", []):
                session.add(
                    PlaceSource(
                        place_id=p["id"],
                        title=src["title"],
                        url=src["url"],
                        accessed=src["accessed"],
                    )
                )
            for qa in p.get("qa_items", []):
                session.add(
                    QAItem(
                        id=qa["id"],
                        place_id=qa["place_id"],
                        intent=qa["intent"],
                        question_en=qa["question_en"],
                        question_ur=qa["question_ur"],
                        aliases_json=json.dumps(qa.get("aliases", []), ensure_ascii=False),
                        answer_en=qa["answer_en"],
                        answer_ur=qa["answer_ur"],
                        origin=qa.get("origin", "generated"),
                    )
                )

        for qa in catalog.get("general_qa", []):
            session.add(
                QAItem(
                    id=qa["id"],
                    place_id=qa["place_id"],
                    intent=qa["intent"],
                    question_en=qa["question_en"],
                    question_ur=qa["question_ur"],
                    aliases_json=json.dumps(qa.get("aliases", []), ensure_ascii=False),
                    answer_en=qa["answer_en"],
                    answer_ur=qa["answer_ur"],
                    origin=qa.get("origin", "curated"),
                )
            )

        for pk in catalog.get("packs", []):
            session.add(
                Pack(
                    id=pk["id"],
                    title_en=pk["title_en"],
                    title_ur=pk["title_ur"],
                    description_en=pk["description_en"],
                    description_ur=pk["description_ur"],
                    province=pk["province"],
                    version=pk["version"],
                    size_bytes=pk["size_bytes"],
                    sha256=pk["sha256"],
                    place_ids_json=json.dumps(pk.get("place_ids", []), ensure_ascii=False),
                )
            )

        for city in catalog.get("reference_cities", []):
            session.add(
                ReferenceCity(
                    id=city["id"],
                    name_en=city["name_en"],
                    name_ur=city["name_ur"],
                    province=city["province"],
                    latitude=city["latitude"],
                    longitude=city["longitude"],
                )
            )

        session.commit()


def place_to_dict(place: Place, session: Session) -> dict:
    images = session.exec(
        select(PlaceImage).where(PlaceImage.place_id == place.id).order_by(PlaceImage.sort_order)
    ).all()
    sources = session.exec(select(PlaceSource).where(PlaceSource.place_id == place.id)).all()
    qas = session.exec(select(QAItem).where(QAItem.place_id == place.id)).all()
    return {
        "id": place.id,
        "slug": place.slug,
        "pack_id": place.pack_id,
        "bundled": place.bundled,
        "unesco": place.unesco,
        "name_en": place.name_en,
        "name_ur": place.name_ur,
        "aliases": json.loads(place.aliases_json),
        "city_en": place.city_en,
        "city_ur": place.city_ur,
        "province": place.province,
        "latitude": place.latitude,
        "longitude": place.longitude,
        "categories": json.loads(place.categories_json),
        "era_en": place.era_en,
        "era_ur": place.era_ur,
        "built_period": place.built_period,
        "builder_en": place.builder_en,
        "builder_ur": place.builder_ur,
        "architecture_style_en": place.architecture_style_en,
        "architecture_style_ur": place.architecture_style_ur,
        "material_en": place.material_en,
        "material_ur": place.material_ur,
        "famous_for_en": place.famous_for_en,
        "famous_for_ur": place.famous_for_ur,
        "summary_en": place.summary_en,
        "summary_ur": place.summary_ur,
        "description_en": place.description_en,
        "description_ur": place.description_ur,
        "facts_en": json.loads(place.facts_en_json),
        "facts_ur": json.loads(place.facts_ur_json),
        "audio_script_en": place.audio_script_en,
        "audio_script_ur": place.audio_script_ur,
        "timings_en": place.timings_en,
        "timings_ur": place.timings_ur,
        "ticket_en": place.ticket_en,
        "ticket_ur": place.ticket_ur,
        "how_to_reach_en": place.how_to_reach_en,
        "how_to_reach_ur": place.how_to_reach_ur,
        "visiting_notes_en": place.visiting_notes_en,
        "visiting_notes_ur": place.visiting_notes_ur,
        "visiting_last_verified": place.visiting_last_verified,
        "dataset_version": place.dataset_version,
        "images": [
            {
                "kind": img.kind,
                "url_or_path": img.url_or_path,
                "motif": img.motif,
                "caption_en": img.caption_en,
                "caption_ur": img.caption_ur,
                "credit": img.credit,
                "licence": img.licence,
                "sort_order": img.sort_order,
            }
            for img in images
        ],
        "sources": [
            {"title": s.title, "url": s.url, "accessed": s.accessed}
            for s in sources
        ],
        "qa_items": [
            {
                "id": q.id,
                "place_id": q.place_id,
                "intent": q.intent,
                "question_en": q.question_en,
                "question_ur": q.question_ur,
                "aliases": json.loads(q.aliases_json),
                "answer_en": q.answer_en,
                "answer_ur": q.answer_ur,
                "origin": q.origin,
            }
            for q in qas
        ],
    }
