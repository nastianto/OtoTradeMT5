"""Aturan keamanan HTTP: kontrol hanya dari loopback, baca tetap dari LAN."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.api import router  # noqa: E402
from app.net import detect_lan_ip, private_origin_regex  # noqa: E402
from app.security import LocalOnlyControlMiddleware, is_loopback_host  # noqa: E402


class FakeOrchestrator:
    def __init__(self) -> None:
        self.paused = True
        self.pause_calls: list[str] = []
        self.reload_calls = 0

    def pause(self, reason: str) -> None:
        self.pause_calls.append(reason)
        self.paused = True

    def resume(self) -> None:
        self.paused = False

    def reload_config(self) -> None:
        self.reload_calls += 1

    def status(self) -> dict:
        return {"paused": self.paused, "mode": "paper"}


def make_app() -> FastAPI:
    app = FastAPI()
    app.add_middleware(LocalOnlyControlMiddleware)
    app.include_router(router)
    app.state.orchestrator = FakeOrchestrator()
    return app


def client_from(host: str) -> TestClient:
    return TestClient(make_app(), client=(host, 5555))


# ------------------------------------------------------------------ unit: host
def test_loopback_hosts_are_accepted() -> None:
    for host in ("127.0.0.1", "127.0.0.2", "::1", "::ffff:127.0.0.1"):
        assert is_loopback_host(host), host


def test_non_loopback_and_unknown_hosts_are_rejected() -> None:
    for host in ("10.191.250.16", "192.168.1.20", "172.16.5.4", "8.8.8.8", "testclient", "", None):
        assert not is_loopback_host(host), host


# ------------------------------------------------- unit: origin CORS privat
def test_private_origin_regex_matches_private_networks_on_app_port() -> None:
    pattern = private_origin_regex(8010)
    import re

    for origin in (
        "http://10.191.250.16:8010",
        "http://192.168.0.25:8010",
        "http://172.16.4.9:8010",
        "https://172.31.255.1:8010",
    ):
        assert re.match(pattern, origin), origin
    for origin in (
        "http://8.8.8.8:8010",
        "http://10.191.250.16:9999",
        "http://10.191.250.16",
        "http://evil.example:8010",
    ):
        assert not re.match(pattern, origin), origin


def test_detect_lan_ip_returns_ipv4() -> None:
    import ipaddress

    ip = ipaddress.ip_address(detect_lan_ip())
    assert ip.version == 4


# ------------------------------------------------------- middleware + router
def test_control_endpoint_rejected_from_lan_client() -> None:
    app = make_app()
    fake = app.state.orchestrator
    client = TestClient(app, client=("10.191.250.16", 5555))

    response = client.post("/api/control/pause")

    assert response.status_code == 403
    assert "mesin lokal" in response.json()["detail"]
    assert fake.pause_calls == []  # tidak ada efek samping


def test_control_endpoint_accepted_from_loopback() -> None:
    app = make_app()
    fake = app.state.orchestrator
    client = TestClient(app, client=("127.0.0.1", 5555))

    response = client.post("/api/control/pause")

    assert response.status_code == 200
    assert response.json() == {"ok": True, "action": "pause", "paused": True}
    assert fake.pause_calls == ["dashboard"]


def test_config_write_endpoints_rejected_from_lan_client() -> None:
    client = client_from("192.168.1.50")
    for path in ("/api/config/agents", "/api/config/risk", "/api/config/reload"):
        response = client.post(path, json={})
        assert response.status_code == 403, path


def test_config_reload_accepted_from_loopback() -> None:
    app = make_app()
    fake = app.state.orchestrator
    client = TestClient(app, client=("127.0.0.1", 5555))

    response = client.post("/api/config/reload")

    assert response.status_code == 200
    assert fake.reload_calls == 1


def test_read_endpoint_still_allowed_from_lan_client() -> None:
    client = client_from("10.191.250.16")

    response = client.get("/api/status")

    assert response.status_code == 200
    assert response.json() == {"paused": True, "mode": "paper"}


def test_unknown_control_path_from_lan_is_403_not_404() -> None:
    # Middleware berjalan sebelum routing: path /api apa pun yang mengubah
    # state ditolak lebih dulu untuk klien non-loopback.
    client = client_from("10.191.250.16")
    assert client.post("/api/control/tidak-ada").status_code == 403
