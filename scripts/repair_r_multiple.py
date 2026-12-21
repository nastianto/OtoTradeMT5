r"""Perbaiki skala risk_amount / r_multiple pada trade tertutup di data\ototrade.db.

Latar belakang (dianalisis 21 Des 2026, lihat docs/perbaikan_r_multiple.md):
  1. 11 trade scalp XAUUSD (id 338-348, 16 Des 2026) tercatat dengan risk_amount sekitar 10x terlalu besar,
     karena trade_tick_value broker untuk CFD logam salah. Penyebabnya sudah diperbaiki di
     mt5_client.calibrated_tick_value (17 Des), tetapi baris lama tidak. R = profit / risk_amount jadi
     sekitar 10x terlalu kecil (mis. +0,03R padahal +0,25R; -0,10R padahal -1,00R).
  2. Sekitar 90 trade era LLM (30 Nov - 2 Des) tidak pernah dihitung r_multiple-nya (tersimpan 0,0).
  3. Tabel trade_memory (memori belajar) menyimpan salinan r_multiple dan context.risk_amount yang sama salahnya.

Aturan perbaikan (deterministik, dapat diulang; menjalankan dua kali tidak mengubah apa pun pada kali kedua):
  * Nilai per satu satuan harga per lot tiap simbol DITURUNKAN dari P&L nyata trade (median profit /
    (selisih harga x volume)); simbol dengan < 3 sampel atau sebaran > 5% tidak dipakai untuk deteksi.
  * Risiko awal berbasis SL = |entry - plan.stop_loss| x volume x nilai per satuan harga.
  * Bila risk_amount tersimpan berselisih >= 5x (atau <= 0,2x) dari risiko berbasis SL -> risk_amount diganti
    dengan risiko berbasis SL. Selisih kecil (mis. 1,5x karena pembulatan lot minimum) TIDAK disentuh.
  * risk_amount = 0 dengan profit != 0 -> diturunkan dari plan.stop_loss (atau kolom sl bila plan kosong).
  * r_multiple dihitung ulang = round(profit / risk_amount, 2): definisi yang sama dengan
    execution._finalize.
  * trade_memory dipasangkan ke trade (symbol, side, entry, profit; urutan waktu bila kembar) lalu
    r_multiple dan context.risk_amount disamakan dengan trade.

Pemakaian (server HARUS mati):
    .venv\Scripts\python.exe scripts\repair_r_multiple.py            # dry-run: hanya laporan
    .venv\Scripts\python.exe scripts\repair_r_multiple.py --apply    # cadangan otomatis, lalu tulis

Cadangan: data\ototrade.db.bak-prer-<waktu> (salinan konsisten lewat API backup SQLite). Log baris yang berubah:
data\repair_r_multiple-<waktu>.csv.
"""
from __future__ import annotations

import argparse
import csv
import json
import socket
import sqlite3
import statistics
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "data" / "ototrade.db"
RATIO_HI = 5.0       # risk_amount / risiko-dari-SL >= ini => salah skala
RATIO_LO = 0.2       # dan <= ini => salah skala (arah sebaliknya)
MIN_SAMPLES = 3
MAX_SPREAD = 0.05    # sebaran relatif (MAD / median) nilai-per-satuan yang masih dipercaya


def _plan(row: dict) -> dict:
    plan = row.get("plan")
    if isinstance(plan, str):
        try:
            plan = json.loads(plan)
        except Exception:  # noqa: BLE001
            plan = {}
    return plan if isinstance(plan, dict) else {}


def _f(x) -> float:
    try:
        return float(x or 0)
    except (TypeError, ValueError):
        return 0.0


