"""Tes panel "Kondisi masuk" (backend/app/entry_conditions.py).

Yang dikunci di sini:
- gerbang biaya panel IDENTIK dengan keputusan bot (evaluate_signal) di banyak
  kombinasi spread/ATR/mode -- panel tidak boleh menyimpang dari aturan bot;
- profil jam dihitung per jam New York (waktu server - 7 jam), membuang
  Sabtu/Minggu dan jam tanpa bar;
- pemetaan jam lokal <-> New York, rollover, strip 24 jam, jam termurah;
- semua status baris simbol, payload aman JSON, endpoint hanya GET;
- modul tidak punya jalur tulis (tanpa order, config, DB).
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app import entry_conditions as ec  # noqa: E402
from app.api import router  # noqa: E402
from app.config import RiskConfig, SymbolConfig  # noqa: E402
from app.quick_scalp import evaluate_signal, params_from_config  # noqa: E402
from app.security import LocalOnlyControlMiddleware  # noqa: E402

UTC = timezone.utc
POINT = 0.00001
NOW = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)  # Senin 12:00 UTC: London + New York buka


def _risk_cfg() -> RiskConfig:
    """Config eksplisit (bukan risk.yaml) agar angka tes tidak ikut berubah bila config diedit."""
    return RiskConfig(
        risk={
            "strategy_profile": "quick_scalp",
            "max_spread_multiplier": 1.2,
            "quick_scalp": {
                "tp_atr_mult": 0.35,
                "sl_atr_mult": 1.2,
                "min_tp_spread_multiple": 5.0,
                "off_min_tp_spread_multiple": 8.0,
                "off_max_spread_fraction": 0.6,
                "rollover_start_utc_hour": 20.75,
                "rollover_end_utc_hour": 23.25,
            },
        },
        sessions={
            "asian": {"start_utc": "00:00", "end_utc": "08:00"},
            "london": {"start_utc": "07:00", "end_utc": "16:00"},
            "newyork": {"start_utc": "12:00", "end_utc": "21:00"},
        },
    )


RULES = ec.cost_rules(_risk_cfg())


@pytest.fixture(autouse=True)
def _pin_local_offset(monkeypatch):
    """Zona waktu lokal dikunci WIB (UTC+7) agar tes sama di mesin mana pun."""
    monkeypatch.setattr(ec, "local_offset_hours", lambda now=None: 7.0)


# ---------------------------------------------------------------------------
# Aturan biaya
# ---------------------------------------------------------------------------


def test_cost_rules_follow_quick_scalp_config():
    assert RULES["tp_atr_mult"] == pytest.approx(0.35)
    assert RULES["max_ratio_in"] == pytest.approx(0.07)       # 0,35 / 5
    assert RULES["max_ratio_off"] == pytest.approx(0.04375)   # 0,35 / 8
    assert RULES["spread_limit_multiplier"] == pytest.approx(1.2)


def test_cost_gate_in_session_threshold_is_seven_percent_of_atr():
    atr = 100 * POINT  # ATR 100 poin -> target 35 poin -> spread maks 7 poin
    ok = ec.cost_gate(mode="in", spread_price=6.9 * POINT, atr_price=atr, point=POINT, max_spread_points=45, rules=RULES)
    bad = ec.cost_gate(mode="in", spread_price=7.1 * POINT, atr_price=atr, point=POINT, max_spread_points=45, rules=RULES)
    assert ok["ok"] and ok["fails"] == []
    assert ok["limit_points"] == pytest.approx(7.0)
    assert ok["margin_points"] == pytest.approx(0.1, abs=1e-6)
    assert not bad["ok"] and bad["fails"] == ["cost_fail"]
    assert bad["spread_pct_of_tp"] == pytest.approx(7.1 / 35 * 100)


def test_cost_gate_off_session_is_stricter_and_has_own_spread_cap():
    atr = 100 * POINT
    # target 35 poin / 8 = 4,375 poin; batas simbol 12 poin -> 60% = 7,2 poin
    ok = ec.cost_gate(mode="off", spread_price=4.0 * POINT, atr_price=atr, point=POINT, max_spread_points=12, rules=RULES)
    bad = ec.cost_gate(mode="off", spread_price=5.0 * POINT, atr_price=atr, point=POINT, max_spread_points=12, rules=RULES)
    assert ok["ok"] and ok["required_mult"] == 8.0
    assert bad["fails"] == ["cost_fail"]
    # batas simbol kecil (6 poin): 60% = 3,6 poin; spread 4,0 lolos target 8x tetapi kena batas luar sesi
    cap = ec.cost_gate(mode="off", spread_price=4.0 * POINT, atr_price=atr, point=POINT, max_spread_points=6, rules=RULES)
    assert cap["fails"] == ["off_spread"]
    assert cap["limit_points"] == pytest.approx(3.6)


def test_cost_gate_over_limit_uses_symbol_limit_times_multiplier():
    # Indeks: batas 8 x 1,2 = 9,6 poin, spread tipikal 110 poin
    g = ec.cost_gate(
        mode="in", spread_price=110 * 0.1, atr_price=400 * 0.1, point=0.1, max_spread_points=8, rules=RULES
    )
    assert g["fails"] == ["over_limit", "cost_fail"]   # prioritas tampil: over_limit lebih dulu
    assert g["symbol_limit_points"] == pytest.approx(9.6)
    just_in = ec.cost_gate(
        mode="in", spread_price=9.5 * 0.1, atr_price=4000 * 0.1, point=0.1, max_spread_points=8, rules=RULES
    )
    assert just_in["ok"]


def test_cost_level_edges_are_multiples_of_gate_ratio():
    gate = 0.07
    assert ec.cost_level(0.07, gate) == 1
    assert ec.cost_level(0.08, gate) == 2
    assert ec.cost_level(0.14, gate) == 2
    assert ec.cost_level(0.15, gate) == 3
    assert ec.cost_level(0.21, gate) == 3
    assert ec.cost_level(0.22, gate) == 4
    assert ec.cost_level(0.35, gate) == 4
    assert ec.cost_level(0.36, gate) == 5
    assert ec.cost_level(None, gate) is None
    assert ec.cost_level(0.1, 0) is None
    assert ec.cost_level(float("nan"), gate) is None


def _bot_feature(atr_price: float) -> dict:
    """Fitur M5/M1 yang memenuhi SEMUA syarat sinyal (tren tegas, pullback, candle konfirmasi,
    syarat 'kuat' luar sesi) sehingga satu-satunya penolak yang tersisa adalah biaya."""
    base = 1.1000
    return {
        "ok": True,
        "signal_bar_time": "2026-12-21T12:00:00+00:00",
        "signal_hour_utc": 12,
        "m5_close": base + 0.2 * atr_price,
        "m5_ema20": base,
        "m5_ema50": base - 1.0 * atr_price,
        "m5_ema20_slope3": 0.3 * atr_price,
        "m5_atr14": atr_price,
        "m5_atr_sma20": atr_price,
        "m1_open": base,
        "m1_close": base + 0.1 * atr_price,
        "m1_ema9": base + 0.05 * atr_price,
        "m1_ema20": base,
        "m1_touch_ema20_up": True,
        "m1_touch_ema20_down": False,
    }


@pytest.mark.parametrize("mode", ["in", "off"])
@pytest.mark.parametrize("max_spread_points", [12.0, 45.0])
def test_panel_gate_matches_bot_decision_for_many_spread_and_atr_values(mode, max_spread_points):
    """KUNCI: panel menyatakan 'lolos' tepat ketika evaluate_signal milik bot menerima sinyal."""
    params = params_from_config(_risk_cfg())
    checked = 0
    for atr_pts in (50.0, 100.0, 300.0, 1200.0):
        # Nilai spread tepat di kiri/kanan SETIAP batas aturan bot (turunan dari config, bukan dari panel):
        # target/5 (sesi), target/8 (luar sesi), 60% batas simbol (luar sesi), batas simbol x 1,2.
        tp_pts = params["tp_atr_mult"] * atr_pts
        edges = [
            tp_pts / params["min_tp_spread_multiple"],
            tp_pts / params["off_min_tp_spread_multiple"],
            params["off_max_spread_fraction"] * max_spread_points,
            max_spread_points * 1.2,
        ]
        spreads = sorted({round(edge * f, 6) for edge in edges for f in (0.9, 0.97, 1.03, 1.1)})
        for spread_pts in spreads:
            atr_price = atr_pts * POINT
            sig = evaluate_signal(
                _bot_feature(atr_price),
                spread_price=spread_pts * POINT,
                params=params,
                session_mode=mode,
                max_spread_price=max_spread_points * POINT,
            )
            gate = ec.cost_gate(
                mode=mode,
                spread_price=spread_pts * POINT,
                atr_price=atr_price,
                point=POINT,
                max_spread_points=max_spread_points,
                rules=RULES,
            )
            bot_rejects_on_cost = sig["direction"] is None
            blocking = {"cost_fail", "off_spread"} if mode == "off" else {"cost_fail"}
            panel_rejects_on_cost = bool(blocking & set(gate["fails"]))
            assert bot_rejects_on_cost == panel_rejects_on_cost, (mode, max_spread_points, atr_pts, spread_pts, sig, gate)
            # Batas spread simbol (risk.py: max_spread_points x 1,2) adalah gerbang terpisah.
            assert ("over_limit" in gate["fails"]) == (spread_pts > max_spread_points * RULES["spread_limit_multiplier"])
            checked += 1
    assert checked >= 50


# ---------------------------------------------------------------------------
# Profil jam
# ---------------------------------------------------------------------------


def _weekday_m5(weeks: int = 3, *, rng_by_h=None, spr_by_h=None, point: float = POINT,
                default_rng: float = 20.0, default_spr: float = 7.0) -> pd.DataFrame:
    """Riwayat M5 sintetis dalam jam dinding New York (Sen-Jum 00:00-16:55 & 18:00-23:55,
    Jumat berhenti 16:55, Minggu 18:00-23:55 dengan bar ekstrem). Close konstan sehingga
    true range = rentang bar persis. server_time = jam NY + 7 jam (konvensi broker)."""
    rng_by_h = rng_by_h or {}
    spr_by_h = spr_by_h or {}
    start = pd.Timestamp("2026-11-02")  # Senin
    assert start.dayofweek == 0
    chunks = []
    for w in range(weeks):
        for d in range(7):
            day = start + pd.Timedelta(days=7 * w + d)
            if d == 5:
                continue
            if d == 6:
                t = pd.date_range(day + pd.Timedelta(hours=18), day + pd.Timedelta(hours=23, minutes=55), freq="5min")
            elif d == 4:
                t = pd.date_range(day, day + pd.Timedelta(hours=16, minutes=55), freq="5min")
            else:
                t = pd.date_range(day, day + pd.Timedelta(hours=16, minutes=55), freq="5min").append(
                    pd.date_range(day + pd.Timedelta(hours=18), day + pd.Timedelta(hours=23, minutes=55), freq="5min")
                )
            chunks.append(pd.DataFrame({"ny": t, "dow": d}))
    ny = pd.concat(chunks, ignore_index=True)
    hr = ny["ny"].dt.hour.to_numpy()
    sunday = ny["dow"].to_numpy() == 6
    rng = np.array([rng_by_h.get(int(h), default_rng) for h in hr], dtype=float)
    spr = np.array([spr_by_h.get(int(h), default_spr) for h in hr], dtype=float)
    rng[sunday] = 5000.0
    spr[sunday] = 50.0
    n = len(ny)
    close = np.full(n, 1.1)
    half = rng * point / 2.0
    idx = (ny["ny"] + pd.Timedelta(hours=5)).dt.tz_localize("UTC")        # label UTC (musim dingin)
    df = pd.DataFrame(
        {"open": close, "high": close + half, "low": close - half, "close": close, "spread": spr, "tick_volume": 100},
        index=pd.DatetimeIndex(idx),
    )
    df["server_time"] = pd.DatetimeIndex((ny["ny"] + pd.Timedelta(hours=7)).dt.tz_localize("UTC"))
    return df


CHEAP_NY = {9: 100.0, 10: 100.0, 11: 100.0}   # ATR besar ...
CHEAP_SPR = {9: 5.0, 10: 5.0, 11: 5.0}        # ... spread kecil: rasio 0,05 <= 0,07


def test_hour_profile_groups_by_new_york_hour_and_computes_gate_share():
    df = _weekday_m5(rng_by_h=CHEAP_NY, spr_by_h=CHEAP_SPR)
    prof = ec.hour_profile(df, point=POINT, max_spread_points=12, rules=RULES)
    assert prof is not None
    h = prof["hours"]
    # jam 10 dan 11 sepenuhnya di dalam blok murah: nilai persis
    for hour in (10, 11):
        assert h[hour]["atr_pts"] == pytest.approx(100.0)
        assert h[hour]["spread_pts"] == pytest.approx(5.0)
        assert h[hour]["ratio"] == pytest.approx(0.05)
        assert h[hour]["gate_share"] == pytest.approx(1.0)   # 35 >= 5x5 dan 5 <= 14,4
    # jam sepi: target 7 poin < 5x7 -> tidak pernah lolos
    assert h[3]["atr_pts"] == pytest.approx(20.0)
    assert h[3]["ratio"] == pytest.approx(0.35)
    assert h[3]["gate_share"] == pytest.approx(0.0)
    # Minggu dibuang: jam 20 NY hanya ada Sen-Kam (Jumat tutup 17:00) = 12 hari x 12 bar.
    # Bila bar Minggu ikut terhitung, angkanya 144 + 36 = 180.
    assert h[20]["n"] == 12 * 12
    # tanpa bar pada jam jeda harian NY 17:00-18:00
    assert 17 not in h
    assert prof["weeks"] == pytest.approx(3.0, abs=0.4)


def test_hour_profile_ignores_index_labels_and_uses_server_time_minus_seven():
    base = _weekday_m5(rng_by_h=CHEAP_NY, spr_by_h=CHEAP_SPR)
    shifted = base.copy()
    shifted.index = shifted.index + pd.Timedelta(hours=1)    # label UTC musim panas: tidak boleh berpengaruh
    a = ec.hour_profile(base, point=POINT, max_spread_points=12, rules=RULES)
    b = ec.hour_profile(shifted, point=POINT, max_spread_points=12, rules=RULES)
    assert a["hours"][10] == b["hours"][10]
    # server_time bergeser 1 jam -> seluruh profil bergeser 1 jam NY
    moved = base.copy()
    moved["server_time"] = moved["server_time"] + pd.Timedelta(hours=1)
    c = ec.hour_profile(moved, point=POINT, max_spread_points=12, rules=RULES)
    assert c["hours"][11]["atr_pts"] == pytest.approx(a["hours"][10]["atr_pts"])


def test_hour_profile_treats_zero_spread_as_unknown_and_rejects_short_data():
    df = _weekday_m5()
    df["spread"] = 0
    prof = ec.hour_profile(df, point=POINT, max_spread_points=12, rules=RULES)
    assert prof is not None
    assert prof["hours"][10]["spread_pts"] is None and prof["hours"][10]["ratio"] is None
    assert prof["hours"][10]["gate_share"] is None
    assert ec.hour_profile(_weekday_m5().head(50), point=POINT, max_spread_points=12, rules=RULES) is None
    assert ec.hour_profile(None, point=POINT, max_spread_points=12, rules=RULES) is None
    assert ec.hour_profile(_weekday_m5().drop(columns=["server_time"]), point=POINT, max_spread_points=12, rules=RULES) is None


# ---------------------------------------------------------------------------
# Jam lokal <-> New York, rollover, strip, jam termurah
# ---------------------------------------------------------------------------


def test_local_to_ny_hour_for_wib_in_winter_and_summer():
    assert ec.local_to_ny_hour(21, 7.0, -5.0) == 9      # musim dingin: WIB = NY + 12
    assert ec.local_to_ny_hour(20, 7.0, -4.0) == 9      # musim panas:  WIB = NY + 11
    assert ec.local_to_ny_hour(0, 7.0, -5.0) == 12
    assert ec.local_to_ny_hour(5, 5.5, -5.0) == 18      # offset pecahan (India) tetap menghasilkan jam sah


def test_rollover_share_matches_bot_window_in_wib_and_sums_to_window_length():
    s, e = RULES["rollover_start_utc_hour"], RULES["rollover_end_utc_hour"]
    shares = {h: ec.rollover_share(h, 7.0, s, e) for h in range(24)}
    assert shares[4] == pytest.approx(1.0) and shares[5] == pytest.approx(1.0)     # 04:00-06:00 WIB
    assert shares[3] == pytest.approx(0.25) and shares[6] == pytest.approx(0.25)   # 03:45 dan 06:15 WIB
    assert shares[12] == 0.0
    for off in (-5.0, 0.0, 5.5, 7.0, 9.0, 13.0):
        total = sum(ec.rollover_share(h, off, s, e) for h in range(24))
        assert total == pytest.approx(2.5), off       # 20:45-23:15 = 2,5 jam, di zona waktu mana pun


def test_rollover_share_handles_window_that_wraps_midnight():
    assert sum(ec.rollover_share(h, 0.0, 23.5, 0.5) for h in range(24)) == pytest.approx(1.0)


def _strip_from_profile():
    # spread jam biasa 8 poin / ATR 20 poin = rasio 0,40 (5,7x batas gerbang): jauh dari tepi level
    df = _weekday_m5(rng_by_h=CHEAP_NY, spr_by_h=CHEAP_SPR, default_spr=8.0)
    prof = ec.hour_profile(df, point=POINT, max_spread_points=12, rules=RULES)
    return ec.build_strip(prof["hours"], local_offset_h=7.0, ny_offset_h=-5.0, rules=RULES)


def test_build_strip_marks_cheap_hours_rollover_and_missing_hours():
    strip = _strip_from_profile()
    assert [c["h"] for c in strip] == list(range(24))
    cheap = {c["h"]: c for c in strip}
    assert cheap[22]["state"] == "ok" and cheap[22]["level"] == 1       # NY 10: rasio 0,05
    assert cheap[23]["state"] == "ok" and cheap[23]["level"] == 1       # NY 11
    assert cheap[10]["state"] == "ok" and cheap[10]["level"] == 5       # NY 22: rasio 0,40 = 5,7x batas
    assert cheap[4]["state"] == "rollover" and cheap[5]["state"] == "rollover"
    # 03:00 WIB tidak sepenuhnya rollover (hanya 15 menit) -> tetap dihitung, dengan catatan bagian rollover
    assert cheap[3]["state"] == "ok" and cheap[3]["rollover_share"] == pytest.approx(0.25)
    # NY 17 (jeda harian) tidak punya bar: 05:00 WIB juga rollover, jadi rollover didahulukan
    assert cheap[5]["ny_h"] == 17


def test_build_strip_without_profile_is_all_nodata_or_rollover():
    strip = ec.build_strip(None, local_offset_h=7.0, ny_offset_h=-5.0, rules=RULES)
    assert {c["state"] for c in strip} == {"nodata", "rollover"}
    assert all(c["level"] is None for c in strip)


def test_format_hour_ranges():
    assert ec.format_hour_ranges([21, 22, 23]) == "21:00–00:00"
    assert ec.format_hour_ranges([22, 23, 0]) == "22:00–01:00"
    assert ec.format_hour_ranges([3, 21, 22]) == "03:00–04:00, 21:00–23:00"
    assert ec.format_hour_ranges([]) == ""
    assert ec.format_hour_ranges(list(range(24))) == "00:00–24:00"


def _cells(ratios: dict[int, float]) -> list[dict]:
    out = []
    for h in range(24):
        r = ratios.get(h)
        out.append({"h": h, "ny_h": (h + 12) % 24, "state": "ok" if r is not None else "nodata",
                    "level": ec.cost_level(r, 0.07) if r is not None else None, "ratio": r,
                    "gate_share": 0.9 if (r is not None and r <= 0.07) else 0.1, "n": 500,
                    "spread_pts": 7.0, "atr_pts": 100.0, "rollover_share": 0.0})
    return out


def test_best_window_picks_lowest_ratio_hours_and_counts_minutes_to_next():
    strip = _cells({21: 0.05, 22: 0.04, 23: 0.06, 10: 0.20, 15: 0.30})
    best = ec.best_window(strip, now_local_minutes=20 * 60 + 30)
    assert best["hours"] == [21, 22, 23] and best["text"] == "21:00–00:00"
    assert best["next_in_minutes"] == 30 and best["active_now"] is False
    assert best["best_ratio"] == pytest.approx(0.04) and best["best_level"] == 1
    assert best["gate_share_avg"] == pytest.approx(0.9)
    inside = ec.best_window(strip, now_local_minutes=21 * 60 + 15)
    assert inside["next_in_minutes"] == 0 and inside["active_now"] is True
    wrap = ec.best_window(strip, now_local_minutes=10)       # 00:10 -> 21:00 masih 20 j 50 m lagi
    assert wrap["next_in_minutes"] == 21 * 60 - 10
    assert ec.best_window(_cells({}), now_local_minutes=0) is None


def test_best_window_skips_rollover_and_nodata_hours():
    strip = _cells({21: 0.05, 22: 0.04, 23: 0.06, 5: 0.01})
    strip[5]["state"] = "rollover"
    assert 5 not in ec.best_window(strip, now_local_minutes=0)["hours"]


# ---------------------------------------------------------------------------
# Layanan: status per simbol
# ---------------------------------------------------------------------------


def _const_frame(n: int, minutes: int, range_pts: float, point: float, *, end: datetime = NOW) -> pd.DataFrame:
    """Bar dengan rentang tetap (ATR14 = range_pts) dan close konstan."""
    idx = pd.date_range(end=end - pd.Timedelta(minutes=20), periods=n, freq=f"{minutes}min", tz="UTC")
    close = np.full(n, 100.0)
    half = range_pts * point / 2.0
    df = pd.DataFrame(
        {"open": close, "high": close + half, "low": close - half, "close": close, "spread": 7, "tick_volume": 10},
        index=idx,
    )
    df["server_time"] = df.index + pd.Timedelta(hours=2)
    return df


class FakeClient:
    """Hanya metode BACA. Tidak ada order_send/close_position: bila kode memanggilnya, tes gagal."""

    def __init__(self) -> None:
        self.specs: dict[str, SimpleNamespace] = {}
        self.ticks: dict[str, tuple[float, float]] = {}
        self.open: dict[str, bool] = {}
        self.small: dict[str, tuple[pd.DataFrame, pd.DataFrame]] = {}
        self.big: dict[str, pd.DataFrame] = {}
        self.broken: set[str] = set()
        self.missing: set[str] = set()
        self.calls: list[str] = []

    def add(self, symbol, *, point, bid, ask, atr_pts, is_open=True, m5_bars=300):
        self.specs[symbol] = SimpleNamespace(point=point, digits=5, spread=int(round((ask - bid) / point)))
        self.ticks[symbol] = (bid, ask)
        self.open[symbol] = is_open
        self.small[symbol] = (
            _const_frame(120, 1, atr_pts * 0.4, point),
            _const_frame(m5_bars, 5, atr_pts, point),
        )

    def resolve_symbol(self, symbol):
        self.calls.append("resolve_symbol")
        return None if symbol in self.missing else symbol

    def symbol_spec(self, symbol):
        if symbol in self.broken:
            raise RuntimeError("MT5 putus")
        return self.specs.get(symbol)

    def tick(self, symbol):
        bid, ask = self.ticks[symbol]
        return {"bid": bid, "ask": ask}

    def market_open(self, symbol):
        return self.open.get(symbol, True)

    def server_offset_seconds(self):
        return 7200

    def rates(self, symbol, timeframe, count=300, start_pos=0):
        if count >= 5000:
            return self.big[symbol]
        m1, m5 = self.small[symbol]
        return m1 if timeframe.upper() == "M1" else m5


class FakeMarket:
    def __init__(self, client: FakeClient) -> None:
        self.client = client

    def rates(self, symbol, timeframe, count=260, ttl=20):
        return self.client.rates(symbol, timeframe, count)


def _orch(client: FakeClient, symbols: dict[str, SymbolConfig]) -> SimpleNamespace:
    return SimpleNamespace(
        client=client,
        market=FakeMarket(client),
        symbols_cfg=SimpleNamespace(symbols=symbols),
        risk_cfg=_risk_cfg(),
        last_pipeline={"XAUUSD": "quick scalp (sesi buka: london): M5 tidak sedang trend jelas"},
    )


def _world() -> tuple[FakeClient, SimpleNamespace]:
    c = FakeClient()
    # XAUUSD: ATR 300 poin, spread 17 poin -> target 105 poin, batas gerbang 21 poin -> LOLOS
    c.add("XAUUSD", point=0.01, bid=2000.00, ask=2000.17, atr_pts=300)
    # EURUSD: ATR 20 poin, spread 7 poin -> batas gerbang 1,4 poin -> spread terlalu lebar
    c.add("EURUSD", point=POINT, bid=1.10000, ask=1.10007, atr_pts=20)
    # US500: spread 110 poin > batas 8 x 1,2 = 9,6 poin
    c.add("US500", point=0.1, bid=5000.0, ask=5011.0, atr_pts=400)
    # USDJPY: pasar tutup
    c.add("USDJPY", point=0.001, bid=150.000, ask=150.007, atr_pts=40, is_open=False)
    # GBPUSD: bar M5 terlalu sedikit untuk ATR
    c.add("GBPUSD", point=POINT, bid=1.30000, ask=1.30008, atr_pts=30, m5_bars=30)
    c.missing.add("NOPE")
    symbols = {
        "XAUUSD": SymbolConfig(max_spread_points=45, sessions=["london", "newyork"], cluster="GOLD"),
        "EURUSD": SymbolConfig(max_spread_points=12, sessions=["london", "newyork"]),
        "US500": SymbolConfig(max_spread_points=8, sessions=["london", "newyork"], cluster="INDEX"),
        "USDJPY": SymbolConfig(max_spread_points=12, sessions=["london", "newyork", "asian"]),
        "GBPUSD": SymbolConfig(max_spread_points=15, sessions=["london", "newyork"]),
        "NOPE": SymbolConfig(max_spread_points=20),
        "OFF": SymbolConfig(max_spread_points=20, enabled=False),
    }
    return c, _orch(c, symbols)


def _service(orch, *, now=NOW) -> ec.EntryConditionsService:
    return ec.EntryConditionsService(orch, now_fn=lambda: now, autostart_profile=False, pause_seconds=0)


def _rows(snap) -> dict[str, dict]:
    return {r["symbol"]: r for r in snap["symbols"]}


def test_snapshot_status_for_every_branch_in_session():
    _, orch = _world()
    snap = _service(orch).snapshot()
    rows = _rows(snap)
    assert set(rows) == {"XAUUSD", "EURUSD", "US500", "USDJPY", "GBPUSD", "NOPE"}   # simbol nonaktif tidak ditampilkan

    x = rows["XAUUSD"]
    assert x["status"] == "ok" and x["mode"] == "in" and x["market_open"] is True
    assert x["spread_points"] == pytest.approx(17.0, abs=0.01) and x["atr_points"] == pytest.approx(300.0, abs=0.1)
    assert x["ratio"] == pytest.approx(17 / 300, abs=1e-3) and x["level"] == 1
    assert x["limit_points"] == pytest.approx(21.0, abs=0.01) and x["margin_points"] == pytest.approx(4.0, abs=0.01)
    assert x["required_mult"] == 5.0 and x["fails"] == []
    assert x["bot_note"].startswith("quick scalp (sesi buka: london)")
    assert "Spread 17.0" in x["reason"] and "21.0" in x["reason"]

    e = rows["EURUSD"]
    assert e["status"] == "cost_fail" and e["fails"] == ["cost_fail"]
    assert e["limit_points"] == pytest.approx(1.4, abs=0.01)
    assert "1.4 poin" in e["reason"] and ">= 5x" in e["reason"]

    u = rows["US500"]
    assert u["status"] == "over_limit" and u["fails"] == ["over_limit", "cost_fail"]
    assert u["symbol_limit_points"] == pytest.approx(9.6, abs=0.01)
    assert "9.6" in u["reason"]

    assert rows["USDJPY"]["status"] == "closed" and rows["USDJPY"]["market_open"] is False
    assert rows["GBPUSD"]["status"] == "no_data"
    assert rows["NOPE"]["status"] == "no_symbol"

    s = snap["summary"]
    assert s["pass_now"] == 1 and s["total"] == 6
    assert s["counts"]["cost_fail"] == 1 and s["counts"]["over_limit"] == 1 and s["counts"]["closed"] == 1
    assert s["tradable"] == 3   # XAUUSD, EURUSD, US500 (pasar buka)
    assert snap["local_tz"] == "WIB" and snap["now_local"] == "19:00"      # 12:00 UTC = 19:00 WIB
    assert snap["server_offset_hours"] == 2.0 and snap["ny_utc_offset_hours"] == -5.0
    assert snap["rollover_active"] is False and snap["rollover_local"] == "03:45-06:15 WIB"


def test_snapshot_rollover_hours_block_every_open_market():
    _, orch = _world()
    now = datetime(2026, 12, 21, 21, 30, tzinfo=UTC)   # 04:30 WIB
    snap = _service(orch, now=now).snapshot()
    rows = _rows(snap)
    assert snap["rollover_active"] is True
    assert rows["XAUUSD"]["status"] == "rollover" and rows["EURUSD"]["status"] == "rollover"
    assert rows["USDJPY"]["status"] == "closed"           # pasar tutup lebih dulu daripada rollover
    assert "Jam rollover broker" in rows["XAUUSD"]["reason"]
    assert snap["summary"]["pass_now"] == 0


def test_snapshot_off_session_uses_stricter_multiple():
    _, orch = _world()
    now = datetime(2026, 12, 21, 3, 0, tzinfo=UTC)     # 10:00 WIB: London/NY belum buka
    rows = _rows(_service(orch, now=now).snapshot())
    x = rows["XAUUSD"]
    assert x["mode"] == "off" and x["required_mult"] == 8.0
    assert x["status"] == "cost_fail"                  # 105 poin / 8 = 13,1 poin < spread 17
    assert x["limit_points"] == pytest.approx(105 / 8, abs=0.01)


def test_snapshot_survives_client_errors_and_is_cached_and_json_safe():
    c, orch = _world()
    c.broken.add("EURUSD")
    svc = _service(orch)
    snap = svc.snapshot()
    eur = _rows(snap)["EURUSD"]
    assert eur["status"] == "no_data" and "Gagal membaca data" in eur["reason"]
    assert _rows(snap)["XAUUSD"]["status"] == "ok"        # satu simbol rusak tidak menjatuhkan yang lain
    assert svc.snapshot() is snap                         # cache beberapa detik dibagi antar klien
    json.dumps(snap, allow_nan=False)                      # tidak ada NaN/inf


def test_snapshot_never_calls_any_write_method():
    c, orch = _world()

    class Strict(FakeClient):
        def __getattr__(self, name):                       # metode di luar daftar baca => gagal keras
            raise AssertionError(f"panel memanggil metode tak terduga: {name}")

    strict = Strict()
    strict.__dict__.update(c.__dict__)
    orch2 = _orch(strict, orch.symbols_cfg.symbols)
    _service(orch2).snapshot()


# ---------------------------------------------------------------------------
# Layanan: profil jam di snapshot
# ---------------------------------------------------------------------------


def test_snapshot_with_profile_adds_strip_best_hours_and_typical_values():
    c, orch = _world()
    c.big["XAUUSD"] = _weekday_m5(point=0.01, rng_by_h={9: 600.0, 10: 600.0, 11: 600.0},
                                  spr_by_h={9: 17.0, 10: 17.0, 11: 17.0}, default_rng=250.0, default_spr=30.0)
    c.big["US500"] = _weekday_m5(point=0.1, default_rng=400.0, default_spr=110.0)
    svc = _service(orch)
    snap0 = svc.snapshot()
    assert snap0["profile"]["state"] == "idle" and _rows(snap0)["XAUUSD"]["strip"] is None   # belum dihitung

    svc.compute_profile()
    svc._snap = None                                       # lewati cache beberapa detik
    snap = svc.snapshot()
    assert snap["profile"]["state"] == "ready" and snap["profile"]["weeks"] == pytest.approx(3.0, abs=0.4)

    x = _rows(snap)["XAUUSD"]
    assert len(x["strip"]) == 24
    assert x["best"]["hours"] == [21, 22, 23] and x["best"]["text"] == "21:00–00:00"   # NY 09-11 = 21-23 WIB
    assert x["best"]["best_level"] == 1                    # 17/600 = 0,028 <= 0,07
    # Senin 12:00 UTC = 19:00 WIB = NY 07: jam tipikal 250 poin, spread 30
    assert x["typical"]["ratio"] == pytest.approx(30 / 250, abs=1e-3)
    assert x["typical"]["vs_typical"] == pytest.approx((17 / 300) / (30 / 250), abs=0.01)
    # 19:00 WIB -> jam termurah mulai 21:00 WIB: 2 jam lagi
    assert x["best"]["next_in_minutes"] == 120 and x["best"]["active_now"] is False

    u = _rows(snap)["US500"]
    assert "limit_never_met" in u["flags"]                 # spread tipikal 110 poin selalu > batas 9,6 poin
    assert u["lowest_typical_spread_points"] == pytest.approx(110.0)
    assert "limit_never_met" not in x["flags"]


def test_profile_error_is_reported_without_breaking_the_panel():
    c, orch = _world()
    svc = _service(orch)
    svc.compute_profile()                                  # c.big kosong -> KeyError per simbol -> profil kosong
    snap = svc.snapshot()
    assert snap["profile"]["state"] == "error" and snap["profile"]["error"]
    assert _rows(snap)["XAUUSD"]["status"] == "ok"         # angka langsung tetap tampil


# ---------------------------------------------------------------------------
# Endpoint dan jaminan baca-saja
# ---------------------------------------------------------------------------


def _app_with_service() -> tuple[FastAPI, ec.EntryConditionsService]:
    _, orch = _world()
    app = FastAPI()
    app.add_middleware(LocalOnlyControlMiddleware)
    app.include_router(router)
    app.state.orchestrator = orch
    svc = _service(orch)
    app.state.entry_conditions = svc
    return app, svc


def test_endpoint_is_readable_from_lan_and_rejects_writes():
    app, _ = _app_with_service()
    lan = TestClient(app, client=("192.168.1.20", 5555))
    r = lan.get("/api/entry-conditions")
    assert r.status_code == 200
    body = r.json()
    assert body["summary"]["pass_now"] == 1 and len(body["symbols"]) == 6
    assert body["rules"]["max_ratio_in"] == pytest.approx(0.07)
    for method in ("post", "put", "patch", "delete"):
        assert getattr(lan, method)("/api/entry-conditions").status_code in (403, 405), method
    local = TestClient(app, client=("127.0.0.1", 5555))
    assert local.post("/api/entry-conditions").status_code == 405     # tidak ada rute tulis, juga dari lokal


def test_endpoint_reports_503_when_orchestrator_missing():
    app = FastAPI()
    app.include_router(router)
    assert TestClient(app).get("/api/entry-conditions").status_code == 503


def test_route_registered_as_get_only():
    methods = {m for r in router.routes if getattr(r, "path", "") == "/api/entry-conditions" for m in r.methods}
    assert methods == {"GET"}


def test_module_source_has_no_write_paths():
    """Jaminan baca-saja: tidak ada token order/penutupan/penulisan config/DB di modul."""
    src = (ROOT / "backend" / "app" / "entry_conditions.py").read_text(encoding="utf-8")
    code = re.sub(r'""".*?"""', "", src, flags=re.S)           # abaikan docstring
    code = re.sub(r"#.*", "", code)                             # abaikan komentar
    forbidden = [
        r"order_send", r"close_position", r"close_all", r"closeall", r"execution", r"ExecutionEngine",
        r"save_risk_config", r"save_agents_config", r"save_symbols_config", r"write_text", r"\bopen\(",
        r"session_scope", r"add_event", r"\.pause\(", r"\.resume\(", r"reset_daily", r"telegram",
        r"\.post\(", r"\.put\(", r"requests\.", r"httpx", r"subprocess", r"os\.system",
    ]
    hits = [p for p in forbidden if re.search(p, code)]
    assert hits == [], hits
