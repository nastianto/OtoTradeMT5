r"""Autopsi transaksi: bedah setiap trade quick_scalp yang sudah tertutup dengan bar M1 MT5 (baca-saja).

Untuk tiap trade: jalur harga sejak entri sampai keluar (MFE/MAE dalam ATR, % target, % SL), apakah level kunci profit
tercapai, apa yang terjadi 15 menit sesudah keluar, kondisi pasar saat sinyal (ADX, rasio ATR, jarak ke EMA20, dst.),
seberapa dekat simulator laboratorium (scripts/scalp_lab.py, aturan keluar X1 = bot) dengan hasil nyata, dan satu kalimat
pelajaran. Ringkasan masuk ke docs/belajar_dari_transaksi.md, data per trade ke docs/hasil_belajar/autopsi_trade.csv,
angka kuncinya ke data/lab/autopsy_summary.json (dibaca oleh docs/skill_scalping.md).

JUJUR TENTANG BATAS: hanya puluhan trade (mayoritas emas). Perbandingan pemenang vs pecundang di sini DESKRIPTIF; tidak ada
aturan masuk yang boleh diturunkan dari 36 trade (tahan koreksi: ambang Bonferroni dicetak di laporan). Pembelajaran yang
sah secara statistik datang dari laboratorium (ribuan sinyal per hari), bukan dari autopsi ini.

    .venv\Scripts\python.exe scripts\trade_autopsy.py
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import scalp_lab as SL  # noqa: E402

DB_PATH = ROOT / "data" / "ototrade.db"
OUT_MD = ROOT / "docs" / "belajar_dari_transaksi.md"
OUT_DIR = ROOT / "docs" / "hasil_belajar"
SUMMARY_JSON = SL.LAB_DIR / "autopsy_summary.json"
POST_MIN = 15          # menit sesudah keluar yang diperiksa
TP_MULT, SL_MULT, LOCK_FRAC = 0.35, 1.2, 0.6


def load_trades() -> pd.DataFrame:
    """Salin DB ke memori lewat API backup SQLite (aman saat server berjalan), lalu baca trade quick_scalp yang tertutup."""
    src = sqlite3.connect(DB_PATH.as_uri() + "?mode=ro", uri=True)
    mem = sqlite3.connect(":memory:")
    src.backup(mem)
    src.close()
    df = pd.read_sql_query("select * from trades where status='closed' and strategy_mode='quick_scalp' order by opened_at", mem)
    mem.close()
    for c in ("opened_at", "closed_at"):
        df[c] = pd.to_datetime(df[c])
    return df


def reason_class(real_reason: str, profit: float, r_real: float) -> str:
    """Keluar 'sl' dengan hasil di sekitar nol/positif = SL yang sudah digeser oleh kunci profit; -1R penuh = SL asli."""
    if real_reason == "tp":
        return "tp"
    if real_reason == "sl":
        return "lock" if (profit > 0 or r_real > -0.5) else "sl"
    if "time" in real_reason:
        return "time"
    return real_reason


def classify(row: dict) -> str:
    rc = reason_class(row["close_reason"], row["profit"], row["r_real"])
    if rc == "tp":
        return "TP"
    if rc == "lock":
        return "Kunci profit" if row["profit"] > 0 else "Kunci (impas)"
    if rc == "time":
        return "Time stop"
    if rc == "sl":
        return "SL langsung" if row["mfe_tp"] < 0.3 else "SL setelah naik"
    return rc


def lesson(row: dict) -> str:
    t = row["jenis"]
    mfe, mae = row["mfe_tp"] * 100, row["mae_sl"] * 100
    if t == "TP":
        return f"Target tercapai dalam {row['menit']:.0f} menit; tekanan lawan maks {mae:.0f}% dari SL."
    if t in ("Kunci profit", "Kunci (impas)"):
        return (f"Sempat {mfe:.0f}% menuju target, kunci profit menutup di {row['r_real']:+.2f}R lalu pasar berbalik; "
                f"hasil lebih kecil dari target penuh.")
    if t == "Time stop":
        return f"Tidak ada kemajuan memadai dalam {row['menit']:.0f} menit (maks {mfe:.0f}% target): pasar datar, keluar di harga pasar."
    if t == "SL langsung":
        return (f"Harga langsung melawan (maks {mfe:.0f}% target ke arah kita, {mae:.0f}% SL terpakai); pullback tidak menjadi "
                f"kelanjutan tren." + (" Sesudah keluar harga sempat ke target." if row["post_mfe_tp"] >= 1.0 else ""))
    if t == "SL setelah naik":
        return (f"Sempat {mfe:.0f}% menuju target tapi belum menyentuh level kunci (60%), lalu berbalik ke SL."
                + (" Sesudah keluar harga sempat ke target." if row["post_mfe_tp"] >= 1.0 else ""))
    return ""


def mann_whitney_p(a: np.ndarray, b: np.ndarray, n_perm: int = 20000, seed: int = 3) -> float:
    """Uji peringkat dua kelompok (Mann-Whitney) dengan p-value permutasi 2 sisi; tanpa scipy."""
    a, b = a[np.isfinite(a)], b[np.isfinite(b)]
    if len(a) < 3 or len(b) < 3:
        return float("nan")
    x = np.r_[a, b]
    ranks = pd.Series(x).rank().to_numpy()
    na, nt = len(a), len(x)
    exp = na * (nt + 1) / 2.0
    dev = abs(ranks[:na].sum() - exp)
    rng = np.random.default_rng(seed)
    cnt = 0
    for _ in range(n_perm):
        cnt += abs(ranks[rng.permutation(nt)[:na]].sum() - exp) >= dev - 1e-9
    return float((cnt + 1) / (n_perm + 1))


def analyse(trades: pd.DataFrame) -> pd.DataFrame:
    rows = []
    ctx: dict = {}
    for sym in sorted(trades["symbol"].unique()):
        got = SL.load_bars(sym)
        if got is None:
            print(f"  ! {sym}: tidak ada bar M1 tersimpan (jalankan scalp_lab.py --update)")
            continue
        df, point = got
        F, A, L, ts_s = SL.prepare_symbol(df, point, fill_zero_spread=True)
        ctx[sym] = (F, A, L, ts_s, point)
    for _, t in trades.iterrows():
        if t["symbol"] not in ctx:
            continue
        F, A, L, ts_s, point = ctx[t["symbol"]]
        n = len(ts_s)
        buy = t["side"] == "BUY"
        d = 1.0 if buy else -1.0
        opened = pd.Timestamp(t["opened_at"]).floor("min")
        closed = pd.Timestamp(t["closed_at"]).floor("min")
        j = int(F.index.searchsorted(opened))
        if j >= n or F.index[j] != opened or j < 1:
            print(f"  ! trade {t['id']}: bar entri {opened} tidak ada di data M1")
            continue
        i = j - 1
        ke = int(F.index.searchsorted(closed))
        ke = min(max(ke, j), n - 1)
        atr = float(A["m5_atr"][i])
        entry, exit_p = float(t["entry_price"]), float(t["exit_price"])
        tp_d, sl_d = TP_MULT * atr, SL_MULT * atr
        o, h, l, c, spr = L["o"], L["h"], L["l"], L["c"], L["spr"]
        sl_row = abs(entry - float(t["sl"]))
        # jalur: BUY dinilai di bid, SELL di ask (= bid + spread bar itu)
        if buy:
            fav = max(h[k] for k in range(j, ke + 1)) - entry
            adv = entry - min(l[k] for k in range(j, ke + 1))
        else:
            fav = entry - min(l[k] + spr[k] for k in range(j, ke + 1))
            adv = max(h[k] + spr[k] for k in range(j, ke + 1)) - entry
        fav, adv = max(fav, 0.0), max(adv, 0.0)
        # setelah keluar
        kp = min(ke + POST_MIN, n - 1)
        if ke + 1 <= kp:
            if buy:
                post_fav = max(h[k] for k in range(ke + 1, kp + 1)) - entry
            else:
                post_fav = entry - min(l[k] + spr[k] for k in range(ke + 1, kp + 1))
        else:
            post_fav = 0.0
        real_move = (exit_p - entry) * d
        # simulator (aturan keluar bot)
        sim = SL.sim_one(L, i, buy, SL.EXITS["X1_bot"], n)
        if sim is not None:
            sim_r, sim_reason, sim_k, _cost, sim_entry, sim_sl, sim_r_opt = sim
        else:
            sim_r, sim_reason, sim_k, sim_entry, sim_r_opt = float("nan"), "", ke, float("nan"), float("nan")
        sim_entry_price = L["o"][j] + (L["spr"][j] if buy else 0.0)
        row = {
            "id": int(t["id"]), "simbol": t["symbol"], "arah": t["side"], "masuk_utc": t["opened_at"], "keluar_utc": t["closed_at"],
            "menit": (pd.Timestamp(t["closed_at"]) - pd.Timestamp(t["opened_at"])).total_seconds() / 60.0,
            "profit": float(t["profit"]) + float(t["commission"] or 0.0) + float(t["swap"] or 0.0),
            "close_reason": t["close_reason"], "atr_m5": atr, "tp_d": tp_d, "sl_d": sl_d,
            "sl_row_vs_plan": sl_row / sl_d if sl_d > 0 else float("nan"),
            "r_real": real_move / sl_d if sl_d > 0 else float("nan"),
            "mfe_atr": fav / atr, "mae_atr": adv / atr, "mfe_tp": fav / tp_d, "mae_sl": adv / sl_d,
            "lock_reached": bool(fav >= LOCK_FRAC * tp_d), "post_mfe_tp": post_fav / tp_d,
            "sim_r": sim_r, "sim_r_opt": sim_r_opt, "sim_reason": sim_reason, "sim_menit": (sim_k - j + 1) if sim is not None else float("nan"),
            "slip_entry_spread": ((entry - sim_entry_price) * d) / (L["spr"][j] if L["spr"][j] > 0 else float("nan")),
            "slip_entry_atr": ((entry - sim_entry_price) * d) / atr,
        }
        # kondisi saat sinyal (searah posisi: positif = mendukung arah trade)
        row.update({
            "adx5": float(A["m5_adx"][i]), "atr_ratio": float(A["m5_atr_ratio"][i]),
            "rsi7_dir": float(A["rsi7"][i]) if buy else 100.0 - float(A["rsi7"][i]),
            "dist_ema20_atr": float((A["c"][i] - A["e20"][i]) * d / atr),
            "sep_m5_atr": float((A["m5_e20"][i] - A["m5_e50"][i]) * d / atr),
            "slope_m5_atr": float(A["m5_slope3"][i] * d / atr),
            "spr_per_atr": float(A["spr"][i] / atr), "jam_utc": int(A["hour"][i]),
            "hari": int(F.index[i].day_of_week), "h1_searah": bool((A["h1_up"][i] if buy else A["h1_dn"][i])),
            "st5_searah": bool((A["m5_st"][i] == (1 if buy else -1))),
        })
        row["jenis"] = classify(row)
        row["real_class"] = reason_class(t["close_reason"], row["profit"], row["r_real"])
        row["sim_class"] = {"lock": "lock", "tp": "tp", "sl": "sl", "time": "time", "hard_time": "time"}.get(sim_reason, sim_reason)
        row["pelajaran"] = lesson(row)
        rows.append(row)
    return pd.DataFrame(rows)


def build_report(R: pd.DataFrame, run_at: str) -> tuple[str, dict]:
    n = len(R)
    L: list[str] = []
    L.append("# Belajar dari setiap transaksi (autopsi trade quick_scalp)\n")
    L.append(f"_Dibuat otomatis oleh `scripts/trade_autopsy.py` pada {run_at} UTC dari {n} trade quick_scalp yang sudah tertutup "
             f"(bar M1 MT5, baca-saja). Jangan diedit manual._\n")
    L.append("**Batas yang jujur:** sampel kecil dan didominasi emas. Bagian perbandingan di bawah bersifat deskriptif; tidak ada "
             "aturan masuk yang diturunkan dari sini. Bukti statistik datang dari laboratorium (`docs/lab_scalping.md`).\n")
    if n == 0:
        return "\n".join(L), {}
    win = R["profit"] > 0
    pnl = R["profit"].sum()
    L.append("## 1. Gambaran hasil nyata\n")
    L.append(f"* {n} trade, menang {int(win.sum())} ({100 * win.mean():.0f}%), laba bersih setelah komisi **{pnl:+.2f}** "
             f"(rata-rata menang {R.loc[win, 'profit'].mean():+.2f}, rata-rata kalah {R.loc[~win, 'profit'].mean():+.2f}).")
    be_wr = -R.loc[~win, "profit"].mean() / (R.loc[win, "profit"].mean() - R.loc[~win, "profit"].mean())
    L.append(f"* Dengan rasio menang/kalah sebesar ini, win rate impas = **{100 * be_wr:.0f}%**; win rate nyata {100 * win.mean():.0f}% "
             f"(selisih {100 * (win.mean() - be_wr):+.0f} poin; SE sekitar {100 * np.sqrt(win.mean() * (1 - win.mean()) / n):.0f} poin).")
    by = R.groupby("jenis").agg(n=("profit", "size"), profit=("profit", "sum"), rata=("profit", "mean"), mfe_tp=("mfe_tp", "mean"),
                                 mae_sl=("mae_sl", "mean"), menit=("menit", "mean")).sort_values("n", ascending=False)
    L.append("\n**Pola keluar** (MFE = gerak terjauh searah trade, % dari jarak target; MAE = gerak terjauh melawan, % dari jarak SL):\n")
    L.append(SL.md_table([[k, int(r["n"]), f"{r['profit']:+.2f}", f"{r['rata']:+.2f}", f"{100 * r['mfe_tp']:.0f}%",
                           f"{100 * r['mae_sl']:.0f}%", f"{r['menit']:.1f}"] for k, r in by.iterrows()],
                          ["jenis", "n", "laba total", "laba rata-rata", "MFE rata-rata", "MAE rata-rata", "menit"]))
    L.append("")
    sym = R.groupby("simbol").agg(n=("profit", "size"), menang=("profit", lambda x: int((x > 0).sum())), profit=("profit", "sum"))
    L.append("Per simbol: " + "; ".join(f"{k} {int(r['n'])} trade, {int(r['menang'])} menang, {r['profit']:+.2f}" for k, r in sym.iterrows())
             + ".\n")

    L.append("## 2. Seberapa dipercaya simulator laboratorium?\n")
    ok = R.dropna(subset=["sim_r"])
    same = (ok["real_class"] == ok["sim_class"]).mean() if len(ok) else float("nan")
    diff = (ok["r_real"] - ok["sim_r"])
    L.append(f"* Jenis keluar sama (tp/kunci/sl/time) pada **{100 * same:.0f}%** dari {len(ok)} trade.")
    L.append(f"* Selisih R (nyata - simulasi) rata-rata **{diff.mean():+.3f}R** (SD {diff.std():.3f}); korelasi R nyata vs simulasi "
             f"{ok['r_real'].corr(ok['sim_r']):.2f}. Selisih negatif berarti eksekusi nyata lebih buruk dari model (slippage, penundaan, kunci profit).")
    inside = ((ok["r_real"] >= ok["sim_r"] - 0.1) & (ok["r_real"] <= ok["sim_r_opt"] + 0.1)).mean() if len(ok) else float("nan")
    L.append(f"* R nyata berada di dalam rentang [konservatif - 0.1R, optimistis + 0.1R] pada **{100 * inside:.0f}%** trade; selisih terhadap batas "
             f"optimistis {((ok['r_real'] - ok['sim_r_opt']).mean()):+.3f}R. Rentang itu muncul karena urutan SL/TP dalam satu bar M1 tidak diketahui.")
    sl_ent = R["slip_entry_spread"].replace([np.inf, -np.inf], np.nan)
    L.append(f"* Harga masuk nyata vs open bar berikutnya + spread: rata-rata **{sl_ent.mean():+.2f} spread** "
             f"({R['slip_entry_atr'].mean():+.3f} ATR; masuk beberapa detik setelah menit baru, jadi sebagian adalah gerak harga biasa).")
    mism = ok[ok["real_class"] != ok["sim_class"]]
    if len(mism):
        L.append("* Tidak cocok: " + "; ".join(f"#{int(r['id'])} nyata {r['real_class']}/simulasi {r['sim_class']}" for _, r in mism.head(8).iterrows())
                 + (" ..." if len(mism) > 8 else "") + ".")
    L.append("")

    L.append("## 3. Kondisi saat sinyal: pemenang vs pecundang (deskriptif)\n")
    feats = [("adx5", "ADX14 M5"), ("atr_ratio", "rasio ATR M5"), ("rsi7_dir", "RSI7 M1 (searah)"), ("dist_ema20_atr", "jarak ke EMA20 M1 (ATR)"),
             ("sep_m5_atr", "pemisahan EMA20-EMA50 M5 (ATR)"), ("slope_m5_atr", "kemiringan EMA20 M5 (ATR)"),
             ("spr_per_atr", "spread / ATR"), ("jam_utc", "jam UTC")]
    rows3, pmin, ps_all = [], 1.0, []
    for col, name in feats:
        a, b = R.loc[win, col].to_numpy(float), R.loc[~win, col].to_numpy(float)
        p = mann_whitney_p(a, b)
        pmin = min(pmin, p) if np.isfinite(p) else pmin
        ps_all.append(p)
        rows3.append([name, f"{np.nanmedian(a):.2f}", f"{np.nanmedian(b):.2f}", f"{p:.3f}" if np.isfinite(p) else "-"])
    L.append(SL.md_table(rows3, ["fitur", "median menang", "median kalah", "p (Mann-Whitney)"]))
    bonf = 0.05 / len(feats)
    L.append(f"\nAmbang setelah koreksi {len(feats)} fitur (Bonferroni) = **{bonf:.4f}**; p terkecil = {pmin:.3f} -> "
             + ("ADA fitur yang lolos koreksi (tetap eksploratif)." if pmin < bonf else "**tidak ada fitur yang membedakan menang/kalah secara andal**.")
             + f" Searah tren H1: {100 * R['h1_searah'].mean():.0f}% trade; searah Supertrend M5: {100 * R['st5_searah'].mean():.0f}%.\n")

    L.append("## 4. Pelajaran per transaksi\n")
    rows4 = []
    for _, r in R.sort_values("masuk_utc").iterrows():
        rows4.append([int(r["id"]), pd.Timestamp(r["masuk_utc"]).strftime("%m-%d %H:%M"), r["simbol"], r["arah"],
                      f"{r['profit']:+.2f}", f"{r['r_real']:+.2f}", r["jenis"], f"{100 * r['mfe_tp']:.0f}%", f"{100 * r['mae_sl']:.0f}%", r["pelajaran"]])
    L.append(SL.md_table(rows4, ["id", "masuk (UTC)", "simbol", "arah", "laba", "R", "jenis", "MFE", "MAE", "pelajaran"]))
    L.append("")

    tp_share = float((R["jenis"] == "TP").mean())
    direct = R[R["jenis"] == "SL langsung"]
    after = R[R["jenis"] == "SL setelah naik"]
    ts = R[R["jenis"] == "Time stop"]
    L.append("## 5. Pengetahuan yang diambil (dan yang tidak)\n")
    L.append(f"1. **Struktur hasil**: {100 * tp_share:.0f}% trade berakhir TP penuh; sisanya kunci profit kecil, time stop, atau SL penuh. "
             f"Kerugian SL penuh {-direct['profit'].sum() - after['profit'].sum():.2f} total vs time stop {-ts['profit'].sum():.2f}: "
             "kerugian berasal terutama dari sedikit SL penuh yang besar (lot minimum emas membuat satu SL = $3.5-$7.7), "
             "bukan dari kemenangan yang kurang banyak.")
    L.append(f"2. **Simulator**: selisih R nyata-simulasi {diff.mean():+.3f}R; angka lab untuk aturan bot (X1) boleh dipakai sebagai perkiraan "
             "bila selisih ini kecil dibanding biaya spread (~0.04R), dan hasil nyata dianggap lebih buruk sebesar selisih itu.")
    L.append("3. **Kondisi sinyal**: tidak ada fitur yang andal membedakan menang/kalah pada sampel sekecil ini (lihat bagian 3); "
             "karena itu tidak ada filter baru yang diusulkan dari autopsi. Filter hanya boleh datang dari uji laboratorium dengan data forward.")
    L.append("4. **Kebiasaan yang dibawa ke transaksi berikutnya** (tanpa mengubah bot): setiap trade tertutup masuk ke autopsi ini; "
             "laboratorium menilai ulang 90 varian setiap hari; perubahan aturan bot hanya setelah vonis `terbukti` dan persetujuan pengguna.\n")

    summ = {
        "generated_at": run_at, "n": n, "win_rate": float(win.mean()), "pnl": float(pnl), "breakeven_wr": float(be_wr),
        "type_counts": {k: int(v) for k, v in R["jenis"].value_counts().items()},
        "sim_same_class_pct": float(same) if np.isfinite(same) else None,
        "r_diff_real_minus_sim": float(diff.mean()) if len(diff) else None,
        "min_feature_p": float(pmin), "bonferroni": float(bonf), "sim_inside_bracket_pct": float(inside) if np.isfinite(inside) else None,
        "slip_entry_spread_mean": float(sl_ent.mean()) if sl_ent.notna().any() else None,
    }
    return "\n".join(L), summ


def main() -> int:
    SL.lower_priority()
    trades = load_trades()
    print(f"{len(trades)} trade quick_scalp tertutup di DB (salinan memori, baca-saja)")
    R = analyse(trades)
    run_at = f"{pd.Timestamp.now('UTC'):%Y-%m-%d %H:%M}"
    text, summ = build_report(R, run_at)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    SL.LAB_DIR.mkdir(parents=True, exist_ok=True)
    R.to_csv(OUT_DIR / "autopsi_trade.csv", index=False)
    OUT_MD.write_text(text, encoding="utf-8")
    SUMMARY_JSON.write_text(json.dumps(summ, indent=1), encoding="utf-8")
    print(f"Laporan: {OUT_MD}\nCSV: {OUT_DIR / 'autopsi_trade.csv'}\nRingkasan: {SUMMARY_JSON}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
