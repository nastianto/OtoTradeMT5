"""Tes untuk scripts/repair_r_multiple.py: perbaikan skala risk_amount / r_multiple pada data lama.

Semua tes memakai database SQLite sementara dengan skema asli (app.db); database produksi tidak disentuh.
"""
from __future__ import annotations

import importlib.util
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.db import Base, Trade, TradeMemory  # noqa: E402

_spec = importlib.util.spec_from_file_location("repair_r_multiple", ROOT / "scripts" / "repair_r_multiple.py")
rep = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rep)

T0 = datetime(2026, 12, 16, 10, 0, 0)


def _trade(i: int, *, symbol="XAUUSD", side="BUY", volume=0.01, entry=3000.0, exit_=3002.0, sl=2995.0,
           profit=None, risk=5.0, r=None, strategy="quick_scalp", plan_sl="same"):
    """Satu trade tertutup. XAUUSD: 0,01 lot = 1 oz => 1 $ per 1 poin harga (nilai per satuan = 100 per lot)."""
    sign = 1 if side == "BUY" else -1
    if profit is None:
        profit = round((exit_ - entry) * sign * volume * 100, 2)
    return Trade(
        ticket=1000 + i, symbol=symbol, side=side, volume=volume, remaining_volume=0.0, entry_price=entry,
        exit_price=exit_, sl=sl, tp=0.0, profit=profit, risk_amount=risk,
        r_multiple=round(profit / risk, 2) if r is None and risk else (r or 0.0),
        close_reason="tp", status="closed", mode="demo", strategy_mode=strategy,
        plan={"stop_loss": sl if plan_sl == "same" else plan_sl},
        opened_at=T0 + timedelta(minutes=i), closed_at=T0 + timedelta(minutes=i, seconds=30),
    )


def _db(tmp_path: Path, trades, memory=()):
    path = tmp_path / "ototrade.db"
    engine = create_engine(f"sqlite:///{path.as_posix()}")
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as s:  # objek tetap terbaca (id, r_multiple) setelah commit
        s.add_all(list(trades))
        s.add_all(list(memory))
        s.commit()
    engine.dispose()
    return path


def _reference_trades():
    """Tiga trade XAUUSD sehat: dari sini nilai per satuan harga (100 per lot) diturunkan."""
    return [
        _trade(1, entry=3000.0, exit_=3002.0, sl=2995.0, risk=5.0),
        _trade(2, entry=3010.0, exit_=3013.0, sl=3005.0, risk=5.0),
        _trade(3, side="SELL", entry=3020.0, exit_=3018.0, sl=3025.0, risk=5.0),
    ]


def _plan(path: Path):
    con = sqlite3.connect(str(path))
    try:
        trades, memory = rep.load(con)
        return rep.plan_changes(trades, memory), trades, memory
    finally:
        con.close()


def test_implied_value_per_unit_from_realised_pnl(tmp_path):
    path = _db(tmp_path, _reference_trades())
    plan, _, _ = _plan(path)
    assert plan["value_per_unit"]["XAUUSD"] == pytest.approx(100.0)


def test_tenfold_risk_is_detected_and_r_rescaled(tmp_path):
    bad = _trade(4, entry=3030.0, exit_=3032.0, sl=3025.0, risk=50.0)  # risiko benar = 5,0; tersimpan 50,0
    assert bad.r_multiple == pytest.approx(0.04)  # R 10x terlalu kecil (seharusnya +0,40)
    path = _db(tmp_path, _reference_trades() + [bad])
    plan, _, _ = _plan(path)
    changes = {c["id"]: c for c in plan["trade_changes"]}
    assert len(changes) == 1
    c = next(iter(changes.values()))
    assert c["reason"] == "risk_amount salah skala"
    assert c["new_risk"] == pytest.approx(5.0)
    assert c["new_r"] == pytest.approx(0.40)


def test_small_mismatch_is_left_alone(tmp_path):
    # risk tersimpan 1,6x risiko berbasis SL (mis. pembulatan lot minimum): bukan salah skala
    ok = _trade(4, entry=3030.0, exit_=3032.0, sl=3025.0, risk=8.0)
    path = _db(tmp_path, _reference_trades() + [ok])
    plan, _, _ = _plan(path)
    assert plan["trade_changes"] == []


def test_zero_r_rows_are_recomputed_from_stored_risk(tmp_path):
    never = _trade(4, entry=3030.0, exit_=3032.0, sl=3025.0, risk=5.0, r=0.0)  # R tidak pernah dihitung
    path = _db(tmp_path, _reference_trades() + [never])
    plan, _, _ = _plan(path)
    assert len(plan["trade_changes"]) == 1
    c = plan["trade_changes"][0]
    assert c["reason"] == "r_multiple dihitung ulang"
    assert c["new_risk"] == pytest.approx(5.0)  # risiko tidak diubah
    assert c["new_r"] == pytest.approx(0.40)


