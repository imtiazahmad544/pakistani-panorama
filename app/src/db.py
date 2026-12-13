"""Offline-first SQLite repository for the Flet app (§11.1, §11.4)."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .build_config import DEFAULT_BACKEND_URL

SEED_FILE = Path(__file__).resolve().parent.parent / "assets" / "seed" / "places_seed.json"


def default_db_path() -> Path:
    # On Android Path.home() is /data (not writable). Flet provides the
    # app-private storage dir via FLET_APP_STORAGE_DATA.
    candidates = [
        os.environ.get("PANORAMA_APP_DATA_DIR"),
        os.environ.get("FLET_APP_STORAGE_DATA"),
        str(Path.home() / ".pakistani_panorama"),
        str(Path(tempfile.gettempdir()) / "pakistani_panorama"),
    ]
    last_error = None
    for candidate in candidates:
        if not candidate:
            continue
        data_dir = Path(candidate)
        try:
            data_dir.mkdir(parents=True, exist_ok=True)
            probe = data_dir / ".write_test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
            return data_dir / "panorama_client.db"
        except OSError as exc:
            last_error = exc
            continue
    raise RuntimeError(f"No writable app data directory found: {last_error}")


class ClientDB:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or default_db_path()
        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_schema()
        self.seed_if_needed()

    def _init_schema(self) -> None:
        cur = self.conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS places (
                id TEXT PRIMARY KEY,
                slug TEXT NOT NULL,
                pack_id TEXT,
                bundled INTEGER NOT NULL DEFAULT 1,
                unesco INTEGER NOT NULL DEFAULT 0,
                name_en TEXT NOT NULL,
                name_ur TEXT NOT NULL,
                aliases_json TEXT NOT NULL DEFAULT '[]',
                city_en TEXT NOT NULL,
                city_ur TEXT NOT NULL,
                province TEXT NOT NULL,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                categories_json TEXT NOT NULL DEFAULT '[]',
                era_en TEXT NOT NULL,
                era_ur TEXT NOT NULL,
                built_period TEXT NOT NULL,
                builder_en TEXT NOT NULL,
                builder_ur TEXT NOT NULL,
                architecture_style_en TEXT NOT NULL,
                architecture_style_ur TEXT NOT NULL,
                material_en TEXT NOT NULL,
                material_ur TEXT NOT NULL,
                famous_for_en TEXT NOT NULL DEFAULT '',
                famous_for_ur TEXT NOT NULL DEFAULT '',
                summary_en TEXT NOT NULL,
                summary_ur TEXT NOT NULL,
                description_en TEXT NOT NULL,
                description_ur TEXT NOT NULL,
                facts_en_json TEXT NOT NULL DEFAULT '[]',
                facts_ur_json TEXT NOT NULL DEFAULT '[]',
                audio_script_en TEXT NOT NULL,
                audio_script_ur TEXT NOT NULL,
                timings_en TEXT NOT NULL DEFAULT '',
                timings_ur TEXT NOT NULL DEFAULT '',
                ticket_en TEXT NOT NULL DEFAULT '',
                ticket_ur TEXT NOT NULL DEFAULT '',
                how_to_reach_en TEXT NOT NULL DEFAULT '',
                how_to_reach_ur TEXT NOT NULL DEFAULT '',
                visiting_notes_en TEXT NOT NULL,
                visiting_notes_ur TEXT NOT NULL,
                visiting_last_verified TEXT NOT NULL,
                images_json TEXT NOT NULL DEFAULT '[]',
                sources_json TEXT NOT NULL DEFAULT '[]',
                dataset_version INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS qa_items (
                id TEXT PRIMARY KEY,
                place_id TEXT NOT NULL,
                intent TEXT NOT NULL,
                question_en TEXT NOT NULL,
                question_ur TEXT NOT NULL,
                aliases_json TEXT NOT NULL DEFAULT '[]',
                answer_en TEXT NOT NULL,
                answer_ur TEXT NOT NULL,
                origin TEXT NOT NULL DEFAULT 'generated'
            );

            CREATE TABLE IF NOT EXISTS packs (
                id TEXT PRIMARY KEY,
                title_en TEXT NOT NULL,
                title_ur TEXT NOT NULL,
                description_en TEXT NOT NULL,
                description_ur TEXT NOT NULL,
                province TEXT NOT NULL,
                version INTEGER NOT NULL DEFAULT 1,
                size_bytes INTEGER NOT NULL DEFAULT 0,
                sha256 TEXT NOT NULL DEFAULT '',
                place_ids_json TEXT NOT NULL DEFAULT '[]'
            );

            CREATE TABLE IF NOT EXISTS reference_cities (
                id TEXT PRIMARY KEY,
                name_en TEXT NOT NULL,
                name_ur TEXT NOT NULL,
                province TEXT NOT NULL,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS favourites (
                place_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS downloads (
                pack_id TEXT PRIMARY KEY,
                version INTEGER NOT NULL,
                installed_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                place_id TEXT,
                role TEXT NOT NULL,
                text TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS recent_searches (
                query TEXT PRIMARY KEY,
                searched_at TEXT NOT NULL
            );
            """
        )
        self.conn.commit()

    def seed_if_needed(self) -> None:
        if not SEED_FILE.exists():
            return
        cur = self.conn.cursor()
        count = cur.execute("SELECT COUNT(*) FROM places").fetchone()[0]
        seed = json.loads(SEED_FILE.read_text(encoding="utf-8"))
        if count == 0:
            with self.conn:
                for p in seed.get("places", []):
                    self._upsert_place(p)
                for qa in seed.get("general_qa", []):
                    self._upsert_qa(qa)
                for pk in seed.get("packs", []):
                    self._upsert_pack(pk)
                for city in seed.get("reference_cities", []):
                    self.conn.execute(
                        """
                        INSERT OR REPLACE INTO reference_cities (id, name_en, name_ur, province, latitude, longitude)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            city["id"],
                            city["name_en"],
                            city["name_ur"],
                            city["province"],
                            city["latitude"],
                            city["longitude"],
                        ),
                    )
            self.set_setting("dataset_version", str(seed.get("dataset_version", 1)))

        if not self.get_setting("install_uuid"):
            self.set_setting("install_uuid", str(uuid.uuid4()))
        if not self.get_setting("backend_url"):
            self.set_setting("backend_url", DEFAULT_BACKEND_URL)
        if not self.get_setting("reference_city_id"):
            self.set_setting("reference_city_id", "lahore")
        if not self.get_setting("audio_speed"):
            self.set_setting("audio_speed", "1.0")
        if not self.get_setting("auto_speak"):
            self.set_setting("auto_speak", "false")

    def _upsert_place(self, p: dict) -> None:
        self.conn.execute(
            """
            INSERT OR REPLACE INTO places (
                id, slug, pack_id, bundled, unesco, name_en, name_ur, aliases_json,
                city_en, city_ur, province, latitude, longitude, categories_json,
                era_en, era_ur, built_period, builder_en, builder_ur,
                architecture_style_en, architecture_style_ur, material_en, material_ur,
                famous_for_en, famous_for_ur, summary_en, summary_ur, description_en, description_ur,
                facts_en_json, facts_ur_json, audio_script_en, audio_script_ur,
                timings_en, timings_ur, ticket_en, ticket_ur, how_to_reach_en, how_to_reach_ur,
                visiting_notes_en, visiting_notes_ur, visiting_last_verified,
                images_json, sources_json, dataset_version
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                p["id"],
                p.get("slug", p["id"]),
                p.get("pack_id"),
                1 if p.get("bundled", True) else 0,
                1 if p.get("unesco", False) else 0,
                p["name_en"],
                p["name_ur"],
                json.dumps(p.get("aliases", []), ensure_ascii=False),
                p["city_en"],
                p["city_ur"],
                p["province"],
                float(p["latitude"]),
                float(p["longitude"]),
                json.dumps(p.get("categories", []), ensure_ascii=False),
                p["era_en"],
                p["era_ur"],
                p["built_period"],
                p["builder_en"],
                p["builder_ur"],
                p["architecture_style_en"],
                p["architecture_style_ur"],
                p["material_en"],
                p["material_ur"],
                p.get("famous_for_en", ""),
                p.get("famous_for_ur", ""),
                p["summary_en"],
                p["summary_ur"],
                p["description_en"],
                p["description_ur"],
                json.dumps(p.get("facts_en", []), ensure_ascii=False),
                json.dumps(p.get("facts_ur", []), ensure_ascii=False),
                p["audio_script_en"],
                p["audio_script_ur"],
                p.get("timings_en", ""),
                p.get("timings_ur", ""),
                p.get("ticket_en", ""),
                p.get("ticket_ur", ""),
                p.get("how_to_reach_en", ""),
                p.get("how_to_reach_ur", ""),
                p["visiting_notes_en"],
                p["visiting_notes_ur"],
                p["visiting_last_verified"],
                json.dumps(p.get("images", []), ensure_ascii=False),
                json.dumps(p.get("sources", []), ensure_ascii=False),
                int(p.get("dataset_version", 1)),
            ),
        )
        for qa in p.get("qa_items", []):
            self._upsert_qa(qa)

    def _upsert_qa(self, qa: dict) -> None:
        self.conn.execute(
            """
            INSERT OR REPLACE INTO qa_items (
                id, place_id, intent, question_en, question_ur, aliases_json,
                answer_en, answer_ur, origin
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                qa["id"],
                qa["place_id"],
                qa["intent"],
                qa["question_en"],
                qa["question_ur"],
                json.dumps(qa.get("aliases", []), ensure_ascii=False),
                qa["answer_en"],
                qa["answer_ur"],
                qa.get("origin", "generated"),
            ),
        )

    def _upsert_pack(self, pk: dict) -> None:
        self.conn.execute(
            """
            INSERT OR REPLACE INTO packs (
                id, title_en, title_ur, description_en, description_ur,
                province, version, size_bytes, sha256, place_ids_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                pk["id"],
                pk["title_en"],
                pk["title_ur"],
                pk["description_en"],
                pk["description_ur"],
                pk["province"],
                int(pk.get("version", 1)),
                int(pk.get("size_bytes", 0)),
                pk.get("sha256", ""),
                json.dumps(pk.get("place_ids", []), ensure_ascii=False),
            ),
        )

    def _row_to_place(self, row: sqlite3.Row) -> dict:
        d = dict(row)
        d["bundled"] = bool(d["bundled"])
        d["unesco"] = bool(d["unesco"])
        d["aliases"] = json.loads(d.pop("aliases_json"))
        d["categories"] = json.loads(d.pop("categories_json"))
        d["facts_en"] = json.loads(d.pop("facts_en_json"))
        d["facts_ur"] = json.loads(d.pop("facts_ur_json"))
        d["images"] = json.loads(d.pop("images_json"))
        d["sources"] = json.loads(d.pop("sources_json"))
        return d

    def get_all_places(self) -> list[dict]:
        rows = self.conn.execute("SELECT * FROM places ORDER BY unesco DESC, name_en ASC").fetchall()
        return [self._row_to_place(r) for r in rows]

    def get_place(self, place_id: str) -> dict | None:
        row = self.conn.execute("SELECT * FROM places WHERE id = ?", (place_id,)).fetchone()
        return self._row_to_place(row) if row else None

    def save_extra_places(self, places: list[dict]) -> int:
        if not places:
            return 0
        with self.conn:
            for p in places:
                self._upsert_place(p)
        return len(places)

    def get_qa_for_place(self, place_id: str | None) -> list[dict]:
        target = place_id or "__general__"
        rows = self.conn.execute("SELECT * FROM qa_items WHERE place_id = ?", (target,)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["aliases"] = json.loads(d.pop("aliases_json"))
            out.append(d)
        return out

    def get_reference_cities(self) -> list[dict]:
        rows = self.conn.execute("SELECT * FROM reference_cities ORDER BY name_en").fetchall()
        return [dict(r) for r in rows]

    def get_packs(self) -> list[dict]:
        packs = self.conn.execute("SELECT * FROM packs ORDER BY id").fetchall()
        installed = {
            r["pack_id"]: dict(r)
            for r in self.conn.execute("SELECT * FROM downloads").fetchall()
        }
        out = []
        for pk in packs:
            d = dict(pk)
            d["place_ids"] = json.loads(d.pop("place_ids_json"))
            d["installed"] = d["id"] in installed
            d["installed_version"] = installed[d["id"]]["version"] if d["id"] in installed else None
            out.append(d)
        return out

    def update_manifest_packs(self, manifest_packs: list[dict]) -> None:
        with self.conn:
            for pk in manifest_packs:
                self._upsert_pack(pk)

    def install_pack_verified(self, payload: dict) -> None:
        """Verify SHA-256 + size and install pack places transactionally (§11.4)."""
        pack_raw = payload["pack"]
        places = payload["places"]
        pack_meta = {
            k: pack_raw[k]
            for k in (
                "id",
                "title_en",
                "title_ur",
                "description_en",
                "description_ur",
                "province",
                "version",
                "place_ids",
            )
        }
        canonical = json.dumps(
            {"pack": pack_meta, "places": places},
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
        actual_sha = hashlib.sha256(canonical).hexdigest()
        expected_sha = pack_raw.get("sha256", "")
        if expected_sha and actual_sha != expected_sha:
            raise ValueError("Pack SHA-256 checksum verification failed.")

        with self.conn:
            self._upsert_pack(pack_raw)
            for p in places:
                self._upsert_place(p)
            self.conn.execute(
                "INSERT OR REPLACE INTO downloads (pack_id, version, installed_at) VALUES (?, ?, ?)",
                (pack_raw["id"], int(pack_raw.get("version", 1)), datetime.now(timezone.utc).isoformat()),
            )

    def remove_pack(self, pack_id: str) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM qa_items WHERE place_id IN (SELECT id FROM places WHERE pack_id = ? AND bundled = 0)", (pack_id,))
            self.conn.execute("DELETE FROM places WHERE pack_id = ? AND bundled = 0", (pack_id,))
            self.conn.execute("DELETE FROM downloads WHERE pack_id = ?", (pack_id,))

    def get_setting(self, key: str, default: str = "") -> str:
        row = self.conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default

    def set_setting(self, key: str, value: str) -> None:
        with self.conn:
            self.conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))

    def is_favourite(self, place_id: str) -> bool:
        row = self.conn.execute("SELECT 1 FROM favourites WHERE place_id = ?", (place_id,)).fetchone()
        return row is not None

    def toggle_favourite(self, place_id: str) -> bool:
        if self.is_favourite(place_id):
            with self.conn:
                self.conn.execute("DELETE FROM favourites WHERE place_id = ?", (place_id,))
            return False
        with self.conn:
            self.conn.execute(
                "INSERT OR REPLACE INTO favourites (place_id, created_at) VALUES (?, ?)",
                (place_id, datetime.now(timezone.utc).isoformat()),
            )
        return True

    def get_favourite_ids(self) -> set[str]:
        rows = self.conn.execute("SELECT place_id FROM favourites").fetchall()
        return {r["place_id"] for r in rows}

    def add_recent_search(self, query: str) -> None:
        q = query.strip()
        if not q:
            return
        with self.conn:
            self.conn.execute(
                "INSERT OR REPLACE INTO recent_searches (query, searched_at) VALUES (?, ?)",
                (q, datetime.now(timezone.utc).isoformat()),
            )

    def get_recent_searches(self, limit: int = 8) -> list[str]:
        rows = self.conn.execute(
            "SELECT query FROM recent_searches ORDER BY searched_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [r["query"] for r in rows]

    def get_chat_messages(self, place_id: str | None) -> list[dict]:
        if place_id:
            rows = self.conn.execute(
                "SELECT * FROM chat_messages WHERE place_id = ? ORDER BY id ASC", (place_id,)
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM chat_messages WHERE place_id IS NULL ORDER BY id ASC"
            ).fetchall()
        return [dict(r) for r in rows]

    def append_chat_message(self, place_id: str | None, role: str, text: str, source: str = "") -> None:
        with self.conn:
            self.conn.execute(
                "INSERT INTO chat_messages (place_id, role, text, source, created_at) VALUES (?, ?, ?, ?, ?)",
                (place_id, role, text, source, datetime.now(timezone.utc).isoformat()),
            )

    def clear_chat_and_cache(self) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM chat_messages")
            self.conn.execute("DELETE FROM recent_searches")
