"""Generate crisp PNG icon and splash artwork in app/assets/ using Pillow."""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw

ASSETS = Path(__file__).resolve().parent.parent / "app" / "assets"


def draw_heritage_mark(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: float) -> None:
    gold = (197, 155, 39, 255)
    cream = (248, 246, 241, 255)
    emerald = (15, 76, 58, 255)

    r = int(190 * scale)
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=gold, width=max(4, int(10 * scale)))

    # Base plinth
    w = int(240 * scale)
    h_base = int(34 * scale)
    y_bottom = cy + int(110 * scale)
    draw.rectangle((cx - w // 2, y_bottom - h_base, cx + w // 2, y_bottom), fill=cream)

    # Dome body
    dw = int(180 * scale)
    dh = int(130 * scale)
    draw.chord(
        (cx - dw // 2, y_bottom - h_base - dh, cx + dw // 2, y_bottom - h_base + dh // 2),
        180,
        360,
        fill=cream,
    )
    draw.rectangle(
        (cx - dw // 2, y_bottom - h_base - dh // 4, cx + dw // 2, y_bottom - h_base),
        fill=cream,
    )

    # Pointed inner arch
    aw = int(84 * scale)
    ah = int(96 * scale)
    draw.chord(
        (cx - aw // 2, y_bottom - ah, cx + aw // 2, y_bottom + ah // 2),
        180,
        360,
        fill=emerald,
    )
    draw.rectangle((cx - aw // 2, y_bottom - ah // 3, cx + aw // 2, y_bottom), fill=emerald)

    # Spire + crescent
    top_y = y_bottom - h_base - dh // 2 - int(48 * scale)
    draw.rectangle(
        (cx - max(2, int(4 * scale)), top_y, cx + max(2, int(4 * scale)), top_y + int(36 * scale)),
        fill=gold,
    )
    cr = int(14 * scale)
    draw.ellipse((cx - cr, top_y - cr * 2, cx + cr, top_y), fill=gold)


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    # 512x512 App Icon
    icon = Image.new("RGBA", (512, 512), (15, 76, 58, 255))
    draw_heritage_mark(ImageDraw.Draw(icon), 256, 266, 1.0)
    icon.save(ASSETS / "icon.png", format="PNG")

    # 1080x1920 Splash Screen
    splash = Image.new("RGBA", (1080, 1920), (15, 76, 58, 255))
    draw_heritage_mark(ImageDraw.Draw(splash), 540, 880, 1.5)
    splash.save(ASSETS / "splash.png", format="PNG")
    print("Generated app/assets/icon.png and app/assets/splash.png")


if __name__ == "__main__":
    main()
