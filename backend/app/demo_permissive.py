"""Mode uji eksplisit ``demo_permissive``.

Mode ini HANYA untuk membuktikan bahwa jalur eksekusi bisa membuka posisi
di akun DEMO. Ini BUKAN strategi tervalidasi: hasil riset sebelumnya
menunjukkan EV negatif, jadi jangan menyimpulkan edge dari mode ini.

Aturan:
- default OFF; perilaku produksi tidak berubah;
- hanya boleh aktif bila akun MT5 bukan akun REAL (``trade_mode != 2``);
- tidak pernah melonggarkan filter di akun real, walau env DEMO_PERMISSIVE=1;
- trade dari mode ini ditandai dan dikeluarkan dari memori pelajaran.

Modul ini sengaja murni (tanpa DB/MT5) agar bisa dites deterministik.
"""
from __future__ import annotations

MODE_NAME = "demo_permissive"
MODE_LABEL = "MODE UJI DEMO_PERMISSIVE"

# Batas bawaan mode uji. Nilai efektif tetap dibaca dari
# config/agents.yaml (pipeline.demo_permissive_*) bila tersedia.
MIN_CANDIDATE_SCORE = 45
MIN_CONFIDENCE = 0.30
MAX_OPEN_POSITIONS = 3
MAX_POSITIONS_PER_SYMBOL = 1


def requested(*, settings=None, pipeline=None) -> bool:
    """True bila mode uji diminta lewat env atau agents.yaml.

    Env ``DEMO_PERMISSIVE`` (dibaca Settings dari .env/process env)
    di-OR dengan ``pipeline.demo_permissive``: salah satu bernilai true
    sudah cukup untuk meminta mode. Guard akun tetap berlaku.
    """
    if settings is None:
        from .config import get_settings

        settings = get_settings()
    if pipeline is None:
        from .config import get_agents_config

        pipeline = get_agents_config().pipeline
    return bool(getattr(settings, "demo_permissive", False)) or bool(
        getattr(pipeline, "demo_permissive", False)
    )


def guard(
    *,
    is_requested: bool,
    trade_mode: int,
    connected: bool,
    execution_mode: str = "demo",
) -> dict:
    """Evaluasi apakah mode uji boleh aktif pada akun saat ini.

    ``trade_mode`` MT5: 0 = demo, 1 = contest, 2 = REAL.
    Akun REAL selalu ditolak, bahkan bila mode diminta secara eksplisit.
    """
    trade_mode = int(trade_mode or 0)
    base = {
        "mode": MODE_NAME,
        "requested": bool(is_requested),
        "active": False,
        "trade_mode": trade_mode,
        "account_is_demo": trade_mode != 2,
        "reason": "",
    }
    if not is_requested:
        base["reason"] = "nonaktif (default)"
        return base
    if trade_mode == 2:
        base["reason"] = (
            "DEMO_PERMISSIVE DITOLAK: akun REAL terdeteksi (trade_mode=2). "
            "Filter tidak pernah dilonggarkan di akun real."
        )
        return base
    if not connected and str(execution_mode) != "paper":
        base["reason"] = (
            "DEMO_PERMISSIVE DITOLAK: terminal MT5 tidak terhubung; "
            "status akun demo tidak bisa diverifikasi."
        )
        return base
    base["active"] = True
    base["reason"] = f"akun demo terverifikasi (trade_mode={trade_mode} != 2)"
    return base


def stage4_optional_allowed(
    *,
    score: float,
    h1_m5_aligned: bool,
    min_score: float = MIN_CANDIDATE_SCORE,
) -> bool:
    """Tahap 4 (trigger M1) boleh dilewati hanya bila skor cukup dan H1/M5 searah."""
    return bool(h1_m5_aligned) and float(score or 0) >= float(min_score)
