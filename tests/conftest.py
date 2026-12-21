"""Fixture bersama untuk tes yang bergantung pada jam RiskEngine.

``RiskEngine.evaluate`` membaca jam nyata lewat dua binding ``utcnow``:
``app.risk.utcnow`` (``now`` untuk cek weekend/cutoff Jumat/cooldown) dan
``app.utils.utcnow`` (dipakai cabang quick scalp untuk menilai sesi pasar
simbol lewat ``session_focus``). Tanpa penguncian, tes yang mengharapkan
``approved=True`` gagal saat dijalankan di sesi Asia / Jumat malam UTC
walau ``market_ctx`` mengirim ``session_ok``/``session``.

Fixture ini mengunci keduanya ke Kamis 2026-12-17 12:00 UTC (sesi
London+New York tumpang tindih, bukan rollover, bukan cutoff Jumat)
agar hasil tes sama kapan pun pytest dijalankan. Produksi tidak diubah:
monkeypatch hanya hidup selama tes yang memintanya.
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

PINNED_RISK_NOW = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def pinned_risk_clock(monkeypatch):
    """Kunci jam RiskEngine ke Kamis 12:00 UTC (sesi London/New York)."""
    from app import risk, utils

    monkeypatch.setattr(utils, "utcnow", lambda: PINNED_RISK_NOW)
    monkeypatch.setattr(risk, "utcnow", lambda: PINNED_RISK_NOW)
    return PINNED_RISK_NOW
