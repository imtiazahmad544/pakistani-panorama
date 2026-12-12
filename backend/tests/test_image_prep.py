"""Unit tests for on-device image preprocessing (EXIF strip, resize, compression)."""

from __future__ import annotations

import io
from PIL import Image

from app.src.image_prep import prepare_image_bytes


def test_prepare_image_strips_exif_resizes_and_compresses():
    # Create oversized 2400x1600 image with fake EXIF metadata
    img = Image.new("RGB", (2400, 1600), (20, 90, 60))
    exif = Image.Exif()
    exif[0x010F] = "TestCamera"
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes(), quality=95)
    raw = buf.getvalue()

    prepared = prepare_image_bytes(raw, max_edge=1024, target_bytes=350_000)
    assert len(prepared) <= 350_000

    with Image.open(io.BytesIO(prepared)) as out:
        assert out.format == "JPEG"
        assert max(out.size) <= 1024
        assert len(out.getexif()) == 0
