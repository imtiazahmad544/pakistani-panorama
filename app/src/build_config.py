"""Build-time configuration for Pakistani Panorama mobile client.

During release / CI APK builds, BACKEND_BASE_URL is injected here so the APK
never ships with localhost hardcoded for release. Users can also override it in Settings.
"""

from __future__ import annotations

import os

DEFAULT_BACKEND_URL: str = os.environ.get("BACKEND_BASE_URL", "http://127.0.0.1:8000")
DATASET_VERSION: int = int(os.environ.get("DATASET_VERSION", "1"))
