"""Pustaka sinyal untuk riset besar (scripts/riset_besar.py): indikator lama dan baru, price action, SMC/ICT, struktur sesi.

Kontrak setiap sinyal: (buy, sell) = array boolean sepanjang jumlah bar; nilai bar ke-i hanya memakai bar <= i (diputuskan saat bar i
tutup, entri di open bar berikutnya). Sinyal adalah KEJADIAN (bukan keadaan). Arah "balik" dibuat oleh mesin, bukan di sini.
Kausalitas tiap sinyal diuji otomatis (riset_besar.py --selftest): memotong data di tengah tidak boleh mengubah sinyal sebelumnya.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

import indicator_tournament as IT


# ----------------------------------------------------------------------------- utilitas
def prev(x, k: int = 1):
    x = np.asarray(x)
    out = np.empty_like(x)
    out[k:] = x[:-k]
    out[:k] = False if x.dtype == bool else np.nan
    return out


def xup(a, b):
    a = np.asarray(a, float)
    b = np.broadcast_to(np.asarray(b, float), a.shape)
    return (a > b) & (prev(a) <= prev(b))


def xdn(a, b):
    a = np.asarray(a, float)
    b = np.broadcast_to(np.asarray(b, float), a.shape)
    return (a < b) & (prev(a) >= prev(b))


def first_of(cond):
    """True hanya pada bar pertama sebuah rentetan True."""
    cond = np.asarray(cond, bool)
    return cond & ~prev(cond)


def rsum(x, n):
    return pd.Series(x).rolling(n).sum().to_numpy()


def rstd(x, n):
    return pd.Series(x).rolling(n).std(ddof=0).to_numpy()


def wma(x, n):
    x = np.asarray(x, float)
    w = np.arange(n, 0, -1, dtype=float)
    y = np.convolve(np.nan_to_num(x), w / w.sum(), "full")[: len(x)]
    bad = pd.Series(np.isnan(x)).rolling(n, min_periods=1).max().to_numpy() > 0
    y[bad] = np.nan
    y[: n - 1] = np.nan
    return y


def atr_rma(h, l, c, n):
    return IT.rma(IT.true_range(h, l, c), n)


def pivots(h, l, k: int):
    """Pivot swing k kiri k kanan; nilai baru diketahui di bar pivot+k. Return (harga_ph, idx_ph, harga_pl, idx_pl) terakhir yang
    SUDAH terkonfirmasi pada tiap bar."""
    n = len(h)
    ph = np.full(n, np.nan)
    pl = np.full(n, np.nan)
    pi = np.full(n, -1, dtype=np.int64)
    li = np.full(n, -1, dtype=np.int64)
    if n > 2 * k:
        hw = sliding_window_view(h, 2 * k + 1)
        lw = sliding_window_view(l, 2 * k + 1)
        is_ph = (hw[:, k] == hw.max(1)) & (hw[:, k] > hw[:, :k].max(1))
        is_pl = (lw[:, k] == lw.min(1)) & (lw[:, k] < lw[:, :k].min(1))
        for s in np.flatnonzero(is_ph):
            j = s + 2 * k                     # bar konfirmasi
            ph[j], pi[j] = h[s + k], s + k
        for s in np.flatnonzero(is_pl):
            j = s + 2 * k
            pl[j], li[j] = l[s + k], s + k
    last_ph = pd.Series(ph).ffill().to_numpy()
    last_pl = pd.Series(pl).ffill().to_numpy()
    last_pi = pd.Series(np.where(pi >= 0, pi, np.nan)).ffill().fillna(-1).to_numpy().astype(np.int64)
    last_li = pd.Series(np.where(li >= 0, li, np.nan)).ffill().fillna(-1).to_numpy().astype(np.int64)
    return (ph, pl, last_ph, last_pl, last_pi, last_li)


# ----------------------------------------------------------------------------- waktu dan level harian
def time_ctx(ts_s: np.ndarray) -> dict:
    """Konteks waktu dari epoch detik UTC (waktu BUKA bar)."""
    idx = pd.DatetimeIndex(pd.to_datetime(ts_s, unit="s"))
    ny = idx.tz_localize("UTC").tz_convert("America/New_York")
    ldn = idx.tz_localize("UTC").tz_convert("Europe/London")

    def code(t):
        return t.year.to_numpy().astype(np.int64) * 10000 + t.month.to_numpy().astype(np.int64) * 100 + t.day.to_numpy().astype(np.int64)

    ny_min = (ny.hour.to_numpy() * 60 + ny.minute.to_numpy()).astype(np.int64)
    ldn_min = (ldn.hour.to_numpy() * 60 + ldn.minute.to_numpy()).astype(np.int64)
    # hari trading FX: mulai 17:00 NY -> geser +7 jam agar berganti di tengah malam
    td = code(ny + pd.Timedelta(hours=7))
    return dict(ny_min=ny_min, ny_day=code(ny), ldn_min=ldn_min, ldn_day=code(ldn), tday=td,
                utc_hour=idx.hour.to_numpy().astype(np.int64), dow=idx.dayofweek.to_numpy().astype(np.int64))


def prev_day_levels(T: dict, h, l, c):
    """High, low, close hari trading SEBELUMNYA pada tiap bar."""
    df = pd.DataFrame({"d": T["tday"], "h": h, "l": l, "c": c})
    g = df.groupby("d", sort=True).agg(h=("h", "max"), l=("l", "min"), c=("c", "last"))
    p = g.shift(1)
    m = p.reindex(T["tday"])
    return m["h"].to_numpy(float), m["l"].to_numpy(float), m["c"].to_numpy(float)


def session_range(day, minute, start_min, end_min, h, l):
    """High/low rentang [start_min, end_min) pada hari yang sama, hanya terlihat SETELAH rentang selesai (minute >= end_min)."""
    mask = (minute >= start_min) & (minute < end_min)
    df = pd.DataFrame({"d": day[mask], "h": h[mask], "l": l[mask]})
    g = df.groupby("d").agg(h=("h", "max"), l=("l", "min"))
    m = g.reindex(day)
    hi, lo = m["h"].to_numpy(float), m["l"].to_numpy(float)
    after = minute >= end_min
    return np.where(after, hi, np.nan), np.where(after, lo, np.nan)


def vwap_tday(T, h, l, c, v):
    tp = (h + l + c) / 3.0
    df = pd.DataFrame({"d": T["tday"], "pv": tp * np.maximum(v, 1.0), "v": np.maximum(v, 1.0)})
    cs = df.groupby("d")[["pv", "v"]].cumsum()
    return (cs["pv"] / cs["v"]).to_numpy()


# ----------------------------------------------------------------------------- loop berkeadaan
def ut_bot(c, atr, k):
    n = len(c)
    trail = np.zeros(n)
    cl, a = c.tolist(), atr.tolist()
    t = cl[0]
    for i in range(1, n):
        loss = k * a[i]
        x, px = cl[i], cl[i - 1]
        if x > t and px > t:
            t = max(t, x - loss)
        elif x < t and px < t:
            t = min(t, x + loss)
        else:
            t = x - loss if x > t else x + loss
        trail[i] = t
    trail[0] = cl[0]
    return xup(c, trail), xdn(c, trail)


def chandelier(h, l, c, n=22, m=3.0):
    a = atr_rma(h, l, c, n)
    lstop = (IT.rmax(h, n) - m * a).tolist()
    sstop = (IT.rmin(l, n) + m * a).tolist()
    cl = c.tolist()
    size = len(cl)
    d = np.ones(size, dtype=np.int8)
    ls, ss, cur = float("-inf"), float("inf"), 1
    for i in range(size):
        a_l, a_s = lstop[i], sstop[i]
        if a_l != a_l:
            d[i] = cur
            continue
        pls, pss = ls, ss
        ls = max(a_l, ls) if i and cl[i - 1] > ls else a_l
        ss = min(a_s, ss) if i and cl[i - 1] < ss else a_s
        if cl[i] > pss:
            cur = 1
        elif cl[i] < pls:
            cur = -1
        d[i] = cur
    return (d == 1) & (prev(d.astype(float)) == -1), (d == -1) & (prev(d.astype(float)) == 1)


def kama(c, n=10, fast=2, slow=30):
    diff = np.abs(np.diff(c, prepend=c[0]))
    change = np.abs(c - prev(c.astype(float), n))
    vol = rsum(diff, n)
    er = np.where(vol > 0, change / np.where(vol > 0, vol, 1.0), 0.0)
    sc = (er * (2.0 / (fast + 1) - 2.0 / (slow + 1)) + 2.0 / (slow + 1)) ** 2
    out = np.empty(len(c))
    k = c[0]
    scl, cl = np.nan_to_num(sc).tolist(), c.tolist()
    for i in range(len(cl)):
        k += scl[i] * (cl[i] - k)
        out[i] = k
    return out


def qqe(c, n=14, sf=5, factor=4.236):
    rsi = IT.rsi_calc(c, n)
    rs = IT.ema(rsi, sf)
    atr_rsi = np.abs(rs - np.r_[rs[0], rs[:-1]])
    w = 2 * n - 1
    dar = IT.ema(IT.ema(atr_rsi, w), w) * factor
    size = len(c)
    line = np.zeros(size)
    rsl, d = rs.tolist(), dar.tolist()
    lb = sb = 0.0
    trend = 1
    for i in range(1, size):
        newl, news = rsl[i] - d[i], rsl[i] + d[i]
        plb, psb = lb, sb
        lb = max(plb, newl) if rsl[i - 1] > plb and rsl[i] > plb else newl
        sb = min(psb, news) if rsl[i - 1] < psb and rsl[i] < psb else news
        if rsl[i] > psb and rsl[i - 1] <= psb:
            trend = 1
        elif rsl[i] < plb and rsl[i - 1] >= plb:
            trend = -1
        line[i] = lb if trend == 1 else sb
    return xup(rs, line) & (rs > 50), xdn(rs, line) & (rs < 50)


def lorentzian(features: np.ndarray, c: np.ndarray, neighbors=8, lookback=2000, step=4, horizon=4):
    """Klasifikasi Lorentzian (KNN, jarak log(1+|x-y|)) seperti indikator populer jdehorty: label = arah close `horizon` bar ke depan,
    hanya dari tetangga yang labelnya sudah diketahui (indeks <= bar - horizon)."""
    n = len(c)
    lab = np.zeros(n)
    lab[:-horizon] = np.sign(c[horizon:] - c[:-horizon])
    F = np.nan_to_num(features)
    vote = np.zeros(n)
    for k in range(lookback // 4, n):
        hi = k - horizon
        lo = max(0, k - lookback)
        lo += (-lo) % step
        if hi - lo < neighbors * step:
            continue
        cand = np.arange(lo, hi + 1, step)
        d = np.log1p(np.abs(F[cand] - F[k])).sum(1)
        nb = cand[np.argpartition(d, neighbors)[:neighbors]]
        vote[k] = lab[nb].sum()
    state = np.where(vote > 0, 1.0, np.where(vote < 0, -1.0, np.nan))
    state = pd.Series(state).ffill().fillna(0.0).to_numpy()
    return (state == 1) & (prev(state) == -1), (state == -1) & (prev(state) == 1)


def fvg_retest(o, h, l, c, atr, max_age=20, min_gap=0.1, sweep_hi=None, sweep_lo=None, window=None):
    """Fair Value Gap: celah 3 candle; sinyal saat harga kembali ke celah dan close tetap di luar sisi jauh. Opsi Silver Bullet:
    sweep_hi/sweep_lo (ada sapuan likuiditas baru-baru ini) dan window (hanya di jendela waktu)."""
    n = len(c)
    buy = np.zeros(n, bool)
    sell = np.zeros(n, bool)
    H, L, C, A = h.tolist(), l.tolist(), c.tolist(), atr.tolist()
    bulls: list = []
    bears: list = []
    for i in range(2, n):
        keep = []
        for top, bot, born in bulls:
            if i - born > max_age:
                continue
            if L[i] <= top:
                if C[i] > bot and (window is None or window[i]):
                    buy[i] = True
                continue
            keep.append((top, bot, born))
        bulls = keep
        keep = []
        for top, bot, born in bears:
            if i - born > max_age:
                continue
            if H[i] >= bot:
                if C[i] < top and (window is None or window[i]):
                    sell[i] = True
                continue
            keep.append((top, bot, born))
        bears = keep
        a = A[i]
        if a > 0:
            if L[i] - H[i - 2] > min_gap * a and (sweep_lo is None or sweep_lo[i]) and (window is None or window[i]):
                bulls.append((L[i], H[i - 2], i))
            if L[i - 2] - H[i] > min_gap * a and (sweep_hi is None or sweep_hi[i]) and (window is None or window[i]):
                bears.append((L[i - 2], H[i], i))
    return buy, sell


def order_block(o, h, l, c, atr, impulse=1.5, max_age=50):
    n = len(c)
    buy = np.zeros(n, bool)
    sell = np.zeros(n, bool)
    O, H, L, C, A = o.tolist(), h.tolist(), l.tolist(), c.tolist(), atr.tolist()
    bull: list = []
    bear: list = []
    for i in range(11, n):
        keep = []
        for lo, hi, born in bull:
            if i - born > max_age:
                continue
            if L[i] <= hi:
                if C[i] >= lo:
                    buy[i] = True
                continue
            keep.append((lo, hi, born))
        bull = keep
        keep = []
        for lo, hi, born in bear:
            if i - born > max_age:
                continue
            if H[i] >= lo:
                if C[i] <= hi:
                    sell[i] = True
                continue
            keep.append((lo, hi, born))
        bear = keep
        a = A[i]
        if not a > 0:
            continue
        if C[i] - O[i] > impulse * a and C[i] > max(H[i - 10:i]):
            for m in range(i - 1, i - 6, -1):
                if C[m] < O[m]:
                    bull.append((L[m], H[m], i))
                    break
        elif O[i] - C[i] > impulse * a and C[i] < min(L[i - 10:i]):
            for m in range(i - 1, i - 6, -1):
                if C[m] > O[m]:
                    bear.append((L[m], H[m], i))
                    break
    return buy, sell


def rsi_divergence(h, l, rsi, k=5, min_diff=2.0):
    ph, pl, *_ = pivots(h, l, k)
    n = len(h)
    buy = np.zeros(n, bool)
    sell = np.zeros(n, bool)
    last_lo = None
    for j in np.flatnonzero(~np.isnan(pl)):
        p = j - k
        if last_lo is not None and l[p] < l[last_lo] and rsi[p] > rsi[last_lo] + min_diff:
            buy[j] = True
        last_lo = p
    last_hi = None
    for j in np.flatnonzero(~np.isnan(ph)):
        p = j - k
        if last_hi is not None and h[p] > h[last_hi] and rsi[p] < rsi[last_hi] - min_diff:
            sell[j] = True
        last_hi = p
    return buy, sell


def bos_choch(h, l, c, k=5):
    """BOS: close menembus pivot swing terkonfirmasi terakhir. CHoCH: BOS yang berlawanan dengan BOS sebelumnya."""
    _, _, last_ph, last_pl, pi, li = pivots(h, l, k)
    up = (c > last_ph) & (prev(c) <= prev(last_ph))
    dn = (c < last_pl) & (prev(c) >= prev(last_pl))
    n = len(c)
    ch_b = np.zeros(n, bool)
    ch_s = np.zeros(n, bool)
    last = 0
    for i in np.flatnonzero(up | dn):
        d = 1 if up[i] else -1
        if last and d != last:
            (ch_b if d > 0 else ch_s)[i] = True
        last = d
    sweep_s = (h > last_ph) & (c < last_ph)
    sweep_b = (l < last_pl) & (c > last_pl)
    return (up, dn), (ch_b, ch_s), (first_of(sweep_b), first_of(sweep_s))


def judas(T, o, h, l, c):
    """ICT Judas swing: sapuan high/low rentang Asia (20:00-00:00 NY) pada jendela London (02:00-05:00 NY), lalu close kembali melewati
    open tengah malam NY -> arah berlawanan dengan sapuan. Satu kali per hari per arah."""
    n = len(c)
    buy = np.zeros(n, bool)
    sell = np.zeros(n, bool)
    day, mn = T["ny_day"], T["ny_min"]
    O, H, L, C = o.tolist(), h.tolist(), l.tolist(), c.tolist()
    ahi = alo = None
    mid_open = None
    cur_day = None
    pend_hi = pend_lo = -1e18
    swept_up = swept_dn = done_s = done_b = False
    for i in range(n):
        d, m = int(day[i]), int(mn[i])
        if d != cur_day:
            cur_day = d
            ahi, alo = (pend_hi if pend_hi > -1e17 else None), (-pend_lo if pend_lo > -1e17 else None)
            pend_hi = pend_lo = -1e18
            mid_open = O[i] if m < 30 else None
            swept_up = swept_dn = done_s = done_b = False
        if m >= 1200:                                   # 20:00 NY ke atas: kumpulkan rentang Asia untuk hari berikutnya
            pend_hi = max(pend_hi, H[i])
            pend_lo = max(pend_lo, -L[i])
        if ahi is None or mid_open is None or not (120 <= m < 300):
            continue
        swept_up |= H[i] > ahi
        swept_dn |= L[i] < alo
        if swept_up and not done_s and C[i] < mid_open:
            sell[i], done_s = True, True
        if swept_dn and not done_b and C[i] > mid_open:
            buy[i], done_b = True, True
    return buy, sell


def range_break(day, minute, hi, lo, c, start_min, end_min):
    """Ikut tembusan pertama (per arah, per hari) setelah rentang selesai sampai end_min; dan versi fade: close kembali ke dalam."""
    n = len(c)
    fb, fs, vb, vs = (np.zeros(n, bool) for _ in range(4))
    C, HI, LO = c.tolist(), hi.tolist(), lo.tolist()
    cur = None
    done_up = done_dn = out_up = out_dn = False
    for i in range(n):
        d, m = int(day[i]), int(minute[i])
        if d != cur:
            cur = d
            done_up = done_dn = out_up = out_dn = False
        if not (start_min <= m < end_min) or HI[i] != HI[i]:
            continue
        if C[i] > HI[i]:
            if not done_up:
                fb[i], done_up = True, True
            out_up = True
        elif C[i] < LO[i]:
            if not done_dn:
                fs[i], done_dn = True, True
            out_dn = True
        else:
            if out_up:
                vs[i], out_up = True, False
            if out_dn:
                vb[i], out_dn = True, False
    return (fb, fs), (vb, vs)


# ----------------------------------------------------------------------------- semua sinyal
def fib_zone(o, h, l, c, k=5, lo_f=0.5, hi_f=0.618):
    """Retracement Fibonacci 50-61.8% dari swing terakhir (pivot k), masuk saat candle searah swing menutup kembali di atas zona."""
    _, _, ph, pl, pi, li = pivots(h, l, k)
    rng = ph - pl
    up_swing = (pi > li) & (rng > 0)
    dn_swing = (li > pi) & (rng > 0)
    buy = up_swing & (l <= ph - lo_f * rng) & (c > ph - hi_f * rng) & (c > o) & (l > pl)
    sell = dn_swing & (h >= pl + lo_f * rng) & (c < pl + hi_f * rng) & (c < o) & (h < ph)
    return first_of(buy), first_of(sell)


def retest_break(h, l, c, n=20, wait=10):
    """Tembus high/low n bar, lalu dalam `wait` bar harga menguji ulang level itu dan menutup kembali di sisi tembusan."""
    lvl_h = prev(IT.rmax(h, n))
    lvl_l = prev(IT.rmin(l, n))
    size = len(c)
    buy = np.zeros(size, bool)
    sell = np.zeros(size, bool)
    H, L, C = h.tolist(), l.tolist(), c.tolist()
    LH, LL = lvl_h.tolist(), lvl_l.tolist()
    up = dn = None                      # (level, bar tembus)
    for i in range(size):
        if up is not None:
            lv, born = up
            if i - born > wait or C[i] < lv - (H[i] - L[i]):
                up = None
            elif L[i] <= lv and C[i] > lv:
                buy[i], up = True, None
        if dn is not None:
            lv, born = dn
            if i - born > wait or C[i] > lv + (H[i] - L[i]):
                dn = None
            elif H[i] >= lv and C[i] < lv:
                sell[i], dn = True, None
        if up is None and C[i] > LH[i]:
            up = (LH[i], i)
        if dn is None and C[i] < LL[i]:
            dn = (LL[i], i)
    return buy, sell


def nw_estimate(c, h=8.0, window=50, rq_alpha: float | None = None):
    """Estimasi kernel Nadaraya-Watson KAUSAL (hanya bar <= i). rq_alpha = kernel rational-quadratic (jdehorty), None = Gaussian."""
    i = np.arange(window, dtype=float)
    w = (1.0 + i ** 2 / (2.0 * rq_alpha * h ** 2)) ** (-rq_alpha) if rq_alpha else np.exp(-i ** 2 / (2.0 * h ** 2))
    num = np.convolve(c, w, "full")[: len(c)]
    den = np.convolve(np.ones_like(c), w, "full")[: len(c)]
    return num / den


def range_filter(c, per=100, mult=3.0):
    """Range Filter (guikroth/DonovanWall) untuk scalping: sinyal saat filter berbalik arah dan harga searah."""
    d = np.abs(c - np.r_[c[0], c[:-1]])
    smr = IT.ema(IT.ema(d, per), per * 2 - 1) * mult
    n = len(c)
    x, r = c.tolist(), smr.tolist()
    filt = [x[0]] * n
    for i in range(1, n):
        p = filt[i - 1]
        if x[i] > p:
            filt[i] = p if x[i] - r[i] < p else x[i] - r[i]
        else:
            filt[i] = p if x[i] + r[i] > p else x[i] + r[i]
    buy = np.zeros(n, bool)
    sell = np.zeros(n, bool)
    up = dn = 0
    state = 0
    for i in range(1, n):
        if filt[i] > filt[i - 1]:
            up, dn = up + 1, 0
        elif filt[i] < filt[i - 1]:
            up, dn = 0, dn + 1
        lc = x[i] > filt[i] and up > 0
        sc = x[i] < filt[i] and dn > 0
        prev_state = state
        state = 1 if lc else -1 if sc else state
        buy[i] = lc and prev_state == -1
        sell[i] = sc and prev_state == 1
    return buy, sell


def half_trend(h, l, c, amp=2):
    """HalfTrend (everget): pembalikan tren berbasis rata-rata high/low pendek."""
    n = len(c)
    hi_p = IT.rmax(h, amp)
    lo_p = IT.rmin(l, amp)
    hma_, lma_ = IT.sma(h, amp), IT.sma(l, amp)
    H, L, C = h.tolist(), l.tolist(), c.tolist()
    trend = np.zeros(n)
    t = nxt = 0
    max_low, min_high = L[0], H[0]
    for i in range(1, n):
        if hi_p[i] != hi_p[i] or hma_[i] != hma_[i]:
            continue
        if nxt == 1:
            max_low = max(lo_p[i], max_low)
            if hma_[i] < max_low and C[i] < L[i - 1]:
                t, nxt, min_high = 1, 0, hi_p[i]
        else:
            min_high = min(hi_p[i], min_high)
            if lma_[i] > min_high and C[i] > H[i - 1]:
                t, nxt, max_low = 0, 1, lo_p[i]
        trend[i] = t
    return (trend == 0) & (prev(trend) == 1), (trend == 1) & (prev(trend) == 0)


def fisher(h, l, n=10):
    hl2 = (h + l) / 2.0
    lo, hi = IT.rmin(hl2, n), IT.rmax(hl2, n)
    raw = np.where(hi - lo > 0, (hl2 - lo) / np.where(hi - lo > 0, hi - lo, 1.0), 0.5)
    raw = np.nan_to_num(raw, nan=0.5).tolist()
    out = [0.0] * len(raw)
    val = 0.0
    for i in range(len(raw)):
        val = max(-0.999, min(0.999, 0.66 * (raw[i] - 0.5) + 0.67 * val))
        out[i] = 0.5 * np.log((1 + val) / (1 - val)) + 0.5 * (out[i - 1] if i else 0.0)
    return np.array(out)


def schaff(c, fast=23, slow=50, cycle=10):
    macd = IT.ema(c, fast) - IT.ema(c, slow)

    def stoch_smooth(x):
        lo, hi = IT.rmin(x, cycle), IT.rmax(x, cycle)
        k = np.where(hi - lo > 0, 100.0 * (x - lo) / np.where(hi - lo > 0, hi - lo, 1.0), np.nan)
        return pd.Series(k).ffill().fillna(50.0).ewm(alpha=0.5, adjust=False).mean().to_numpy()

    return stoch_smooth(stoch_smooth(macd))


def build(o, h, l, c, v, ts_s, tf_min: int, heavy: bool = True, T: dict | None = None, ny_open_min: int = 480):
    """-> (sinyal {nama: (buy, sell)}, meta {nama: (keluarga, deskripsi)}). tf_min = menit per bar sinyal.
    ny_open_min = menit NY pembukaan untuk ORB New York (480 = 08:00 FX/logam; 570 = 09:30 indeks saham AS)."""
    o, h, l, c, v = (np.asarray(x, float) for x in (o, h, l, c, v))
    n = len(c)
    T = T or time_ctx(np.asarray(ts_s, np.int64))
    S: dict = {}
    M: dict = {}

    def add(name, fam, desc, sig):
        b, s = sig
        S[name] = (np.asarray(b, bool), np.asarray(s, bool))
        M[name] = (fam, desc)

    atr = atr_rma(h, l, c, 14)
    e = {p: IT.ema(c, p) for p in (5, 9, 13, 20, 21, 26, 50, 200)}
    rsi14, rsi7, rsi2 = IT.rsi_calc(c, 14), IT.rsi_calc(c, 7), IT.rsi_calc(c, 2)
    sma20, sma50, sma200 = IT.sma(c, 20), IT.sma(c, 50), IT.sma(c, 200)
    sd20 = rstd(c, 20)
    up20, lo20 = sma20 + 2 * sd20, sma20 - 2 * sd20
    hi_n = {p: IT.rmax(h, p) for p in (9, 10, 14, 20, 22, 26, 52, 55)}
    lo_n = {p: IT.rmin(l, p) for p in (9, 10, 14, 20, 22, 26, 52, 55)}

    # ---- tren
    for f, s in ((5, 13), (9, 21), (20, 50), (50, 200)):
        add(f"EMA_{f}_{s}", "tren", f"EMA{f} memotong EMA{s}", (xup(e[f], e[s]), xdn(e[f], e[s])))
    bull, bear = (c > o) & (c > e[9]), (c < o) & (c < e[9])
    tu = pd.Series((l <= e[20]).astype(int)).rolling(3).max().to_numpy() > 0
    td = pd.Series((h >= e[20]).astype(int)).rolling(3).max().to_numpy() > 0
    add("PULLBACK_EMA20", "tren", "sentuh EMA20 (3 bar) + candle konfirmasi (dasar aturan bot)", (tu & bull, td & bear))
    for a_, b_, sg in ((12, 26, 9), (5, 35, 5)):
        m = IT.ema(c, a_) - IT.ema(c, b_)
        hist = m - IT.ema(m, sg)
        add(f"MACD_HIST_{a_}_{b_}", "tren", f"histogram MACD {a_}-{b_}-{sg} memotong nol", (xup(hist, 0), xdn(hist, 0)))
    m = IT.ema(c, 12) - e[26]
    sig = IT.ema(m, 9)
    add("MACD_SINYAL_NOL", "tren", "MACD memotong garis sinyal di sisi nol yang sesuai", (xup(m, sig) & (m < 0), xdn(m, sig) & (m > 0)))
    for p, mult in ((10, 2.0), (10, 3.0), (7, 1.5)):
        d = IT.supertrend_dir(h, l, c, p, mult).astype(float)
        add(f"SUPERTREND_{p}_{mult:g}", "tren", f"Supertrend {p}x{mult:g} berbalik", ((d == 1) & (prev(d) == -1), (d == -1) & (prev(d) == 1)))
    for a0, amax in ((0.02, 0.2), (0.01, 0.1)):
        d = IT.psar_dir(h, l, a0, amax).astype(float)
        add(f"SAR_{a0:g}", "tren", f"Parabolic SAR {a0}/{amax} berbalik", ((d == 1) & (prev(d) == -1), (d == -1) & (prev(d) == 1)))
    for p in (16, 55):
        hm = wma(2 * wma(c, p // 2) - wma(c, p), int(np.sqrt(p)))
        sl_ = np.sign(hm - prev(hm))
        add(f"HMA_{p}", "tren", f"Hull MA {p} berbalik arah", ((sl_ > 0) & (prev(sl_) < 0), (sl_ < 0) & (prev(sl_) > 0)))
    km = kama(c)
    add("KAMA_10", "tren", "close memotong KAMA(10,2,30)", (xup(c, km), xdn(c, km)))
    pdi, mdi, adx = IT.adx_di(h, l, c, 14)
    for thr in (20, 25):
        add(f"ADX_DI_{thr}", "tren", f"+DI/-DI memotong dengan ADX>={thr}", (xup(pdi, mdi) & (adx >= thr), xdn(pdi, mdi) & (adx >= thr)))
    ten = (hi_n[9] + lo_n[9]) / 2.0
    kij = (hi_n[26] + lo_n[26]) / 2.0
    spa = prev((ten + kij) / 2.0, 26)
    spb = prev((hi_n[52] + lo_n[52]) / 2.0, 26)
    top, bot = np.fmax(spa, spb), np.fmin(spa, spb)
    add("ICHIMOKU_TK", "tren", "Tenkan memotong Kijun searah awan", (xup(ten, kij) & (c > top), xdn(ten, kij) & (c < bot)))
    add("ICHIMOKU_KUMO", "tren", "close menembus awan", (xup(c, top), xdn(c, bot)))
    hac = (o + h + l + c) / 4.0
    hao = pd.Series(hac).shift(1).ewm(alpha=0.5, adjust=False).mean().to_numpy()
    green, red = hac > hao, hac < hao
    add("HEIKIN_ASHI", "tren", "Heikin Ashi ganti warna setelah >= 2 candle berlawanan",
        (green & prev(red) & prev(red, 2), red & prev(green) & prev(green, 2)))
    for k_, p in ((1.0, 10), (2.0, 10), (3.0, 14)):
        add(f"UTBOT_{k_:g}_{p}", "populer", f"UT Bot Alerts (ATR trailing {k_:g}x{p})", ut_bot(c, atr_rma(h, l, c, p), k_))
    for p in (10, 20):
        smh, sml = IT.sma(h, p), IT.sma(l, p)
        st = np.where(c > smh, 1.0, np.where(c < sml, -1.0, np.nan))
        st = pd.Series(st).ffill().fillna(0).to_numpy()
        add(f"SSL_{p}", "populer", f"SSL Channel {p}", ((st == 1) & (prev(st) == -1), (st == -1) & (prev(st) == 1)))
    x = np.arange(n, dtype=float)
    for p in (20, 50):
        sx = p * (p - 1) / 2.0
        sxx = (p - 1) * p * (2 * p - 1) / 6.0
        sy = rsum(c, p)
        sxy = rsum(x * c, p) - (x - p + 1) * sy
        slope = (p * sxy - sx * sy) / (p * sxx - sx * sx)
        add(f"LINREG_{p}", "tren", f"kemiringan regresi linear {p} berganti tanda", (xup(slope, 0), xdn(slope, 0)))
    for p in (10, 20, 55):
        dh, dl = prev(hi_n[p]), prev(lo_n[p])
        add(f"DONCHIAN_{p}", "breakout", f"close menembus high/low {p} bar", (first_of(c > dh), first_of(c < dl)))
    atr10 = atr_rma(h, l, c, 10)
    kc_up, kc_lo = e[20] + 2 * atr10, e[20] - 2 * atr10
    add("KELTNER_BREAK", "breakout", "close keluar Keltner 20/2", (first_of(c > kc_up), first_of(c < kc_lo)))
    add("KELTNER_FADE", "pembalikan", "close kembali ke dalam Keltner 20/2", ((prev(c) < prev(kc_lo)) & (c >= kc_lo), (prev(c) > prev(kc_up)) & (c <= kc_up)))
    for p in (10, 20):
        roc = c - prev(c, p)
        add(f"ROC_{p}", "tren", f"momentum {p} bar memotong nol", (xup(roc, 0), xdn(roc, 0)))
    add("CHANDELIER_22_3", "tren", "Chandelier Exit berbalik", chandelier(h, l, c))
    vmp = np.abs(h - prev(l))
    vmm = np.abs(l - prev(h))
    tr = IT.true_range(h, l, c)
    vip = rsum(vmp, 14) / rsum(tr, 14)
    vim = rsum(vmm, 14) / rsum(tr, 14)
    add("VORTEX_14", "tren", "Vortex VI+ memotong VI-", (xup(vip, vim), xdn(vip, vim)))
    if n > 30:
        hw = sliding_window_view(h, 26)
        lw = sliding_window_view(l, 26)
        aup = np.full(n, np.nan)
        adn = np.full(n, np.nan)
        aup[25:] = 100.0 * hw.argmax(1) / 25.0
        adn[25:] = 100.0 * lw.argmin(1) / 25.0
        add("AROON_25", "tren", "Aroon Up memotong Aroon Down", (xup(aup, adn), xdn(aup, adn)))

    # ---- pembalikan / oscillator
    add("RSI14_30_70", "pembalikan", "RSI14 kembali dari <30 / >70", (xup(rsi14, 30), xdn(rsi14, 70)))
    add("RSI14_20_80", "pembalikan", "RSI14 kembali dari <20 / >80", (xup(rsi14, 20), xdn(rsi14, 80)))
    add("RSI7_20_80", "pembalikan", "RSI7 kembali dari <20 / >80", (xup(rsi7, 20), xdn(rsi7, 80)))
    add("RSI2_CONNORS", "pembalikan", "RSI2<5 di atas SMA200 (beli) / >95 di bawah (jual)",
        (first_of((rsi2 < 5) & (c > sma200)), first_of((rsi2 > 95) & (c < sma200))))
    add("RSI2_10_90", "pembalikan", "RSI2 <10 / >90", (first_of(rsi2 < 10), first_of(rsi2 > 90)))
    streak = np.zeros(n)
    cl = c.tolist()
    s_ = 0
    for i in range(1, n):
        if cl[i] > cl[i - 1]:
            s_ = s_ + 1 if s_ > 0 else 1
        elif cl[i] < cl[i - 1]:
            s_ = s_ - 1 if s_ < 0 else -1
        else:
            s_ = 0
        streak[i] = s_
    ret1 = c - prev(c)
    prank = np.full(n, np.nan)
    if n > 101:
        w = sliding_window_view(np.nan_to_num(ret1), 101)
        prank[100:] = 100.0 * (w[:, :100] < w[:, 100:101]).mean(1)
    crsi = (IT.rsi_calc(c, 3) + IT.rsi_calc(streak, 2) + prank) / 3.0
    add("CONNORS_RSI", "pembalikan", "Connors RSI <10 / >90", (first_of(crsi < 10), first_of(crsi > 90)))
    for p, z in ((14, 3), (5, 3)):
        lo_, hi_ = IT.rmin(l, p), IT.rmax(h, p)
        raw = 100.0 * (c - lo_) / np.where(hi_ - lo_ > 0, hi_ - lo_, np.nan)
        kk = IT.sma(raw, z)
        dd = IT.sma(kk, 3)
        add(f"STOCH_{p}", "pembalikan", f"Stochastic {p} silang di zona 20/80", (xup(kk, dd) & (prev(kk) < 20), xdn(kk, dd) & (prev(kk) > 80)))
    lr, hr = IT.rmin(rsi14, 14), IT.rmax(rsi14, 14)
    srsi = 100.0 * (rsi14 - lr) / np.where(hr - lr > 0, hr - lr, np.nan)
    sk = IT.sma(srsi, 3)
    sd_ = IT.sma(sk, 3)
    add("STOCHRSI", "pembalikan", "Stoch RSI silang di zona 20/80", (xup(sk, sd_) & (prev(sk) < 20), xdn(sk, sd_) & (prev(sk) > 80)))
    wr = -100.0 * (hi_n[14] - c) / np.where(hi_n[14] - lo_n[14] > 0, hi_n[14] - lo_n[14], np.nan)
    add("WILLIAMS_R", "pembalikan", "Williams %R keluar dari zona -80/-20", (xup(wr, -80), xdn(wr, -20)))
    tp = (h + l + c) / 3.0
    tpm = IT.sma(tp, 20)
    md = np.full(n, np.nan)
    if n > 20:
        w = sliding_window_view(tp, 20)
        md[19:] = np.abs(w - w.mean(1, keepdims=True)).mean(1)
    cci = (tp - tpm) / np.where(md > 0, 0.015 * md, np.nan)
    add("CCI_100", "pembalikan", "CCI20 kembali dari +-100", (xup(cci, -100), xdn(cci, 100)))
    add("CCI_200", "pembalikan", "CCI20 kembali dari +-200", (xup(cci, -200), xdn(cci, 200)))
    for mult in (2.0, 2.5):
        u_, d_ = sma20 + mult * sd20, sma20 - mult * sd20
        add(f"BB_FADE_{mult:g}", "pembalikan", f"close kembali ke dalam Bollinger 20x{mult:g}",
            ((prev(c) < prev(d_)) & (c >= d_), (prev(c) > prev(u_)) & (c <= u_)))
    bbw = 4 * sd20 / np.where(sma20 != 0, sma20, np.nan)
    bbw_med = pd.Series(bbw).rolling(100).median().to_numpy()
    squeeze = prev(bbw) < 0.8 * prev(bbw_med)
    add("BB_SQUEEZE", "breakout", "Bollinger menyempit lalu tembus band", (squeeze & (c > up20), squeeze & (c < lo20)))
    vw = vwap_tday(T, h, l, c, v)
    z_vw = (c - vw) / np.where(atr > 0, atr, np.nan)
    for k_ in (2.0, 3.0):
        add(f"VWAP_FADE_{k_:g}", "pembalikan", f"harga kembali dari {k_:g} ATR di luar VWAP harian", (xup(z_vw, -k_), xdn(z_vw, k_)))
    add("VWAP_CROSS", "tren", "close memotong VWAP harian", (xup(c, vw), xdn(c, vw)))
    add("VWAP_PANTUL", "tren", "tren di atas/bawah VWAP, harga menyentuh VWAP lalu menutup kembali",
        (first_of((e[9] > vw) & (l <= vw) & (c > vw) & (c > o)), first_of((e[9] < vw) & (h >= vw) & (c < vw) & (c < o))))
    e8, e13 = IT.ema(c, 8), e[13]
    stack_up, stack_dn = (e8 > e13) & (e13 > e[21]), (e8 < e13) & (e13 < e[21])
    add("TIGA_EMA_PULLBACK", "populer", "EMA 8/13/21 berurutan, sentuh EMA13 lalu tutup di atas EMA8",
        (first_of(stack_up & (l <= e13) & (c > e8)), first_of(stack_dn & (h >= e13) & (c < e8))))
    add("BB_RSI", "pembalikan", "di luar Bollinger + RSI14 <30/>70, masuk saat kembali ke dalam",
        ((prev(c) < prev(lo20)) & (c >= lo20) & (prev(rsi14) < 30), (prev(c) > prev(up20)) & (c <= up20) & (prev(rsi14) > 70)))
    add("FIB_ZONA", "price action", "pullback Fibonacci 50-61.8% dari swing terakhir", fib_zone(o, h, l, c))
    add("RETEST_TEMBUS", "breakout", "tembus 20 bar lalu uji ulang level", retest_break(h, l, c))
    rng_ = h - l
    nr7 = rng_ <= IT.rmin(rng_, 7)
    add("NR7_TEMBUS", "breakout", "tembus bar tersempit dari 7 bar", (prev(nr7) & (c > prev(h)), prev(nr7) & (c < prev(l))))
    dn1, up1 = c < prev(c), c > prev(c)
    for k_ in (3, 5):
        cdn = pd.Series(dn1.astype(int)).rolling(k_).sum().to_numpy() == k_
        cup = pd.Series(up1.astype(int)).rolling(k_).sum().to_numpy() == k_
        add(f"BERUNTUN_{k_}", "pembalikan", f"{k_} close searah berturut-turut (lawan)", (first_of(cdn), first_of(cup)))
    big = np.abs(c - o) > 2.0 * atr
    add("BAR_BESAR", "pembalikan", "candle badan > 2 ATR (lawan)", (big & (c < o), big & (c > o)))
    add("RSI_DIVERGEN", "pembalikan", "divergensi RSI14 pada swing pivot 5", rsi_divergence(h, l, rsi14, 5))

    # ---- price action
    po, pc = prev(o), prev(c)
    add("ENGULFING", "price action", "candle engulfing",
        ((c > o) & (pc < po) & (c >= po) & (o <= pc), (c < o) & (pc > po) & (c <= po) & (o >= pc)))
    body, rng = np.abs(c - o), h - l
    lw_, uw_ = np.minimum(o, c) - l, h - np.maximum(o, c)
    add("PINBAR", "price action", "pin bar (ekor panjang)",
        ((rng > 0) & (lw_ >= 0.6 * rng) & (body <= 0.3 * rng) & (uw_ <= 0.15 * rng),
         (rng > 0) & (uw_ >= 0.6 * rng) & (body <= 0.3 * rng) & (lw_ <= 0.15 * rng)))
    inside = (prev(h) <= prev(h, 2)) & (prev(l) >= prev(l, 2))
    add("INSIDE_BREAK", "price action", "tembus induk setelah inside bar", (inside & (c > prev(h, 2)), inside & (c < prev(l, 2))))
    outside = (h > prev(h)) & (l < prev(l))
    add("OUTSIDE_BAR", "price action", "outside bar searah close", (outside & (c > o), outside & (c < o)))
    bb3 = (c > o) & (body > 0.5 * rng)
    ss3 = (c < o) & (body > 0.5 * rng)
    add("TIGA_PRAJURIT", "price action", "three white soldiers / black crows",
        (first_of(bb3 & prev(bb3) & prev(bb3, 2) & (c > prev(c)) & (prev(c) > prev(c, 2))),
         first_of(ss3 & prev(ss3) & prev(ss3, 2) & (c < prev(c)) & (prev(c) < prev(c, 2)))))
    small = prev(body) < 0.3 * prev(rng)
    mid2 = (prev(o, 2) + prev(c, 2)) / 2.0
    add("BINTANG_PAGI", "price action", "morning / evening star",
        ((prev(c, 2) < prev(o, 2)) & (prev(body, 2) > prev(atr, 2)) & small & (c > o) & (c > mid2),
         (prev(c, 2) > prev(o, 2)) & (prev(body, 2) > prev(atr, 2)) & small & (c < o) & (c < mid2)))
    _, _, f_ph, f_pl, *_ = pivots(h, l, 2)
    add("FRACTAL_BREAK", "breakout", "close menembus fractal Williams terakhir",
        ((c > f_ph) & (prev(c) <= prev(f_ph)), (c < f_pl) & (prev(c) >= prev(f_pl))))

    # ---- populer / TradingView
    add("QQE", "populer", "QQE (RSI14, SF5, 4.236) memotong garis ikutnya", qqe(c))
    mom_base = c - ((hi_n[20] + lo_n[20]) / 2.0 + sma20) / 2.0
    p = 20
    sx = p * (p - 1) / 2.0
    sxx = (p - 1) * p * (2 * p - 1) / 6.0
    sy = rsum(mom_base, p)
    sxy = rsum(x * np.nan_to_num(mom_base), p) - (x - p + 1) * sy
    slope = (p * sxy - sx * sy) / (p * sxx - sx * sx)
    mom = sy / p + slope * (p - 1) / 2.0
    tr_sma = IT.sma(tr, 20)
    sqz_on = (lo20 > sma20 - 1.5 * tr_sma) & (up20 < sma20 + 1.5 * tr_sma)
    release = prev(sqz_on) & ~sqz_on
    add("SQUEEZE_MOMENTUM", "populer", "Squeeze Momentum (LazyBear): lepas tekanan searah momentum", (release & (mom > 0), release & (mom < 0)))
    ap = tp
    esa = IT.ema(ap, 10)
    dwt = IT.ema(np.abs(ap - esa), 10)
    ci = (ap - esa) / np.where(dwt > 0, 0.015 * dwt, np.nan)
    wt1 = IT.ema(np.nan_to_num(ci), 21)
    wt2 = IT.sma(wt1, 4)
    add("WAVETREND", "populer", "WaveTrend silang di zona jenuh", (xup(wt1, wt2) & (wt1 < -53), xdn(wt1, wt2) & (wt1 > 53)))
    if heavy:
        def nz(a):
            return np.nan_to_num(np.clip(a, -500, 500))
        feats = np.column_stack([nz(rsi14) / 100.0, nz(wt1 - wt2) / 20.0, nz(cci) / 300.0, nz(adx) / 100.0, nz(IT.rsi_calc(c, 9)) / 100.0])
        add("LORENTZIAN", "populer", "klasifikasi Lorentzian (KNN) ala jdehorty", lorentzian(feats, c))

    # ---- indikator populer tambahan
    nw = nw_estimate(c, h=8.0, window=50)
    mae = IT.sma(np.abs(c - nw), 499) * 3.0
    add("NADARAYA_AMPLOP", "populer", "amplop Nadaraya-Watson (versi tanpa repaint): tembus bawah/atas lalu lawan",
        (xdn(c, nw - mae), xup(c, nw + mae)))
    nwk = nw_estimate(c, h=8.0, window=60, rq_alpha=8.0)
    slope_k = nwk - prev(nwk)
    add("NADARAYA_KERNEL", "populer", "kernel rational-quadratic (jdehorty) berbalik arah",
        ((slope_k > 0) & (prev(slope_k) <= 0), (slope_k < 0) & (prev(slope_k) >= 0)))
    add("RANGE_FILTER", "populer", "Range Filter 100x3 (scalping 5 menit)", range_filter(c))
    add("HALFTREND", "populer", "HalfTrend amplitudo 2", half_trend(h, l, c))
    pc_ = np.r_[c[0], c[:-1]]
    tp_ = (h + l + c) / 3.0
    mf = tp_ * v
    tp_prev = prev(tp_)
    pos_mf = rsum(np.where(tp_ > tp_prev, mf, 0.0), 14)
    neg_mf = rsum(np.where(tp_ < tp_prev, mf, 0.0), 14)
    mfi = 100.0 - 100.0 / (1.0 + pos_mf / np.where(neg_mf > 0, neg_mf, np.nan))
    add("MFI_20_80", "pembalikan", "Money Flow Index keluar dari <20 / >80", (xup(mfi, 20), xdn(mfi, 80)))
    obv = np.cumsum(np.sign(c - pc_) * v)
    obv_e = IT.ema(obv, 20)
    add("OBV_EMA20", "tren", "OBV (volume tick) memotong EMA20-nya", (xup(obv, obv_e), xdn(obv, obv_e)))
    mfm = np.where(h - l > 0, ((c - l) - (h - c)) / np.where(h - l > 0, h - l, 1.0), 0.0)
    cmf = rsum(mfm * v, 20) / np.where(rsum(v, 20) > 0, rsum(v, 20), np.nan)
    add("CMF_20", "tren", "Chaikin Money Flow memotong nol", (xup(cmf, 0), xdn(cmf, 0)))
    hl2 = (h + l) / 2.0
    ao = IT.sma(hl2, 5) - IT.sma(hl2, 34)
    add("AWESOME_NOL", "tren", "Awesome Oscillator memotong nol", (xup(ao, 0), xdn(ao, 0)))
    jaw, teeth, lips = prev(IT.rma(hl2, 13), 8), prev(IT.rma(hl2, 8), 5), prev(IT.rma(hl2, 5), 3)
    add("ALLIGATOR", "tren", "Alligator Williams mulai berurutan", (first_of((lips > teeth) & (teeth > jaw)), first_of((lips < teeth) & (teeth < jaw))))
    e3 = IT.ema(IT.ema(IT.ema(c, 15), 15), 15)
    trix = (e3 - prev(e3)) / np.where(e3 != 0, e3, np.nan) * 1e4
    trix_s = IT.ema(np.nan_to_num(trix), 9)
    add("TRIX_15", "tren", "TRIX memotong garis sinyal", (xup(trix, trix_s), xdn(trix, trix_s)))
    low_pc, high_pc = np.minimum(l, pc_), np.maximum(h, pc_)
    bp, trr = c - low_pc, high_pc - low_pc
    avg = [rsum(bp, k) / np.where(rsum(trr, k) > 0, rsum(trr, k), np.nan) for k in (7, 14, 28)]
    uo = 100.0 * (4 * avg[0] + 2 * avg[1] + avg[2]) / 7.0
    add("ULTIMATE_30_70", "pembalikan", "Ultimate Oscillator keluar dari <30 / >70", (xup(uo, 30), xdn(uo, 70)))
    fs = fisher(h, l)
    add("FISHER_10", "pembalikan", "Fisher Transform berbalik di ekstrem", ((fs > prev(fs)) & (prev(fs) <= prev(fs, 2)) & (prev(fs) < -1.5),
                                                                        (fs < prev(fs)) & (prev(fs) >= prev(fs, 2)) & (prev(fs) > 1.5)))
    stc = schaff(c)
    add("SCHAFF_STC", "pembalikan", "Schaff Trend Cycle keluar dari 25 / 75", (xup(stc, 25), xdn(stc, 75)))
    tema = {}
    for p_ in (9, 21):
        a1 = IT.ema(c, p_)
        a2 = IT.ema(a1, p_)
        tema[p_] = 3 * a1 - 3 * a2 + IT.ema(a2, p_)
    add("TEMA_9_21", "tren", "TEMA9 memotong TEMA21", (xup(tema[9], tema[21]), xdn(tema[9], tema[21])))

    # ---- SMC / ICT
    add("FVG_RETEST", "SMC/ICT", "kembali ke Fair Value Gap", fvg_retest(o, h, l, c, atr))
    add("ORDER_BLOCK", "SMC/ICT", "kembali ke order block setelah impuls", order_block(o, h, l, c, atr))
    bos, choch, sweep = bos_choch(h, l, c, 5)
    add("BOS", "SMC/ICT", "break of structure (pivot 5)", bos)
    add("CHOCH", "SMC/ICT", "change of character", choch)
    add("SAPUAN_SWING", "SMC/ICT", "sapuan likuiditas pivot lalu close kembali", sweep)
    lo_prev20, hi_prev20 = prev(lo_n[20]), prev(hi_n[20])
    add("TURTLE_SOUP", "SMC/ICT", "low/high 20 bar disapu lalu close kembali", (first_of((l < lo_prev20) & (c > lo_prev20)), first_of((h > hi_prev20) & (c < hi_prev20))))
    pdh, pdl, pdc = prev_day_levels(T, h, l, c)
    add("PDHL_SAPU", "SMC/ICT", "sapuan high/low kemarin lalu close kembali", (first_of((l < pdl) & (c > pdl)), first_of((h > pdh) & (c < pdh))))
    add("PDHL_TEMBUS", "breakout", "close menembus high/low kemarin", ((c > pdh) & (prev(c) <= prev(pdh)), (c < pdl) & (prev(c) >= prev(pdl))))
    ppv = (pdh + pdl + pdc) / 3.0
    r1, s1 = 2 * ppv - pdl, 2 * ppv - pdh
    add("PIVOT_PANTUL", "level", "pantulan pivot harian S1/R1", (first_of((l <= s1) & (c > s1) & (prev(c) > prev(s1))), first_of((h >= r1) & (c < r1) & (prev(c) < prev(r1)))))
    add("PIVOT_TEMBUS", "level", "tembus pivot harian R1/S1", ((c > r1) & (prev(c) <= prev(r1)), (c < s1) & (prev(c) >= prev(s1))))
    rg = pdh - pdl
    h3, l3, h4, l4 = pdc + rg * 1.1 / 4, pdc - rg * 1.1 / 4, pdc + rg * 1.1 / 2, pdc - rg * 1.1 / 2
    add("CAMARILLA_FADE", "level", "pantulan Camarilla L3/H3", (first_of((l <= l3) & (c > l3)), first_of((h >= h3) & (c < h3))))
    add("CAMARILLA_TEMBUS", "level", "tembus Camarilla H4/L4", ((c > h4) & (prev(c) <= prev(h4)), (c < l4) & (prev(c) >= prev(l4))))
    if tf_min <= 15:
        nym = T["ny_min"]
        window = ((nym >= 180) & (nym < 240)) | ((nym >= 600) & (nym < 660)) | ((nym >= 840) & (nym < 900))
        swept_hi = pd.Series((h > hi_prev20).astype(int)).rolling(12, min_periods=1).max().to_numpy() > 0
        swept_lo = pd.Series((l < lo_prev20).astype(int)).rolling(12, min_periods=1).max().to_numpy() > 0
        add("SILVER_BULLET", "SMC/ICT", "ICT Silver Bullet: sapuan lalu FVG di jendela 03/10/14 NY",
            fvg_retest(o, h, l, c, atr, max_age=12, sweep_hi=swept_hi, sweep_lo=swept_lo, window=window))
        add("JUDAS_SWING", "SMC/ICT", "ICT Judas swing / Power of 3 di London", judas(T, o, h, l, c))
        nyd, ldd, ldm = T["ny_day"], T["ldn_day"], T["ldn_min"]
        ah, al = session_range(ldd, ldm, 0, 420, h, l)
        (fb, fs), (vb, vs) = range_break(ldd, ldm, ah, al, c, 420, 720)
        add("ASIA_TEMBUS", "sesi", "tembus rentang Asia (00-07 London) saat London", (fb, fs))
        add("ASIA_GAGAL", "sesi", "tembusan rentang Asia gagal (kembali)", (vb, vs))
        for mins in (15, 30, 60):
            if mins < tf_min:
                continue
            for label, day, mm, start in (("LDN", ldd, ldm, 480), ("NY", nyd, nym, ny_open_min)):
                rh, rl = session_range(day, mm, start, start + mins, h, l)
                (fb, fs), (vb, vs) = range_break(day, mm, rh, rl, c, start + mins, start + 360)
                add(f"ORB_{label}_{mins}", "sesi", f"tembus range pembukaan {label} {mins} menit", (fb, fs))
                add(f"ORB_{label}_{mins}_GAGAL", "sesi", f"tembusan range pembukaan {label} {mins} menit gagal", (vb, vs))
    return S, M
