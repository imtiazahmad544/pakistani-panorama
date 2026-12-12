"""HTTP client communicating only with FastAPI backend (never stores AI provider keys)."""

from __future__ import annotations

import httpx


class BackendClientError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 0) -> None:
        self.code = code
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class PanoramaAPIClient:
    def __init__(self, base_url: str, install_uuid: str, token: str = "") -> None:
        self.base_url = base_url.rstrip("/")
        self.install_uuid = install_uuid
        self.token = token

    def _headers(self) -> dict[str, str]:
        if self.token:
            return {"Authorization": f"Bearer {self.token}"}
        return {}

    def _raise_for_error(self, resp: httpx.Response) -> None:
        if resp.is_success:
            return
        try:
            body = resp.json()
            err = body.get("error", {})
            raise BackendClientError(
                err.get("code", "api_error"),
                err.get("message", resp.text),
                resp.status_code,
            )
        except BackendClientError:
            raise
        except Exception as exc:
            raise BackendClientError("http_error", f"Server error ({resp.status_code})", resp.status_code) from exc

    def ensure_token(self) -> str:
        if self.token:
            return self.token
        try:
            with httpx.Client(timeout=10.0) as client:
                r = client.post(
                    f"{self.base_url}/api/v1/installs",
                    json={"install_uuid": self.install_uuid},
                )
                self._raise_for_error(r)
                self.token = r.json()["token"]
                return self.token
        except httpx.RequestError as exc:
            raise BackendClientError("offline", "Cannot reach backend server.") from exc

    def health(self) -> dict:
        try:
            with httpx.Client(timeout=6.0) as client:
                r = client.get(f"{self.base_url}/api/v1/health")
                self._raise_for_error(r)
                return r.json()
        except httpx.RequestError as exc:
            raise BackendClientError("offline", "Backend unreachable.") from exc

    def get_manifest(self) -> dict:
        try:
            with httpx.Client(timeout=10.0) as client:
                r = client.get(f"{self.base_url}/api/v1/dataset/manifest")
                self._raise_for_error(r)
                return r.json()
        except httpx.RequestError as exc:
            raise BackendClientError("offline", "Cannot fetch dataset manifest offline.") from exc

    def download_pack(self, pack_id: str) -> dict:
        self.ensure_token()
        try:
            with httpx.Client(timeout=20.0) as client:
                r = client.get(
                    f"{self.base_url}/api/v1/dataset/packs/{pack_id}",
                    headers=self._headers(),
                )
                self._raise_for_error(r)
                return r.json()
        except httpx.RequestError as exc:
            raise BackendClientError("offline", "Network interrupted while downloading pack.") from exc

    def fetch_places(self, query: str = "", province: str = "") -> list[dict]:
        self.ensure_token()
        params: dict[str, str] = {}
        if query:
            params["q"] = query
        if province and province != "all":
            params["province"] = province
        try:
            with httpx.Client(timeout=15.0) as client:
                r = client.get(
                    f"{self.base_url}/api/v1/places",
                    params=params,
                    headers=self._headers(),
                )
                self._raise_for_error(r)
                return r.json().get("places", [])
        except httpx.RequestError as exc:
            raise BackendClientError("offline", "Cannot fetch extra places while offline.") from exc

    def get_maps_config(self) -> dict:
        self.ensure_token()
        try:
            with httpx.Client(timeout=8.0) as client:
                r = client.get(
                    f"{self.base_url}/api/v1/maps/config",
                    headers=self._headers(),
                )
                self._raise_for_error(r)
                return r.json()
        except httpx.RequestError as exc:
            raise BackendClientError("offline", "Maps config unavailable offline.") from exc

    def recognize(self, jpeg_bytes: bytes) -> dict:
        self.ensure_token()
        try:
            with httpx.Client(timeout=35.0) as client:
                r = client.post(
                    f"{self.base_url}/api/v1/recognize",
                    headers=self._headers(),
                    files={"image": ("monument.jpg", jpeg_bytes, "image/jpeg")},
                )
                self._raise_for_error(r)
                return r.json()
        except httpx.RequestError as exc:
            raise BackendClientError("offline", "Image recognition requires an internet connection.") from exc

    def chat(
        self,
        *,
        place_id: str | None,
        recognized: dict | None,
        language: str,
        question: str,
        history: list[dict],
    ) -> dict:
        self.ensure_token()
        try:
            with httpx.Client(timeout=30.0) as client:
                r = client.post(
                    f"{self.base_url}/api/v1/chat",
                    headers=self._headers(),
                    json={
                        "place_id": place_id,
                        "recognized": recognized,
                        "language": language,
                        "question": question,
                        "history": history,
                    },
                )
                self._raise_for_error(r)
                return r.json()
        except httpx.RequestError as exc:
            raise BackendClientError("offline", "Cannot reach AI guide while offline.") from exc