def implied_value_per_unit(rows: list[dict]) -> dict[str, float]:
    """$ per satu satuan harga per lot, diturunkan dari P&L nyata (median; hanya bila stabil)."""
    samples: dict[str, list[float]] = defaultdict(list)
    for r in rows:
        d = (_f(r["exit_price"]) - _f(r["entry_price"])) * (1 if r["side"] == "BUY" else -1)
        if abs(d) > 0 and _f(r["volume"]) > 0:
            samples[r["symbol"]].append(_f(r["profit"]) / (d * _f(r["volume"])))
    out: dict[str, float] = {}
    for sym, vals in samples.items():
        if len(vals) < MIN_SAMPLES:
            continue
        med = statistics.median(vals)
        if med <= 0:
            continue
        mad = statistics.median(abs(v - med) for v in vals)
        if mad / med <= MAX_SPREAD:
            out[sym] = med
    return out


def risk_from_sl(entry: float, sl: float, volume: float, value_per_unit: float) -> float:
    return abs(entry - sl) * volume * value_per_unit


def dashboard_avg_r(rows: list[dict]) -> float:
    """Rata-rata R seperti stats.py: hanya trade dengan r_multiple tidak nol."""
    vals = [_f(r["r_multiple"]) for r in rows if _f(r["r_multiple"])]
    return sum(vals) / len(vals) if vals else 0.0


def plan_changes(trades: list[dict], memory: list[dict]) -> dict:
    """Hitung semua perubahan tanpa menulis apa pun."""
    closed = [t for t in trades if t["status"] == "closed"]
    vpu = implied_value_per_unit(closed)
    tchanges: list[dict] = []
    new_state: dict[int, tuple[float, float]] = {}  # id -> (risk_amount, r_multiple) setelah perbaikan
    for t in closed:
        risk = _f(t["risk_amount"])
        old_r = _f(t["r_multiple"])
        profit = _f(t["profit"])
        reason = ""
        sym_v = vpu.get(t["symbol"])
        plan_sl = _f(_plan(t).get("stop_loss"))
        sl_ref = plan_sl or _f(t["sl"])
        entry, vol = _f(t["entry_price"]), _f(t["volume"])
        sl_ok = bool(sl_ref) and (sl_ref - entry) * (1 if t["side"] == "BUY" else -1) < 0  # SL di sisi rugi
        new_risk = risk
        if sym_v and sl_ok:
            rp = risk_from_sl(entry, sl_ref, vol, sym_v)
            if risk > 0 and rp > 0 and plan_sl:
                ratio = risk / rp
                if ratio >= RATIO_HI or ratio <= RATIO_LO:
                    new_risk, reason = round(rp, 2), "risk_amount salah skala"
            elif risk == 0 and profit != 0 and rp > 0:
                new_risk, reason = round(rp, 2), "risk_amount kosong, diturunkan dari SL"
        new_r = old_r
        if new_risk > 0:
            new_r = round(profit / new_risk, 2)
        if abs(new_r - old_r) >= 0.005 or abs(new_risk - risk) >= 0.005:
            tchanges.append({
                "id": t["id"], "ticket": t["ticket"], "symbol": t["symbol"], "strategy_mode": t["strategy_mode"] or "-",
                "profit": profit, "old_risk": risk, "new_risk": new_risk, "old_r": old_r, "new_r": new_r,
                "reason": reason or "r_multiple dihitung ulang",
            })
        new_state[t["id"]] = (new_risk, new_r)

    # ---- trade_memory: pasangkan ke trade menurut (symbol, side, entry, profit) lalu urutan waktu
    def key(sym, side, entry, profit):
        return (sym, side, round(_f(entry), 5), round(_f(profit), 2))

    by_key_t: dict[tuple, list[dict]] = defaultdict(list)
    for t in sorted(closed, key=lambda x: (str(x["closed_at"]), x["id"])):
        by_key_t[key(t["symbol"], t["side"], t["entry_price"], t["profit"])].append(t)
    by_key_m: dict[tuple, list[dict]] = defaultdict(list)
    for m in sorted(memory, key=lambda x: (str(x["created_at"]), x["id"])):
        by_key_m[key(m["symbol"], m["side"], m["entry_price"], m["profit"])].append(m)
    mchanges: list[dict] = []
    unmatched = 0
    for k, mrows in by_key_m.items():
        trows = by_key_t.get(k, [])
        unmatched += max(0, len(mrows) - len(trows))
        for m, t in zip(mrows, trows):
            risk, r = new_state[t["id"]]
            ctx = m.get("context")
            if isinstance(ctx, str):
                try:
                    ctx = json.loads(ctx)
                except Exception:  # noqa: BLE001
                    ctx = {}
            ctx = ctx if isinstance(ctx, dict) else {}
            old_ctx_risk = _f(ctx.get("risk_amount"))
            new_ctx = dict(ctx)
            if risk > 0 and (old_ctx_risk == 0 or abs(old_ctx_risk - risk) >= 0.005) and ("risk_amount" in ctx or risk != _f(t["risk_amount"])):
                new_ctx["risk_amount"] = risk
            if abs(r - _f(m["r_multiple"])) >= 0.005 or new_ctx != ctx:
                mchanges.append({
                    "id": m["id"], "trade_id": t["id"], "symbol": m["symbol"], "profit": _f(m["profit"]),
                    "old_r": _f(m["r_multiple"]), "new_r": r, "old_ctx_risk": old_ctx_risk,
                    "new_ctx_risk": _f(new_ctx.get("risk_amount")), "context": new_ctx,
                })
    return {"value_per_unit": vpu, "trade_changes": tchanges, "memory_changes": mchanges,
            "memory_unmatched": unmatched, "new_state": new_state}


