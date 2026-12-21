"""Aturan keamanan HTTP: endpoint yang mengubah state hanya dari loopback.

Saat backend di-bind ke ``0.0.0.0`` (mode LAN), siapa pun di jaringan yang sama
bisa memanggil API. Endpoint GET (status, posisi, berita, ...) memang boleh
dibaca dari LAN, tetapi POST/PUT/PATCH/DELETE di bawah ``/api`` dapat
mengubah state trading/risiko sehingga harus ditolak untuk klien non-loopback.

Aturan ini selalu aktif -- tidak bergantung pada env var atau alamat bind --
dan gagal-tertutup (fail closed): host yang tidak bisa diparse dianggap bukan
loopback. Header proxy seperti ``X-Forwarded-For`` sengaja TIDAK dipercaya.
"""

from __future__ import annotations

import ipaddress
from typing import Any, Awaitable, Callable

from starlette.responses import JSONResponse

MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
PROTECTED_PREFIX = "/api/"
FORBIDDEN_DETAIL = (
    "Endpoint kontrol hanya bisa dipanggil dari mesin lokal (loopback). "
    "Akses dari perangkat lain di LAN bersifat baca-saja; buka dashboard di "
    "http://127.0.0.1 untuk pause/resume/kill atau mengubah config."
)


def is_loopback_host(host: str | None) -> bool:
    """True hanya untuk alamat loopback IPv4/IPv6 (termasuk IPv4-mapped)."""
    if not host:
        return False
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return False
    if addr.is_loopback:
        return True
    # ::ffff:127.0.0.1 -> IPv6Address.is_loopback() False, tapi IPv4-nya loopback.
    mapped = getattr(addr, "ipv4_mapped", None)
    return bool(mapped is not None and mapped.is_loopback)


class LocalOnlyControlMiddleware:
    """Tolak (403) request state-changing ke /api dari klien non-loopback."""

    def __init__(self, app: Callable[..., Awaitable[Any]]) -> None:
        self.app = app

    async def __call__(self, scope: dict, receive: Callable, send: Callable) -> None:
        if (
            scope.get("type") == "http"
            and scope.get("method") in MUTATING_METHODS
            and str(scope.get("path", "")).startswith(PROTECTED_PREFIX)
        ):
            client = scope.get("client")
            host = client[0] if client else None
            if not is_loopback_host(host):
                response = JSONResponse(status_code=403, content={"detail": FORBIDDEN_DETAIL})
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
