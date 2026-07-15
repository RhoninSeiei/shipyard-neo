from __future__ import annotations

import httpx
import pytest

import app.adapters.ship as ship_module
from app.adapters.ship import ShipAdapter


class _RecordingClient:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    async def request(self, method: str, url: str, **kwargs) -> httpx.Response:
        self.calls.append({"method": method, "url": url, **kwargs})
        return httpx.Response(
            200,
            json={"ok": True},
            request=httpx.Request(method, url),
        )

    async def get(self, url: str, **kwargs) -> httpx.Response:
        return await self.request("GET", url, **kwargs)


class _RecordingContextClient(_RecordingClient):
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False


@pytest.mark.asyncio
async def test_shared_client_sends_session_header(monkeypatch):
    client = _RecordingClient()
    monkeypatch.setattr(ship_module, "_get_shared_client", lambda: client)
    adapter = ShipAdapter("http://ship:8123", session_id="sess-shared")

    await adapter._request("GET", "/health")

    assert client.calls[0]["headers"] == {"X-SESSION-ID": "sess-shared"}


@pytest.mark.asyncio
async def test_temporary_client_sends_session_header(monkeypatch):
    client = _RecordingContextClient()
    monkeypatch.setattr(ship_module, "_get_shared_client", lambda: None)
    monkeypatch.setattr(ship_module.httpx, "AsyncClient", lambda **_kwargs: client)
    adapter = ShipAdapter("http://ship:8123", session_id="sess-temporary")

    await adapter._request("GET", "/health")

    assert client.calls[0]["headers"] == {"X-SESSION-ID": "sess-temporary"}


@pytest.mark.asyncio
async def test_shared_health_request_sends_session_header(monkeypatch):
    client = _RecordingClient()
    monkeypatch.setattr(ship_module, "_get_shared_client", lambda: client)
    adapter = ShipAdapter("http://ship:8123", session_id="sess-health-shared")

    assert await adapter.health() is True

    assert client.calls[0]["headers"] == {"X-SESSION-ID": "sess-health-shared"}


@pytest.mark.asyncio
async def test_temporary_health_request_sends_session_header(monkeypatch):
    client = _RecordingContextClient()
    monkeypatch.setattr(ship_module, "_get_shared_client", lambda: None)
    monkeypatch.setattr(ship_module.httpx, "AsyncClient", lambda **_kwargs: client)
    adapter = ShipAdapter("http://ship:8123", session_id="sess-health-temporary")

    assert await adapter.health() is True

    assert client.calls[0]["headers"] == {"X-SESSION-ID": "sess-health-temporary"}