def load(con: sqlite3.Connection) -> tuple[list[dict], list[dict]]:
    con.row_factory = sqlite3.Row
    trades = [dict(r) for r in con.execute("select * from trades order by id")]
    memory = [dict(r) for r in con.execute("select * from trade_memory order by id")]
    return trades, memory


def summarize(trades: list[dict], new_state: dict[int, tuple[float, float]] | None) -> list[str]:
    closed = [t for t in trades if t["status"] == "closed"]
    lines = []
    groups: dict[str, list[dict]] = defaultdict(list)
    for t in closed:
        groups[t["strategy_mode"] or "(era LLM)"].append(t)
    for name, rows in sorted(groups.items()):
        before = dashboard_avg_r(rows)
        missing = sum(1 for r in rows if not _f(r["r_multiple"]) and _f(r["profit"]) != 0)
        txt = f"  {name:18s} n={len(rows):3d} | avg R (cara dashboard) {before:+.3f} | profit != 0 tetapi R = 0: {missing}"
        if new_state is not None:
            after_rows = [{**r, "r_multiple": new_state[r["id"]][1]} for r in rows]
            miss_after = sum(1 for r in after_rows if not _f(r["r_multiple"]) and _f(r["profit"]) != 0)
            txt += f" -> setelah: avg R {dashboard_avg_r(after_rows):+.3f}, R = 0 dengan profit: {miss_after}"
        lines.append(txt)
    return lines


def server_running(host: str = "127.0.0.1", port: int = 8010) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.6):
            return True
    except OSError:
        return False


def backup(con: sqlite3.Connection, db_path: Path) -> Path:
    dest = db_path.with_name(f"{db_path.name}.bak-prer-{datetime.now():%Y%m%d-%H%M%S}")
    out = sqlite3.connect(str(dest))
    try:
        con.backup(out)
    finally:
        out.close()
    return dest


def apply_changes(con: sqlite3.Connection, plan: dict) -> None:
    con.execute("BEGIN IMMEDIATE")
    try:
        for c in plan["trade_changes"]:
            con.execute("update trades set risk_amount=?, r_multiple=? where id=?", (c["new_risk"], c["new_r"], c["id"]))
        for c in plan["memory_changes"]:
            con.execute("update trade_memory set r_multiple=?, context=? where id=?",
                        (c["new_r"], json.dumps(c["context"]), c["id"]))
        con.commit()
    except Exception:
        con.rollback()
        raise


