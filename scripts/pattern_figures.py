r"""Grafik laporan analisis pola harga (PNG statis, latar putih; palet acuan skill dataviz).

  gambar 1  biaya relatif per jam (spread / ATR M5) per simbol, sumbu jam WIB musim dingin = jam NY + 12
  gambar 2  artefak rollover: rata-rata return tiap bar M5 di sekitar jeda harian, dua periode
  gambar 3  pola bot vs entri acak (hasil Bagian E)           [bila E_hasil.json ada]
  gambar 4  AUC omnibus per fold vs distribusi nol (Bagian D)   [bila D_hasil.json ada]

    .venv\Scripts\python.exe scripts\pattern_figures.py --long long13.pkl --res hasil_pola --out docs\gambar_pola
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker  # noqa: E402,F401
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

INK, INK2, GRID, BASE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
BLUE, ORANGE, AQUA, GRAY = "#257de0", "#f47230", "#00b894", "#9c9c9c"
BLUE_RAMP = ["#cce3fd", "#b6d5f8", "#9dc8f7", "#84b9f3", "#6aabf1", "#519ced", "#338ced", "#257de0",
             "#2370cd", "#1b64be", "#1757ac", "#0f4a96", "#0e3d7e"]

plt.rcParams.update({
    "font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 10, "text.color": INK, "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2, "axes.edgecolor": BASE, "axes.linewidth": 0.8,
    "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white",
})


def comma(v, _pos=None, nd=1):
    return f"{v:.{nd}f}".replace(".", ",").replace("-", "\u2212")


def style_axes(ax, grid_axis="y"):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis=grid_axis, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


def fig_cost_heatmap(res: Path, out: Path) -> None:
    a = pd.read_csv(res / "A_jam_biaya.csv")
    a["c_m5"] = a.spread_pts / a.atr_m5_pts
    a["wib"] = (a.nyh + 12) % 24
    piv = a.pivot(index="sym", columns="wib", values="c_m5").reindex(columns=range(24))
    order = piv.median(axis=1).sort_values().index
    piv = piv.loc[order]
    cmap = LinearSegmentedColormap.from_list("biru", BLUE_RAMP)
    cmap.set_bad("#f1f1f1")
    fig, ax = plt.subplots(figsize=(11.2, 5.4))
    im = ax.imshow(np.ma.masked_invalid(piv.to_numpy()), aspect="auto", cmap=cmap, vmin=0.0, vmax=0.6, interpolation="nearest")
    ax.set_xticks(range(24))
    ax.set_xticklabels([f"{h:02d}" for h in range(24)], fontsize=9)
    ax.set_yticks(range(len(piv)))
    ax.set_yticklabels(piv.index, fontsize=10)
    ax.set_xticks(np.arange(-0.5, 24, 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(piv), 1), minor=True)
    ax.grid(which="minor", color="white", linewidth=1.5)
    ax.tick_params(which="both", length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    # label langsung: jam termurah tiap simbol (selektif)
    for i, sym in enumerate(piv.index):
        row = piv.loc[sym]
        j = int(row.idxmin())
        v = float(row.min())
        ax.text(j, i, f"{v:.2f}".replace(".", ","), ha="center", va="center", fontsize=8, color="white" if v >= 0.33 else INK)
    ax.set_xlabel("Jam WIB (musim dingin; musim panas AS geser 1 jam lebih awal)", fontsize=10)
    ax.set_title("Biaya relatif per jam: spread dibagi ATR M5 (makin gelap = makin mahal)", loc="left", fontsize=12, color=INK, pad=24)
    ax.text(0, 1.02, "Angka di kotak = jam termurah tiap simbol. Kotak tergelap = 0,6 atau lebih. Abu-abu = tidak ada bar.", transform=ax.transAxes,
            fontsize=9, color=INK2, va="bottom")
    cb = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.015)
    cb.set_label("spread / ATR M5", color=INK2, fontsize=9)
    cb.outline.set_visible(False)
    cb.ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(comma))
    cb.ax.tick_params(length=0, labelsize=8)
    fig.tight_layout()
    fig.savefig(out / "1_biaya_per_jam.png", dpi=150)
    plt.close(fig)


def fig_rollover(long_path: str, out: Path) -> None:
    import pattern_study as ps

    data = ps.load_long(long_path)
    fx = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "NZDUSD", "EURJPY", "GBPJPY"]
    cut = pd.Timestamp("2026-03-15")
    slots = [(16, m) for m in range(30, 60, 5)] + [(18, m) for m in range(0, 35, 5)]
    acc = {(p, s): [] for p in (0, 1) for s in slots}
    for sym in fx:
        b = ps.Bars(data[sym]["M5"], "M5", sym=sym)
        ny = pd.DatetimeIndex(b.index).tz_localize("UTC").tz_convert("America/New_York")
        minute = np.asarray(ny.minute)
        with np.errstate(divide="ignore", invalid="ignore"):
            x = (b.C - b.O) / b.a
        ok = b.inrange & np.isfinite(x)
        late = np.asarray(b.index >= cut)
        for p, pm in ((0, ~late), (1, late)):
            for (h, m) in slots:
                sel = ok & pm & (b.nyh == h) & (minute == m)
                if sel.sum():
                    acc[(p, (h, m))].append(x[sel])
    mean = {k: (float(np.concatenate(v).mean()) if v else np.nan) for k, v in acc.items()}
    n = {k: int(sum(len(a) for a in v)) for k, v in acc.items()}
    pos = []
    xi = 0
    for (h, m) in slots:
        if (h, m) == (18, 0):
            xi += 1  # celah visual untuk jeda harian
        pos.append(xi)
        xi += 1
    xs = np.array(pos, float)
    w = 0.38
    fig, ax = plt.subplots(figsize=(10.4, 4.9))
    for p, color, lab, off in ((0, BLUE, "Jul 2025 sampai awal Mar 2026", -w / 2), (1, ORANGE, "pertengahan Mar sampai Des 2026", w / 2)):
        ys = np.array([mean[(p, s)] for s in slots])
        ax.bar(xs + off, ys, width=w - 0.04, color=color, label=lab, linewidth=0)
    ax.axhline(0, color=BASE, linewidth=0.8)
    ax.set_xticks(xs)
    ax.set_xticklabels([f"{h}:{m:02d}" for (h, m) in slots], rotation=90, fontsize=8)
    ax.set_ylabel("rata-rata return bar M5 (satuan ATR M5)", fontsize=9)
    style_axes(ax)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(comma))
    ax.set_title("Efek di sekitar jeda harian: nyata di data lama, nyaris hilang sejak Maret 2026", loc="left", fontsize=12, color=INK, pad=22)
    ax.text(0, 1.02, "8 pasangan FX, jam New York. Bar 16:55 (5 menit terakhir) dan 18:00 (5 menit pertama) memuat hampir seluruh efek.",
            transform=ax.transAxes, fontsize=9, color=INK2, va="bottom")
    gx = float(xs[[i for i, s in enumerate(slots) if s == (16, 55)][0]] + xs[[i for i, s in enumerate(slots) if s == (18, 0)][0]]) / 2
    ax.axvline(gx, color=GRID, linewidth=6, zorder=0)
    ax.text(gx + 0.35, -0.45, "jeda harian 17:00-18:00 NY\n(tidak ada bar)", ha="left", va="center", fontsize=8, color=INK2)
    for p, color, off in ((0, BLUE, -w / 2), (1, ORANGE, w / 2)):
        for s in ((16, 55), (18, 0)):
            i = slots.index(s)
            v = mean[(p, s)]
            ax.text(xs[i] + off, v + (0.03 if v >= 0 else -0.03), f"{v:+.2f}".replace(".", ","), ha="center", va="bottom" if v >= 0 else "top",
                    fontsize=8, color=INK)
    ax.legend(frameon=False, loc="lower left", fontsize=9, labelcolor=INK2)
    fig.tight_layout()
    fig.savefig(out / "2_rollover_artefak.png", dpi=150)
    plt.close(fig)


def fig_bot_vs_random(res: Path, out: Path) -> None:
    p = res / "E_hasil.json"
    if not p.exists():
        return
    r = json.loads(p.read_text(encoding="utf-8"))
    bot = r["bot"]["exp"]
    rows = [("V1", "arah diundi, waktu sama"), ("V2", "waktu dan arah acak"), ("V3", "hanya tren M5"), ("V4", "tarikan tanpa tren")]
    rows = [(k, n) for k, n in rows if k in r]
    fig, ax = plt.subplots(figsize=(9.6, 3.9))
    for i, (k, name) in enumerate(rows):
        y = len(rows) - 1 - i
        ax.plot([r[k]["exp_p05"], r[k]["exp_p95"]], [y, y], color=BLUE, linewidth=5, solid_capstyle="round", alpha=0.35)
        ax.plot([r[k]["exp_rata2"]], [y], "o", color=BLUE, markersize=8, markeredgecolor="white", markeredgewidth=2)
        ax.text(0.0, y, "p = " + comma(r[k]["p_bot_lebih_baik"], nd=2), va="center", ha="right", fontsize=10, color=INK)
    ax.axvline(bot, color=ORANGE, linewidth=2, zorder=1)
    ax.text(bot - 0.0006, len(rows) - 0.45, "bot " + comma(bot, nd=4) + "R", color=INK, ha="right", va="center", fontsize=9,
            bbox=dict(facecolor="white", edgecolor="none", pad=1.5))
    ax.text(0.0, len(rows) - 0.45, "peluang entri acak\nsama baik atau lebih baik", color=INK2, ha="right", va="center", fontsize=8)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([n for _, n in rows][::-1], fontsize=10)
    ax.set_xlabel("ekspektasi per trade (R). Titik = rata-rata entri acak, garis tebal = rentang 5-95% dari 100 ulangan", fontsize=9)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _p=None: comma(v, nd=2)))
    style_axes(ax, "x")
    ax.set_xlim(-0.052, 0.0)
    ax.set_ylim(-0.6, len(rows) - 0.05)
    ax.set_title("Pola masuk bot vs entri acak (aturan keluar, jam, dan penyaring sama)", loc="left", fontsize=12, color=INK, pad=14)
    fig.tight_layout()
    fig.savefig(out / "3_bot_vs_acak.png", dpi=150)
    plt.close(fig)


def fig_omnibus(res: Path, out: Path) -> None:
    p = res / "D_hasil.json"
    if not p.exists():
        return
    d = json.loads(p.read_text(encoding="utf-8"))
    tfs = [t for t in ("H1", "M5") if t in d]
    fig, axes = plt.subplots(len(tfs), 2, figsize=(11.4, 3.7 * len(tfs)), squeeze=False)
    for r, tf in enumerate(tfs):
        g = d[tf]
        ax = axes[r][0]
        for mname, color, lab, lw, z in (("logit", GRAY, "regresi logistik", 1.4, 2), ("gbm", BLUE, "boosting", 2.0, 3)):
            fs = g["folds"].get(mname, [])
            if not fs:
                continue
            ax.plot(range(len(fs)), [f["auc"] for f in fs], "o-", color=color, markersize=6, linewidth=lw, markeredgecolor="white",
                    markeredgewidth=1.5, label=lab, zorder=z)
        names = [f["fold"] for f in g["folds"]["gbm"]]
        p99 = g["gbm"]["auc_nol_p99"]
        ax.axhspan(0.5, p99, color=GRID, zorder=0)
        ax.text(0.02, p99 + 0.0004, "batas acak (persentil 99 dari data acak)", fontsize=8, color=INK2, va="bottom", ha="left",
                transform=ax.get_yaxis_transform())
        ax.axhline(0.5, color=BASE, linewidth=0.8)
        ax.set_xticks(range(len(names)))
        ax.set_xticklabels(names, fontsize=8, rotation=45 if len(names) > 6 else 0)
        ax.set_ylabel("AUC di luar sampel", fontsize=9)
        ax.yaxis.set_major_locator(matplotlib.ticker.MultipleLocator(0.005))
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _p=None: comma(v, nd=3)))
        ax.set_ylim(0.4975, max(0.5005, max(f["auc"] for m in ("logit", "gbm") for f in g["folds"].get(m, []))) + 0.003)
        ax.set_title(f"{tf}: seberapa baik arah bisa ditebak", loc="left", fontsize=11, color=INK)
        style_axes(ax)
        ax.legend(frameon=False, fontsize=9, loc="upper right", labelcolor=INK2)
        ax2 = axes[r][1]
        fs = g["folds"]["gbm"]
        x = np.arange(len(fs))
        w = 0.38
        ax2.bar(x - w / 2, [f["dec_gross"] for f in fs], width=w - 0.04, color=AQUA, label="sebelum biaya", linewidth=0)
        ax2.bar(x + w / 2, [f["dec_net"] for f in fs], width=w - 0.04, color=ORANGE, label="setelah spread", linewidth=0)
        ax2.axhline(0, color=BASE, linewidth=0.8)
        ax2.set_xticks(x)
        ax2.set_xticklabels(names, fontsize=8, rotation=45 if len(names) > 6 else 0)
        ax2.set_ylabel("return rata-rata desil terbaik (ATR)", fontsize=9)
        ax2.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _p=None: comma(v, nd=2)))
        ax2.set_title(f"{tf}: hasil bila mengikuti tebakan terbaik", loc="left", fontsize=11, color=INK)
        style_axes(ax2)
        if tf != "H1":
            ax2.set_ylim(top=0.16)
        ax2.legend(frameon=False, fontsize=9, loc="lower left" if tf == "H1" else "upper right", labelcolor=INK2)
    fig.tight_layout()
    fig.savefig(out / "4_omnibus_auc.png", dpi=150)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--long", required=True)
    ap.add_argument("--res", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", default="1,2,3,4")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    res = Path(args.res)
    only = set(args.only.split(","))
    if "1" in only:
        fig_cost_heatmap(res, out)
    if "2" in only:
        fig_rollover(args.long, out)
    if "3" in only:
        fig_bot_vs_random(res, out)
    if "4" in only:
        fig_omnibus(res, out)
    print("gambar tersimpan di", out)


if __name__ == "__main__":
    main()
