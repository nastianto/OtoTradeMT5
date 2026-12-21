from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from logging.handlers import RotatingFileHandler

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from .api import router
from .config import DATA_DIR, FRONTEND_DIST, get_settings
from .net import detect_lan_ip, private_origin_regex
from .orchestrator import Orchestrator
from .security import LocalOnlyControlMiddleware

settings = get_settings()


def _configure_logging() -> None:
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    root = logging.getLogger()
    if root.handlers:
        root.setLevel(level)
        return
    root.setLevel(level)
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(name)s | %(message)s")
    console = logging.StreamHandler()
    console.setFormatter(fmt)
    root.addHandler(console)
    log_file = DATA_DIR / "logs" / "ototrade.log"
    handler = RotatingFileHandler(log_file, maxBytes=5_000_000, backupCount=5, encoding="utf-8")
    handler.setFormatter(fmt)
    root.addHandler(handler)
    for noisy in ("httpx", "httpcore", "matplotlib", "urllib3"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    # apscheduler: hanya error nyata; warning "job skipped: max instances" benign
    # (scan kadang lebih lama dari interval, cycle berikutnya tetap jalan).
    logging.getLogger("apscheduler").setLevel(logging.ERROR)


_configure_logging()
log = logging.getLogger("ototrade.main")

orchestrator = Orchestrator()


def _startup_banner() -> None:
    """Banner peringatan akun setiap start (server, trade_mode, ALLOW_LIVE)."""
    try:
        acct = orchestrator.client.account_snapshot().model_dump()
    except Exception:  # noqa: BLE001
        acct = {}
    trade_mode = acct.get("trade_mode")
    guard = (
        "AKTIF"
        if (trade_mode == 2 and not settings.allow_live and settings.execution_mode != "paper")
        else ("tidak berlaku (paper: simulasi lokal tanpa order_send)" if settings.execution_mode == "paper" else "tidak aktif")
    )
    try:
        from .scalping import detect_account_kind

        _kind = detect_account_kind(acct.get("currency"))
    except Exception:  # noqa: BLE001
        _kind = "unknown"
    lines = [
        "!" * 64,
        "PERINGATAN KEAMANAN AKUN - OtoTrade MT5",
        f"  Server akun     : {acct.get('server') or 'tidak diketahui'} (login {acct.get('login') or '-'})",
        f"  trade_mode      : {trade_mode}  ({ {0: 'DEMO', 1: 'CONTEST', 2: 'REAL'}.get(trade_mode, 'tidak diketahui') }; 2 = akun REAL MT5)",
        f"  Mata uang akun  : {acct.get('currency') or '-'} (jenis: {_kind}; cent dideteksi dari currency, bukan nama server)",
        f"  EXECUTION_MODE  : {settings.execution_mode} | ALLOW_LIVE={settings.allow_live} | AUTO_EXECUTE={settings.auto_execute}",
        f"  START_PAUSED    : {settings.start_paused} | paused={getattr(orchestrator, 'paused', '?')}",
        f"  Guard akun real : {guard}",
        "!" * 64,
    ]
    for line in lines:
        log.warning(line)
        print(line, flush=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("Starting OtoTrade MT5 (mode=%s)", settings.execution_mode)
    if settings.keep_awake:
        from . import keepawake

        keepawake.enable()
    try:
        orchestrator.init()
        _startup_banner()
        orchestrator.start()
    except Exception:  # noqa: BLE001
        log.exception("Startup orchestrator gagal; API tetap berjalan")
    try:
        yield
    finally:
        log.info("Shutting down OtoTrade MT5")
        if settings.keep_awake:
            from . import keepawake

            keepawake.disable()
        try:
            orchestrator.shutdown()
        except Exception:  # noqa: BLE001
            log.exception("Shutdown gagal")


app = FastAPI(
    title="OtoTrade MT5",
    description="Multi-agent forex trading desk: research -> portfolio manager -> executor.",
    version="0.1.0",
    lifespan=lifespan,
)

app.state.orchestrator = orchestrator

# Kontrol (POST/PUT/PATCH/DELETE /api) hanya dari loopback. Ditambahkan lebih
# dulu daripada CORS agar CORS tetap membungkus respons 403 (header CORS ada).
app.add_middleware(LocalOnlyControlMiddleware)

_LAN_IP = detect_lan_ip()
_CORS_ORIGINS = list(
    dict.fromkeys(
        [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:8010",
            "http://127.0.0.1:8010",
            f"http://{_LAN_IP}:{settings.port}",  # dashboard dari perangkat lain di LAN
            "null",  # halaman dibuka via file:// (virtual-office.html langsung)
        ]
    )
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_CORS_ORIGINS,
    # Rentang privat RFC1918 (10.x, 172.16-31.x, 192.168.x) pada port aplikasi.
    allow_origin_regex=private_origin_regex(settings.port),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.get("/api/ping")
def ping() -> dict:
    return {"ok": True, "service": "OtoTrade MT5"}


@app.get("/health")
def health() -> dict:
    return {
        "ok": True,
        "service": "OtoTrade MT5",
        "mode": settings.execution_mode,
        "connected": bool(orchestrator.client.terminal_info().get("connected")),
        "trade_allowed": bool(orchestrator.client.terminal_info().get("trade_allowed")),
    }


if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")
else:

    @app.get("/", response_class=HTMLResponse)
    def index() -> str:
        return (
            "<html><head><title>OtoTrade MT5</title></head>"
            "<body style='font-family:sans-serif;background:#0b1220;color:#e2e8f0;padding:40px'>"
            "<h1>OtoTrade MT5</h1>"
            "<p>Backend berjalan. Frontend belum dibangun.</p>"
            "<p>Jalankan <code>cd frontend; npm install; npm run build</code>, "
            "atau akses dev server Vite di <code>http://localhost:5173</code>.</p>"
            "<p>API docs: <a style='color:#38bdf8' href='/docs'>/docs</a> | "
            "<a style='color:#38bdf8' href='/api/status'>/api/status</a></p>"
            "</body></html>"
        )


def run() -> None:
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=False,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    run()
