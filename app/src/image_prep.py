"""On-device image preprocessing: EXIF rotate, metadata strip, resize <=1024px, JPEG <=350KB."""

from __future__ import annotations

import io
from pathlib import Path
from PIL import Image, ImageOps


def prepare_image_bytes(source: bytes | str | Path, max_edge: int = 1024, target_bytes: int = 350_000) -> bytes:
    """Auto-orient from EXIF, strip all metadata, resize, and compress to JPEG."""
    raw = Path(source).read_bytes() if isinstance(source, (str, Path)) else source
    with Image.open(io.BytesIO(raw)) as img:
        oriented = ImageOps.exif_transpose(img)
        rgb = oriented.convert("RGB")
        rgb.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)

        # Strip EXIF/GPS by saving a fresh RGB image without info/exif
        quality = 80
        out = io.BytesIO()
        rgb.save(out, format="JPEG", quality=quality, optimize=True)
        while out.tell() > target_bytes and quality > 45:
            quality -= 10
            out = io.BytesIO()
            rgb.save(out, format="JPEG", quality=quality, optimize=True)
        return out.getvalue()
