r"""Unduh dan cache data historis MT5 (H1, M15, M5, M1) untuk uji panjang, dengan konversi waktu
server -> UTC yang sadar DST.

Kenapa perlu: loader lama memakai SATU offset untuk seluruh riwayat (diperkirakan dari tick
terakhir; salah bila pasar tutup). Broker ini memakai waktu server "NY-close" (server = waktu New
York + 7 jam, mengikuti DST AS): GMT+2 saat musim dingin, GMT+3 saat musim panas. Offset tunggal
menggeser data musim panas 1 jam, yang merusak strategi berbasis jam sesi (ORB) dan filter jam.

    .venv\Scripts\python.exe scripts\long_data.py --out long13.pkl [--check]

--check hanya mencetak diagnosa pola buka/tutup mingguan (bukti konvensi waktu server).
"""
from __future__ import annotations

import argparse
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

SYMBOLS13 = ["EURUSD", "GBPUSD", "USDJPY", "XAUUSD", "AUDUSD", "USDCAD", "NZDUSD",
             "EURJPY", "GBPJPY", "XAGUSD", "US500", "US30", "DE40"]
TFS = ("H1", "M15", "M5", "M1")
# nama simbol di broker bisa beda dari nama kanonik proyek (config/symbols.yaml: aliases); DE40 = "DE30" di broker ini
ALIASES = {"DE40": ["DE40", "DE40.a", "GER40", "GER40.a", "DE30", "DE30.a"]}
NY_OFFSET_H = 7  # waktu server = waktu New York + 7 jam (konvensi NY-close)


def server_to_utc(server_epoch: np.ndarray) -> pd.DatetimeIndex:
    """Epoch 'waktu server' (detik, diperlakukan seolah UTC) -> DatetimeIndex UTC naif, sadar DST AS."""
    server = pd.to_datetime(np.asarray(server_epoch, dtype="int64"), unit="s")
    ny = (server - pd.Timedelta(hours=NY_OFFSET_H)).tz_localize(
        "America/New_York", ambiguous="NaT", nonexistent="NaT")
    return ny.tz_convert("UTC").tz_localize(None)


def resolve(mt5, symbol: str) -> str | None:
    for cand in ALIASES.get(symbol, [symbol]):
        if mt5.symbol_info(cand) is not None:
            return cand
    return None


def fetch(symbol: str, tf_name: str):
    import MetaTrader5 as mt5

    broker = resolve(mt5, symbol)
    if broker is None:
        return None
    info = mt5.symbol_info(broker)
    symbol = broker
    mt5.symbol_select(symbol, True)
    tf = getattr(mt5, "TIMEFRAME_" + tf_name)
    r = None
    for n in (99999, 80000, 60000, 40000, 20000):
        r = mt5.copy_rates_from_pos(symbol, tf, 0, n)
        if r is not None and len(r):
            break
    if r is None or not len(r):
        return None
    idx = server_to_utc(r["time"])
    df = pd.DataFrame({"open": r["open"], "high": r["high"], "low": r["low"], "close": r["close"],
                       "tick_volume": r["tick_volume"], "spread": r["spread"]}, index=idx)
    df = df[~df.index.isna()]
    df = df[~df.index.duplicated(keep="first")].sort_index()
    return df, float(info.point), r["time"]


def build(out: str | None, only: list[str] | None = None, merge: str | None = None) -> dict:
    import MetaTrader5 as mt5

    if not mt5.initialize():
        raise SystemExit("MT5 tidak bisa diinisialisasi")
    data: dict = pickle.load(open(merge, "rb")) if merge else {}
    for s in (only or SYMBOLS13):
        entry: dict = {}
        for tf in TFS:
            t0 = time.time()
            got = fetch(s, tf)
            if got is None:
                print(f"  ! {s} {tf}: tidak ada data")
                continue
            df, point, _raw = got
            entry[tf] = df
            entry["point"] = point
            print(f"{s:7s} {tf:3s} {len(df):6d} bar  {str(df.index[0])[:16]} -> {str(df.index[-1])[:16]}  ({time.time() - t0:.1f}s)",
                  flush=True)
        if entry:
            data[s] = entry
    mt5.shutdown()
    if out:
        pickle.dump(data, open(out, "wb"))
        print("disimpan:", out)
    return data


def check_dst(symbol: str = "EURUSD") -> None:
    """Bukti konvensi waktu server: jam pertama/terakhir tiap minggu di waktu SERVER dan UTC, per musim."""
    import MetaTrader5 as mt5

    if not mt5.initialize():
        raise SystemExit("MT5 tidak bisa diinisialisasi")
    r = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_H1, 0, 99999)
    mt5.shutdown()
    srv = pd.to_datetime(r["time"], unit="s")
    utc = server_to_utc(r["time"])
    df = pd.DataFrame({"srv": srv, "utc": utc})
    df["week"] = df["srv"].dt.to_period("W-SAT")  # pekan perdagangan: Minggu..Sabtu (waktu server)
    g = df.groupby("week")
    first, last = g.first(), g.last()
    # musim berdasar aturan DST AS pada waktu UTC bar terakhir
    ny = last["utc"].dt.tz_localize("UTC").dt.tz_convert("America/New_York")
    summer = ny.apply(lambda t: bool(t.dst()))
    last = last.assign(summer=summer.values, srv_hour=last["srv"].dt.hour, utc_hour=last["utc"].dt.hour,
                       wd=last["srv"].dt.weekday)
    first = first.assign(summer=summer.values, srv_hour=first["srv"].dt.hour, utc_hour=first["utc"].dt.hour,
                         wd=first["srv"].dt.weekday)
    for label, d in (("BAR TERAKHIR pekan", last), ("BAR PERTAMA pekan", first)):
        print(f"\n{label} ({symbol}, H1, {len(d)} pekan)")
        for sm in (False, True):
            sub = d[d["summer"] == sm]
            print(f"  {'musim panas (DST AS aktif)' if sm else 'musim dingin'}:  n={len(sub)}")
            print("    jam SERVER :", sub["srv_hour"].value_counts().head(3).to_dict(),
                  "| hari:", sub["wd"].value_counts().head(2).to_dict())
            print("    jam UTC    :", sub["utc_hour"].value_counts().head(3).to_dict())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", help="file pickle tujuan")
    ap.add_argument("--check", action="store_true", help="hanya diagnosa konvensi waktu server")
    ap.add_argument("--only", default="", help="unduh hanya simbol ini (pisah koma); gabungkan dengan --merge")
    ap.add_argument("--merge", default="", help="pickle yang sudah ada; simbol --only menggantikan isinya")
    args = ap.parse_args()
    if args.check:
        check_dst()
        return
    build(args.out, only=[x for x in args.only.split(",") if x] or None, merge=args.merge or None)


if __name__ == "__main__":
    main()
