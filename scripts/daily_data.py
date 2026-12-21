r"""Unduh bar harian (D1) dari MT5 untuk uji trend-following harian.

Bar D1 broker ini memakai hari server "NY-close" (hari baru = 17:00 New York), jadi satu bar = satu hari
perdagangan Senin-Jumat tanpa bar Minggu, dan batas harinya tidak bergeser oleh DST. Indeks tanggal di
file hasil = tanggal server (naif), cukup untuk mengurutkan dan menyatukan simbol per hari.

Disimpan juga info simbol yang dipakai uji biaya: point, digits, mode dan nilai swap SAAT INI (riwayat
swap tidak tersedia, jadi hanya untuk estimasi sensitivitas), serta nama simbol di broker.

    .venv\Scripts\python.exe scripts\daily_data.py --out daily13.pkl
"""
from __future__ import annotations

import argparse
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from long_data import SYMBOLS13, resolve  # noqa: E402


def fetch_d1(mt5, symbol: str):
    broker = resolve(mt5, symbol)
    if broker is None:
        return None
    info = mt5.symbol_info(broker)
    mt5.symbol_select(broker, True)
    r = None
    for n in (10000, 7000, 5000, 3000):  # D1: permintaan >= 20000 bar gagal ('Call failed'); 10000 bar ~ 38 tahun
        r = mt5.copy_rates_from_pos(broker, mt5.TIMEFRAME_D1, 0, n)
        if r is not None and len(r):
            break
    if r is None or not len(r):
        return None
    idx = pd.to_datetime(np.asarray(r["time"], dtype="int64"), unit="s")
    df = pd.DataFrame({"open": r["open"], "high": r["high"], "low": r["low"], "close": r["close"],
                       "tick_volume": r["tick_volume"], "spread": r["spread"]}, index=idx)
    df = df[~df.index.duplicated(keep="first")].sort_index()
    meta = {
        "broker_symbol": broker, "point": float(info.point), "digits": int(info.digits),
        "swap_mode": int(info.swap_mode), "swap_long": float(info.swap_long), "swap_short": float(info.swap_short),
        "swap_rollover3days": int(info.swap_rollover3days),
        "tick_size": float(info.trade_tick_size), "tick_value": float(info.trade_tick_value),
        "contract_size": float(info.trade_contract_size),
    }
    return df, meta


def build(out: str | None) -> dict:
    import MetaTrader5 as mt5

    if not mt5.initialize():
        raise SystemExit("MT5 tidak bisa diinisialisasi")
    data: dict = {}
    for s in SYMBOLS13:
        t0 = time.time()
        got = fetch_d1(mt5, s)
        if got is None:
            print(f"  ! {s}: tidak ada data D1", flush=True)
            continue
        df, meta = got
        data[s] = {"D1": df, **meta}
        print(f"{s:7s} ({meta['broker_symbol']}) {len(df):6d} bar  {df.index[0].date()} -> {df.index[-1].date()}  "
              f"swap_mode={meta['swap_mode']} L={meta['swap_long']:+.2f} S={meta['swap_short']:+.2f}  ({time.time() - t0:.1f}s)",
              flush=True)
    mt5.shutdown()
    if out:
        pickle.dump(data, open(out, "wb"))
        print("disimpan:", out)
    return data


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    build(args.out)


if __name__ == "__main__":
    main()
