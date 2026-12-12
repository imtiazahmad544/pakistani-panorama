"""Application state, navigation stack, and offline/online sync controller."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from .api_client import BackendClientError, PanoramaAPIClient
from .db import ClientDB
from .tts import SpeechEngine


@dataclass
class AppState:
    db: ClientDB
    api: PanoramaAPIClient
    speech: SpeechEngine = field(default_factory=SpeechEngine)

    language: str = "en"
    screen: str = "splash"
    history_stack: list[tuple[str, dict[str, Any]]] = field(default_factory=list)

    selected_place_id: str | None = None
    recognized_context: dict[str, Any] | None = None
    last_recognition_result: dict[str, Any] | None = None
    search_query: str = ""
    selected_category: str = "all"
    selected_province: str = "all"
    audio_place_id: str | None = None

    is_offline: bool = False
    is_syncing: bool = False
    backend_health: dict[str, Any] | None = None
    maps_config: dict[str, Any] | None = None

    _render_cb: Callable[[], None] | None = None

    @classmethod
    def create(cls, db: ClientDB | None = None) -> "AppState":
        client_db = db or ClientDB()
        lang = client_db.get_setting("language", "") or "en"
        install_uuid = client_db.get_setting("install_uuid")
        backend_url = client_db.get_setting("backend_url")
        token = client_db.get_setting("install_token", "")
        api = PanoramaAPIClient(base_url=backend_url, install_uuid=install_uuid, token=token)
        return cls(
            db=client_db,
            api=api,
            language=lang,
            screen="splash",
        )

    def set_render_callback(self, cb: Callable[[], None]) -> None:
        self._render_cb = cb

    def refresh(self) -> None:
        if self._render_cb is not None:
            self._render_cb()

    def has_chosen_language(self) -> bool:
        return bool(self.db.get_setting("language", ""))

    def set_language(self, lang: str) -> None:
        self.language = "ur" if lang == "ur" else "en"
        self.db.set_setting("language", self.language)

    def set_backend_url(self, url: str) -> None:
        cleaned = url.strip().rstrip("/")
        if cleaned:
            self.db.set_setting("backend_url", cleaned)
            self.db.set_setting("install_token", "")
            self.api.base_url = cleaned
            self.api.token = ""

    def navigate(
        self,
        screen: str,
        *,
        place_id: str | None = None,
        recognized_context: dict[str, Any] | None = None,
        search_query: str | None = None,
        push_history: bool = True,
    ) -> None:
        if push_history and self.screen not in {"splash", "language"} and self.screen != screen:
            self.history_stack.append(
                (
                    self.screen,
                    {
                        "selected_place_id": self.selected_place_id,
                        "recognized_context": self.recognized_context,
                        "search_query": self.search_query,
                    },
                )
            )
            if len(self.history_stack) > 15:
                self.history_stack.pop(0)

        if place_id is not None:
            self.selected_place_id = place_id
            if screen == "audio":
                self.audio_place_id = place_id
        if recognized_context is not None:
            self.recognized_context = recognized_context
        elif screen == "guide" and place_id is not None:
            self.recognized_context = None
        if search_query is not None:
            self.search_query = search_query

        self.screen = screen
        self.refresh()

    def switch_tab(self, tab_screen: str) -> None:
        self.history_stack.clear()
        if tab_screen == "guide" and self.selected_place_id is None and self.recognized_context is None:
            pass
        self.screen = tab_screen
        self.refresh()

    def go_back(self) -> None:
        if self.history_stack:
            prev_screen, snapshot = self.history_stack.pop()
            self.screen = prev_screen
            self.selected_place_id = snapshot["selected_place_id"]
            self.recognized_context = snapshot["recognized_context"]
            self.search_query = snapshot["search_query"]
        else:
            self.screen = "home"
        self.refresh()

    def get_reference_city(self) -> dict:
        city_id = self.db.get_setting("reference_city_id", "lahore")
        cities = self.db.get_reference_cities()
        for c in cities:
            if c["id"] == city_id:
                return c
        return cities[0] if cities else {
            "id": "lahore",
            "name_en": "Lahore",
            "name_ur": "لاہور",
            "province": "Punjab",
            "latitude": 31.5497,
            "longitude": 74.3436,
        }

    def sync_with_backend(self) -> None:
        self.is_syncing = True
        try:
            self.backend_health = self.api.health()
            token = self.api.ensure_token()
            self.db.set_setting("install_token", token)
            manifest = self.api.get_manifest()
            self.db.update_manifest_packs(manifest.get("packs", []))
            self.db.set_setting("dataset_version", str(manifest.get("dataset_version", 1)))
            try:
                self.maps_config = self.api.get_maps_config()
            except BackendClientError:
                self.maps_config = None
            self.is_offline = False
        except BackendClientError:
            self.is_offline = True
        finally:
            self.is_syncing = False
            self.refresh()