def test_missing_risk_is_derived_from_sl_only_when_profit_nonzero(tmp_path):
    no_risk = _trade(4, entry=3030.0, exit_=3032.0, sl=3025.0, risk=0.0, r=0.0)
    flat = _trade(5, entry=3040.0, exit_=3040.0, sl=3035.0, risk=0.0, r=0.0, profit=0.0)
    path = _db(tmp_path, _reference_trades() + [no_risk, flat])
    plan, _, _ = _plan(path)
    changes = {c["id"]: c for c in plan["trade_changes"]}
    assert len(changes) == 1  # trade tanpa profit tidak diubah
    c = next(iter(changes.values()))
    assert c["new_risk"] == pytest.approx(5.0) and c["new_r"] == pytest.approx(0.40)
    assert c["reason"] == "risk_amount kosong, diturunkan dari SL"


def test_symbol_without_enough_samples_is_not_guessed(tmp_path):
    # hanya 1 trade EURUSD: nilai per satuan tidak dapat dipercaya -> risk tidak ditebak, hanya R dihitung ulang
    odd = _trade(4, symbol="EURUSD", volume=0.1, entry=1.1000, exit_=1.1010, sl=1.0990, risk=50.0, r=0.0, profit=10.0)
    path = _db(tmp_path, _reference_trades() + [odd])
    plan, _, _ = _plan(path)
    c = plan["trade_changes"][0]
    assert c["new_risk"] == pytest.approx(50.0)
    assert c["new_r"] == pytest.approx(0.20)


def test_trade_memory_is_synced_to_trade(tmp_path):
    bad = _trade(4, entry=3030.0, exit_=3032.0, sl=3025.0, risk=50.0)
    mem = TradeMemory(symbol="XAUUSD", side="BUY", entry_price=3030.0, sl=3025.0, tp=0.0, profit=bad.profit,
                      r_multiple=bad.r_multiple, result="win", close_reason="tp",
                      context={"risk_amount": 50.0, "pattern": "x"}, created_at=T0 + timedelta(minutes=4))
    path = _db(tmp_path, _reference_trades() + [bad], [mem])
    plan, _, _ = _plan(path)
    assert len(plan["memory_changes"]) == 1
    m = plan["memory_changes"][0]
    assert m["new_r"] == pytest.approx(0.40)
    assert m["context"]["risk_amount"] == pytest.approx(5.0)
    assert m["context"]["pattern"] == "x"  # field lain utuh
    assert plan["memory_unmatched"] == 0


def test_apply_backs_up_writes_and_is_idempotent(tmp_path):
    bad = _trade(4, entry=3030.0, exit_=3032.0, sl=3025.0, risk=50.0)
    never = _trade(5, entry=3040.0, exit_=3043.0, sl=3035.0, risk=5.0, r=0.0)
    mem = TradeMemory(symbol="XAUUSD", side="BUY", entry_price=3030.0, sl=3025.0, tp=0.0, profit=bad.profit,
                      r_multiple=bad.r_multiple, result="win", close_reason="tp",
                      context={"risk_amount": 50.0}, created_at=T0 + timedelta(minutes=4))
    path = _db(tmp_path, _reference_trades() + [bad, never], [mem])
    con = sqlite3.connect(str(path))
    try:
        trades, memory = rep.load(con)
        plan = rep.plan_changes(trades, memory)
        assert len(plan["trade_changes"]) == 2
        bak = rep.backup(con, path)
        assert bak.exists() and bak.name.startswith("ototrade.db.bak-prer-")
        rep.apply_changes(con, plan)
        trades2, memory2 = rep.load(con)
        again = rep.plan_changes(trades2, memory2)
        assert again["trade_changes"] == [] and again["memory_changes"] == []  # idempotent
        row = {t["id"]: t for t in trades2}
        assert row[bad.id]["risk_amount"] == pytest.approx(5.0)
        assert row[bad.id]["r_multiple"] == pytest.approx(0.40)
        assert row[never.id]["r_multiple"] == pytest.approx(0.60)
        assert memory2[0]["r_multiple"] == pytest.approx(0.40)
    finally:
        con.close()
    # cadangan berisi data SEBELUM perbaikan
    old = sqlite3.connect(str(bak))
    try:
        assert old.execute("select risk_amount from trades where ticket=?", (1004,)).fetchone()[0] == pytest.approx(50.0)
    finally:
        old.close()


def test_server_running_detects_open_port(tmp_path):
    import socket

    with socket.socket() as srv:
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        port = srv.getsockname()[1]
        assert rep.server_running(port=port) is True
    assert rep.server_running(port=port) is False
