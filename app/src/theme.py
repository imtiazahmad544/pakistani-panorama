"""Heritage design tokens for Pakistani Panorama (deep green & gold palette)."""

from __future__ import annotations

PALETTE = {
    "bg": "#F8F6F1",           # Warm parchment off-white
    "surface": "#EFECE3",      # Subtle sand card surface
    "card": "#FFFFFF",         # Clean card surface
    "primary": "#0F4C3A",      # Deep Pakistani heritage emerald green
    "primary_dark": "#093226", # Darker emerald for headers/hero
    "primary_soft": "#E3EFEA", # Soft sage tint for chips/badges
    "gold": "#C59B27",         # Heritage brass/gold accent
    "gold_soft": "#FBF5E3",    # Soft gold badge fill
    "terracotta": "#B85D3B",   # Mughal sandstone accent
    "ink": "#16241F",          # Deep ink text
    "muted": "#5A6B64",        # Secondary label text
    "border": "#DDD6C5",       # Warm hairline border
    "error": "#B3261E",        # Error crimson
    "error_soft": "#FDECEC",
    "success": "#1E6B43",      # Verified green
    "success_soft": "#E6F4EC",
    "warning": "#9A6700",      # Medium confidence / offline amber
    "warning_soft": "#FFF7E0",
}

MOTIF_COLORS: dict[str, tuple[str, str]] = {
    "mosque": ("#0F4C3A", "#C59B27"),
    "fort": ("#7A3E2E", "#D9A441"),
    "tomb": ("#1B4965", "#C59B27"),
    "archaeology": ("#6B4E31", "#E0B973"),
    "stupa": ("#5C4B3B", "#D8B26E"),
    "palace": ("#6E2E4A", "#D4AF37"),
    "garden": ("#1E5F3E", "#C59B27"),
    "monument": ("#1A3C34", "#D4AF37"),
    "temple": ("#7B4A2E", "#D9A441"),
}

CATEGORY_LABELS = {
    "all": {"en": "All", "ur": "سب"},
    "mosque": {"en": "Mosques", "ur": "مساجد"},
    "fort": {"en": "Forts", "ur": "قلعے"},
    "tomb": {"en": "Tombs & Shrines", "ur": "مقابر و مزارات"},
    "archaeology": {"en": "Archaeology", "ur": "آثارِ قدیمہ"},
    "palace": {"en": "Palaces", "ur": "محلات"},
    "garden": {"en": "Gardens", "ur": "باغات"},
    "monument": {"en": "Monuments", "ur": "یادگاریں"},
    "temple": {"en": "Temples & Shrines", "ur": "مندر و گردوارے"},
    "unesco": {"en": "UNESCO", "ur": "یونیسکو"},
}
