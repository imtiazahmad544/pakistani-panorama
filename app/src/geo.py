"""Geolocation, haversine distance, nearby sorting, and Maps directions handoff."""

from __future__ import annotations

import math
from urllib.parse import quote_plus


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in kilometres between two WGS84 coordinates."""
    r = 6371.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def sort_places_nearby(places: list[dict], lat: float, lng: float) -> list[tuple[float, dict]]:
    scored = [(haversine_km(lat, lng, p["latitude"], p["longitude"]), p) for p in places]
    scored.sort(key=lambda item: item[0])
    return scored


def build_directions_url(latitude: float, longitude: float, label: str = "") -> str:
    """Cost-free deep-link handoff to Google Maps directions (requires no API key)."""
    dest = f"{latitude:.6f},{longitude:.6f}"
    if label:
        return f"https://www.google.com/maps/dir/?api=1&destination={dest}&query={quote_plus(label)}"
    return f"https://www.google.com/maps/dir/?api=1&destination={dest}"