def write_log(plan: dict, db_path: Path) -> Path:
    out = db_path.with_name(f"repair_r_multiple-{datetime.now():%Y%m%d-%H%M%S}.csv")
    with out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["tabel", "id", "trade_id", "symbol", "profit", "risk_lama", "risk_baru", "r_lama", "r_baru", "alasan"])
        for c in plan["trade_changes"]:
            w.writerow(["trades", c["id"], c["id"], c["symbol"], c["profit"], c["old_risk"], c["new_risk"], c["old_r"], c["new_r"], c["reason"]])
        for c in plan["memory_changes"]:
            w.writerow(["trade_memory", c["id"], c["trade_id"], c["symbol"], c["profit"], c["old_ctx_risk"], c["new_ctx_risk"],
                        c["old_r"], c["new_r"], "disamakan dengan trade"])
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--db", default=str(DEFAULT_DB))
    ap.add_argument("--apply", action="store_true", help="tulis perubahan (default: dry-run)")
    ap.add_argument("--port", type=int, default=8010, help="port server yang harus mati sebelum --apply")
    args = ap.parse_args()
    db_path = Path(args.db)
    if not db_path.exists():
        print(f"[ERROR] database tidak ada: {db_path}")
        return 1
    if args.apply and server_running(port=args.port):
        print(f"[ERROR] server masih berjalan di port {args.port}. Matikan dulu (Ctrl+C di jendela server), lalu ulangi.")
        return 1
    uri = f"file:{db_path.as_posix()}?mode={'rw' if args.apply else 'ro'}"
    con = sqlite3.connect(uri, uri=True, timeout=10)
    try:
        trades, memory = load(con)
        plan = plan_changes(trades, memory)
        print("Nilai per satuan harga per lot (diturunkan dari P&L nyata):",
              {k: round(v, 1) for k, v in sorted(plan["value_per_unit"].items())})
        print(f"\nPerubahan di tabel trades      : {len(plan['trade_changes'])} baris")
        by_reason: dict[str, int] = defaultdict(int)
        for c in plan["trade_changes"]:
            by_reason[c["reason"]] += 1
        for k, v in by_reason.items():
            print(f"    - {k}: {v}")
        print(f"Perubahan di tabel trade_memory: {len(plan['memory_changes'])} baris (tanpa pasangan: {plan['memory_unmatched']})")
        print("\nBaris dengan risk_amount diperbaiki:")
        for c in plan["trade_changes"]:
            if c["new_risk"] != c["old_risk"]:
                print(f"    id {c['id']:4d} {c['symbol']:7s} risk {c['old_risk']:8.2f} -> {c['new_risk']:6.2f} | R {c['old_r']:+.2f} -> {c['new_r']:+.2f} | {c['reason']}")
        print("\nRingkasan per jenis strategi (avg R memakai definisi dashboard: hanya R != 0):")
        for line in summarize(trades, plan["new_state"]):
            print(line)
        if not args.apply:
            print("\n[DRY-RUN] tidak ada yang ditulis. Tambahkan --apply (server harus mati) untuk menerapkan.")
            return 0
        if not plan["trade_changes"] and not plan["memory_changes"]:
            print("\nTidak ada yang perlu diubah.")
            return 0
        bak = backup(con, db_path)
        print(f"\nCadangan dibuat: {bak}")
        apply_changes(con, plan)
        log = write_log(plan, db_path)
        # verifikasi: jalankan ulang rencana, harus kosong (idempotent)
        trades2, memory2 = load(con)
        again = plan_changes(trades2, memory2)
        print(f"Diterapkan. Log perubahan: {log}")
        print(f"Verifikasi idempotent: sisa perubahan trades={len(again['trade_changes'])}, trade_memory={len(again['memory_changes'])}")
        return 0 if not again["trade_changes"] and not again["memory_changes"] else 2
    finally:
        con.close()


if __name__ == "__main__":
    sys.exit(main())
