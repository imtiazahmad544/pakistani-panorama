"""Verify content integrity, schema completeness, coordinate bounds, and real pack hashes."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "data"))
from build_seed import validate_place  # noqa: E402


def main() -> int:
    places_dir = ROOT / "data" / "places"
    manifest_file = ROOT / "data" / "manifest.json"
    built_packs_dir = ROOT / "data" / "built_packs"
    app_seed_file = ROOT / "app" / "assets" / "seed" / "places_seed.json"

    errors: list[str] = []
    place_files = sorted(places_dir.glob("*.json"))
    if len(place_files) < 50:
        errors.append(f"Expected >= 50 places, found {len(place_files)}")

    for pf in place_files:
        place = json.loads(pf.read_text(encoding="utf-8"))
        errors.extend(validate_place(place))

    if not manifest_file.exists():
        errors.append("Missing data/manifest.json (run data/build_seed.py)")
    else:
        manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
        for pack in manifest.get("packs", []):
            pf = built_packs_dir / f"{pack['id']}.json"
            if not pf.exists():
                errors.append(f"Missing built pack file: {pf}")
                continue
            payload = json.loads(pf.read_text(encoding="utf-8"))
            pack_meta = {
                k: payload["pack"][k]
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
                {"pack": pack_meta, "places": payload["places"]},
                ensure_ascii=False,
                separators=(",", ":"),
            ).encode("utf-8")
            actual_hash = hashlib.sha256(canonical).hexdigest()
            if actual_hash != pack["sha256"]:
                errors.append(f"Pack {pack['id']} sha256 mismatch")
            if len(canonical) != pack["size_bytes"]:
                errors.append(f"Pack {pack['id']} size_bytes mismatch")

    if not app_seed_file.exists():
        errors.append("Missing app/assets/seed/places_seed.json")

    if errors:
        print("Content verification FAILED:", file=sys.stderr)
        for e in errors:
            print("  -", e, file=sys.stderr)
        return 1

    print(f"Content verification PASSED ({len(place_files)} places verified).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
