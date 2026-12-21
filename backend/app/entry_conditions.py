"""Kondisi masuk: biaya masuk (spread vs ATR M5) per simbol -- BACA-SAJA.

Dipakai panel dashboard "Kondisi masuk" (GET /api/entry-conditions). Modul ini
HANYA membaca (tick, bar M1/M5, config, catatan bot); tidak pernah mengirim atau
menutup order, tidak mengubah config/DB/aturan bot, dan tidak memanggil
ExecutionEngine. Yang diukur adalah BIAYA masuk, bukan arah harga:
"lolos gerbang biaya" tidak berarti ada sinyal beli/jual.

Gerbang biaya meniru bot persis (lihat quick_scalp.py dan risk.py):
- target = tp_atr_mult x ATR14 M5 (bar tertutup) harus >= kelipatan x spread
  (5x di sesi pasar, 8x di luar sesi);
- spread <= max_spread_points x max_spread_multiplier (risk.py, default 1.2);
- luar sesi: spread <= off_max_spread_fraction x max_spread_points;
- jam rollover (20:45-23:15 UTC): bot tidak masuk sama sekali.
Karena target = tp_atr_mult x ATR, syarat kelipatan sama dengan
spread/ATR <= tp_atr_mult / kelipatan (0,35 / 5 = 0,07 di sesi pasar).

Profil jam (spread dan ATR tipikal per jam, jam termurah) dihitung dari riwayat
bar M5 broker sendiri, dalam jam New York = waktu server - 7 jam (konvensi broker
"NY close", DST ikut New York). Kolom ``spread`` di riwayat M5 adalah jadwal
spread per jam, bukan spread tick nyata; spread "sekarang" selalu dari tick.
Profil dihitung di thread latar sekali tiap beberapa jam; selama belum siap panel
tetap menampilkan angka langsung.

Hasil riset: docs/analisis_pola_harga.md (hanya emas yang lolos gerbang biaya
di sebagian besar bar; FX mayor 0,1-11,5%; indeks 0% karena batas spread config).
"""
from __future__ import annotations

import logging
import math
import threading
import time
from datetime import datetime, timedelta
from typing import Any, Callable

import numpy as np
import pandas as pd

from .quick_scalp import (
    compute_features,
    in_rollover,
    params_from_config,
    session_focus,
    session_label,
    session_windows_from_config,
)
from .utils import local_offset_hours, local_tz_label, utc_hour_to_local, utc_iso, utcnow

log = logging.getLogger("ototrade.entry_conditions")

SERVER_MINUS_NY_HOURS = 7        # waktu server broker = waktu New York + 7 jam
PROFILE_BARS = 25_000            # bar M5 untuk profil jam (~17 minggu)
PROFILE_TTL_SECONDS = 6 * 3600   # hitung ulang profil tiap 6 jam
PROFILE_RETRY_SECONDS = 300      # ulang bila gagal
SNAPSHOT_TTL_SECONDS = 4.0       # banyak klien dashboard berbagi satu hasil
MIN_BARS_PER_HOUR = 60           # profil jam dianggap sah bila >= 60 bar (~5 hari)
BEST_HOURS = 3                   # jumlah jam termurah yang ditampilkan
LEVEL_EDGES = (1.0, 2.0, 3.0, 5.0)  # kelipatan batas gerbang (level 1 = lolos)
MAX_NOTE = 160

def _r(value: float | None, digits: int) -> float | None:
    """Bulatkan untuk payload; None/NaN/inf menjadi None."""
    if value is None:
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return round(f, digits) if math.isfinite(f) else None


STATUS_LABELS = {
    "ok": "Lolos gerbang biaya",
    "cost_fail": "Spread terlalu lebar",
    "over_limit": "Melewati batas spread",
    "off_spread": "Luar sesi: spread terlalu lebar",
    "rollover": "Rollover (bot tidak masuk)",
    "closed": "Pasar tutup",
    "no_data": "Data belum cukup",
    "no_symbol": "Simbol tidak ditemukan",
}
# Urutan tampil: yang paling dekat dengan "bisa masuk" lebih dulu.
STATUS_ORDER = ["ok", "cost_fail", "off_spread", "over_limit", "rollover", "closed", "no_data", "no_symbol"]


# ---------------------------------------------------------------------------
# Aturan biaya (dari config yang sama dengan bot)
# ---------------------------------------------------------------------------


def cost_rules(risk_cfg: Any) -> dict[str, float]:
    """Parameter gerbang biaya, dibaca dari risk.yaml lewat fungsi milik quick_scalp."""
    p = params_from_config(risk_cfg)
    try:
        limit_mult = float(risk_cfg.get("max_spread_multiplier", 1.2)) if risk_cfg is not None else 1.2
    except (TypeError, ValueError, AttributeError):
        limit_mult = 1.2
    tp = float(p["tp_atr_mult"])
    in_mult = float(p["min_tp_spread_multiple"])
    off_mult = float(p["off_min_tp_spread_multiple"])
    return {
        "tp_atr_mult": tp,
        "sl_atr_mult": float(p["sl_atr_mult"]),
        "min_tp_spread_multiple": in_mult,
        "off_min_tp_spread_multiple": off_mult,
        "spread_limit_multiplier": limit_mult,
        "off_max_spread_fraction": float(p["off_max_spread_fraction"]),
        "max_ratio_in": tp / in_mult if in_mult > 0 else 0.0,
        "max_ratio_off": tp / off_mult if off_mult > 0 else 0.0,
        "rollover_start_utc_hour": float(p["rollover_start_utc_hour"]),
        "rollover_end_utc_hour": float(p["rollover_end_utc_hour"]),
    }


def cost_gate(
    *,
    mode: str,
    spread_price: float,
    atr_price: float,
    point: float,
    max_spread_points: float,
    rules: dict[str, float],
) -> dict[str, Any]:
    """Gerbang biaya yang sama dengan bot untuk satu simbol pada satu saat.

    ``mode`` "in" (sesi pasar simbol buka) atau "off" (luar sesi). ``fails``
    memuat SEMUA aturan yang dilanggar (urutan prioritas tampil: over_limit,
    off_spread, cost_fail); ``ok`` bila tidak ada.
    """
    spread_price = max(0.0, float(spread_price or 0.0))
    atr_price = float(atr_price or 0.0)
    point = float(point or 0.0)
    max_pts = float(max_spread_points or 0.0)
    off = mode == "off"
    min_mult = float(rules["off_min_tp_spread_multiple"] if off else rules["min_tp_spread_multiple"])
    tp_price = float(rules["tp_atr_mult"]) * atr_price
    inf = float("inf")
    cost_limit = tp_price / min_mult if min_mult > 0 else inf
    have_limit = max_pts > 0 and point > 0
    sym_limit = max_pts * float(rules["spread_limit_multiplier"]) * point if have_limit else inf
    off_limit = float(rules["off_max_spread_fraction"]) * max_pts * point if (off and have_limit) else inf

    fails: list[str] = []
    if have_limit and spread_price > sym_limit:
        fails.append("over_limit")
    if off and have_limit and spread_price > off_limit:
        fails.append("off_spread")
    if spread_price > 0 and tp_price < min_mult * spread_price:
        fails.append("cost_fail")

    limit_price = min(cost_limit, sym_limit, off_limit)
    limit_points = (limit_price / point) if (point > 0 and math.isfinite(limit_price)) else None
    spread_points = (spread_price / point) if point > 0 else None
    return {
        "ok": not fails,
        "fails": fails,
        "ratio": (spread_price / atr_price) if atr_price > 0 else None,
        "tp_price": tp_price,
        "tp_points": (tp_price / point) if point > 0 else None,
        "spread_pct_of_tp": (spread_price / tp_price * 100.0) if tp_price > 0 else None,
        "required_mult": min_mult,
        "limit_points": limit_points,
        "symbol_limit_points": (sym_limit / point) if (have_limit and point > 0) else None,
        "margin_points": (limit_points - spread_points) if (limit_points is not None and spread_points is not None) else None,
    }


def cost_level(ratio: float | None, gate_ratio: float | None) -> int | None:
    """1 = di bawah/sama dengan batas gerbang (lolos), 2 = <=2x, 3 = <=3x, 4 = <=5x, 5 = >5x."""
    try:
        if ratio is None or gate_ratio is None:
            return None
        r, g = float(ratio), float(gate_ratio)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(r) and math.isfinite(g)) or g <= 0 or r < 0:
        return None
    x = r / g
    for level, edge in enumerate(LEVEL_EDGES, start=1):
        if x <= edge:
            return level
    return len(LEVEL_EDGES) + 1


# ---------------------------------------------------------------------------
# Profil jam dari riwayat M5
# ---------------------------------------------------------------------------


def hour_profile(
    df: pd.DataFrame | None,
    *,
    point: float,
    max_spread_points: float,
    rules: dict[str, float],
    server_minus_ny_hours: float = SERVER_MINUS_NY_HOURS,
) -> dict[str, Any] | None:
    """Spread dan ATR M5 tipikal per jam New York dari riwayat bar M5.

    Butuh kolom high/low/close/spread dan ``server_time`` (jam dinding server,
    diberi label UTC; dibuat MT5Client.rates). Bar yang masih berjalan dibuang,
    begitu pula Sabtu/Minggu waktu New York (bar pembukaan pekan yang tipis).
    ATR14 dihitung sama dengan quick_scalp (rata-rata true range 14 bar).
    """
    if df is None or len(df) < 100 or not point or point <= 0 or "server_time" not in df.columns:
        return None
    d = df.iloc[:-1]
    high = d["high"].astype(float)
    low = d["low"].astype(float)
    close = d["close"].astype(float)
    prev = close.shift()
    tr = pd.concat([high - low, (high - prev).abs(), (low - prev).abs()], axis=1).max(axis=1)
    atr_pts = (tr.rolling(14).mean() / float(point)).to_numpy(dtype=float, copy=True)
    spread = d["spread"].astype(float).to_numpy(dtype=float, copy=True)
    spread = np.where(spread > 0, spread, np.nan)  # 0 = spread tidak diketahui
    ny = pd.DatetimeIndex(d["server_time"]) - pd.Timedelta(hours=float(server_minus_ny_hours))
    hour = np.asarray(ny.hour)
    dow = np.asarray(ny.dayofweek)
    valid = (dow < 5) & np.isfinite(atr_pts) & (atr_pts > 0)
    if int(valid.sum()) < MIN_BARS_PER_HOUR:
        return None

    max_pts = float(max_spread_points or 0.0)
    limit_pts = max_pts * float(rules["spread_limit_multiplier"]) if max_pts > 0 else float("inf")
    tp_pts = float(rules["tp_atr_mult"]) * atr_pts
    with np.errstate(invalid="ignore"):
        gate = (tp_pts >= float(rules["min_tp_spread_multiple"]) * spread) & (spread <= limit_pts)
    frame = pd.DataFrame(
        {
            "h": hour[valid],
            "atr": atr_pts[valid],
            "sp": spread[valid],
            "gate": gate[valid],
            "gv": np.isfinite(spread[valid]),
        }
    )
    hours: dict[int, dict[str, Any]] = {}
    for h, g in frame.groupby("h"):
        atr_med = float(g["atr"].median())
        sp_ok = g["sp"].dropna()
        sp_med = float(sp_ok.median()) if len(sp_ok) else None
        gv = g["gv"].to_numpy(dtype=bool)
        gate_share = float(g["gate"].to_numpy(dtype=bool)[gv].mean()) if gv.any() else None
        ratio = (sp_med / atr_med) if (sp_med is not None and atr_med > 0) else None
        hours[int(h)] = {
            "n": int(len(g)),
            "atr_pts": atr_med,
            "spread_pts": sp_med,
            "ratio": ratio,
            "gate_share": gate_share,
        }
    ny_valid = ny[valid]
    weeks = float((ny_valid.max() - ny_valid.min()).total_seconds() / (7 * 86400.0))
    return {
        "n_bars": int(valid.sum()),
        "weeks": round(weeks, 1),
        "first": utc_iso(ny_valid.min().to_pydatetime()),
        "last": utc_iso(ny_valid.max().to_pydatetime()),
        "hours": hours,
    }


# ---------------------------------------------------------------------------
# Jam lokal <-> jam New York, rollover, strip 24 jam
# ---------------------------------------------------------------------------


def local_to_ny_hour(local_hour: int, local_offset_h: float, ny_offset_h: float) -> int:
    """Jam New York yang mencakup awal jam lokal ``local_hour`` (offset terhadap UTC)."""
    minutes = int(local_hour) * 60 - round(float(local_offset_h) * 60) + round(float(ny_offset_h) * 60)
    return (minutes % 1440) // 60


def rollover_share(local_hour: int, local_offset_h: float, start_utc_h: float, end_utc_h: float) -> float:
    """Bagian (0-1) dari jam lokal ``local_hour`` yang masuk jendela rollover bot (UTC)."""
    u0 = (int(local_hour) * 60 - round(float(local_offset_h) * 60)) % 1440
    u1 = u0 + 60
    s, e = round(float(start_utc_h) * 60), round(float(end_utc_h) * 60)
    windows = [(s, e)] if s <= e else [(s, 1440), (0, e)]
    total = 0
    for w0, w1 in windows:
        for shift in (0, -1440):  # jam lokal bisa melewati tengah malam UTC
            total += max(0, min(u1 + shift, w1) - max(u0 + shift, w0))
    return min(1.0, total / 60.0)


def build_strip(
    hours: dict[int, dict[str, Any]] | None,
    *,
    local_offset_h: float,
    ny_offset_h: float,
    rules: dict[str, float],
    min_bars: int = MIN_BARS_PER_HOUR,
) -> list[dict[str, Any]]:
    """24 sel (jam lokal 0-23): state ok / rollover / nodata + angka profil + level warna."""
    cells: list[dict[str, Any]] = []
    for lh in range(24):
        share = rollover_share(lh, local_offset_h, rules["rollover_start_utc_hour"], rules["rollover_end_utc_hour"])
        nyh = local_to_ny_hour(lh, local_offset_h, ny_offset_h)
        stat = (hours or {}).get(nyh)
        cell: dict[str, Any] = {
            "h": lh,
            "ny_h": nyh,
            "state": "ok",
            "level": None,
            "ratio": None,
            "spread_pts": None,
            "atr_pts": None,
            "gate_share": None,
            "n": 0,
            "rollover_share": round(share, 2),
        }
        if stat:
            cell.update(
                ratio=_r(stat.get("ratio"), 4),
                spread_pts=_r(stat.get("spread_pts"), 2),
                atr_pts=_r(stat.get("atr_pts"), 1),
                gate_share=_r(stat.get("gate_share"), 3),
                n=int(stat.get("n") or 0),
            )
        if share >= 0.5:
            cell["state"] = "rollover"
        elif not stat or cell["n"] < min_bars or cell["ratio"] is None:
            cell["state"] = "nodata"
        else:
            cell["level"] = cost_level(cell["ratio"], rules["max_ratio_in"])
        cells.append(cell)
    return cells


def format_hour_ranges(hours: list[int]) -> str:
    """[21, 22, 23] -> '21:00–00:00'; [22, 23, 0] -> '22:00–01:00' (rentang melewati tengah malam)."""
    hs = sorted({int(h) % 24 for h in hours})
    if not hs:
        return ""
    if len(hs) == 24:
        return "00:00–24:00"
    parts = []
    for s in [h for h in hs if ((h - 1) % 24) not in hs]:
        e = s
        while ((e + 1) % 24) in hs:
            e = (e + 1) % 24
        parts.append(f"{s:02d}:00–{(e + 1) % 24:02d}:00")
    return ", ".join(parts)


def best_window(
    strip: list[dict[str, Any]], *, now_local_minutes: int, k: int = BEST_HOURS
) -> dict[str, Any] | None:
    """k jam lokal dengan spread/ATR tipikal terendah (di luar rollover dan jam tanpa data)."""
    cand = [c for c in strip if c["state"] == "ok" and c.get("ratio") is not None]
    if not cand:
        return None
    cand.sort(key=lambda c: (c["ratio"], -(c.get("gate_share") or 0.0), c["h"]))
    chosen = cand[: max(1, int(k))]
    hours = sorted(c["h"] for c in chosen)
    now_h = (int(now_local_minutes) // 60) % 24
    if now_h in hours:
        nxt = 0
    else:
        nxt = min((h * 60 - int(now_local_minutes)) % 1440 for h in hours)
    shares = [c["gate_share"] for c in chosen if c.get("gate_share") is not None]
    return {
        "hours": hours,
        "text": format_hour_ranges(hours),
        "best_ratio": chosen[0]["ratio"],
        "best_level": chosen[0]["level"],
        "gate_share_avg": _r((sum(shares) / len(shares)) if shares else None, 3),
        "next_in_minutes": int(nxt),
        "active_now": now_h in hours,
    }


# ---------------------------------------------------------------------------
# Teks status (Indonesia)
# ---------------------------------------------------------------------------


def _f(value: float | None, digits: int = 1) -> str:
    if value is None or not math.isfinite(float(value)):
        return "-"
    return f"{float(value):.{digits}f}"


def explain(
    status: str,
    *,
    gate: dict[str, Any] | None,
    rules: dict[str, float],
    mode: str,
    max_spread_points: float,
    spread_points: float | None,
    rollover_text: str,
) -> str:
    """Alasan satu baris untuk status baris simbol."""
    g = gate or {}
    mult = g.get("required_mult") or rules["min_tp_spread_multiple"]
    if status == "ok":
        text = (
            f"Spread {_f(spread_points)} <= batas gerbang {_f(g.get('limit_points'))} poin "
            f"(spread {_f(g.get('spread_pct_of_tp'), 0)}% dari target)."
        )
        if mode == "off":
            text += f" Luar sesi: syarat lebih ketat (target >= {mult:g}x spread)."
        return text
    if status == "cost_fail":
        tp_pts = g.get("tp_points")
        times = (tp_pts / spread_points) if (tp_pts and spread_points) else None
        return (
            f"Target bot ({rules['tp_atr_mult']:g}xATR) = {_f(tp_pts)} poin, hanya {_f(times)}x spread; "
            f"butuh >= {mult:g}x. Agar lolos, spread harus <= {_f(g.get('limit_points'))} poin."
        )
    if status == "over_limit":
        return (
            f"Spread {_f(spread_points)} poin > batas simbol {_f(g.get('symbol_limit_points'))} poin "
            f"({max_spread_points:g} x {rules['spread_limit_multiplier']:g})."
        )
    if status == "off_spread":
        lim = float(max_spread_points) * rules["off_max_spread_fraction"]
        return (
            f"Luar sesi: spread {_f(spread_points)} poin > {rules['off_max_spread_fraction'] * 100:.0f}% "
            f"batas simbol ({_f(lim)} poin)."
        )
    if status == "rollover":
        return f"Jam rollover broker ({rollover_text}): bot tidak membuka posisi."
    if status == "closed":
        return "Tidak ada tick segar: pasar simbol ini sedang tutup."
    if status == "no_symbol":
        return "Simbol tidak ditemukan di broker (cek alias di symbols.yaml)."
    return "Bar M1/M5 belum cukup untuk menghitung ATR."


# ---------------------------------------------------------------------------
# Pembersih JSON
# ---------------------------------------------------------------------------


def _clean(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        f = float(value)
        return f if math.isfinite(f) else None
    if isinstance(value, datetime):
        return utc_iso(value)
    return value


# ---------------------------------------------------------------------------
# Layanan (membaca orchestrator secara pasif)
# ---------------------------------------------------------------------------


class EntryConditionsService:
    """Menyusun payload panel dari ``orch`` (client, market, symbols_cfg, risk_cfg, last_pipeline).

    Hanya memanggil metode baca: resolve_symbol, symbol_spec, tick, market_open,
    rates, server_offset_seconds. Profil jam dihitung di thread latar.
    """

    def __init__(
        self,
        orch: Any,
        *,
        now_fn: Callable[[], datetime] = utcnow,
        profile_bars: int = PROFILE_BARS,
        autostart_profile: bool = True,
        pause_seconds: float = 0.05,
    ) -> None:
        self.orch = orch
        self._now = now_fn
        self._profile_bars = int(profile_bars)
        self._autostart = bool(autostart_profile)
        self._pause = float(pause_seconds)
        self._lock = threading.Lock()
        self._build_lock = threading.Lock()
        self._snap: tuple[float, dict[str, Any]] | None = None
        self._profile: dict[str, Any] | None = None
        self._state = "idle"          # idle | computing | ready | error
        self._error = ""
        self._profile_at = 0.0
        self._computed_at: str | None = None
        self._thread: threading.Thread | None = None

    # ------------------------------------------------------------ profil
    def compute_profile(self) -> None:
        """Hitung profil jam semua simbol aktif (sinkron; dijalankan thread latar)."""
        orch = self.orch
        rules = cost_rules(orch.risk_cfg)
        symbols: dict[str, Any] = {}
        errors = 0
        for symbol, cfg in orch.symbols_cfg.symbols.items():
            if not cfg.enabled:
                continue
            try:
                spec = orch.client.symbol_spec(symbol)
                point = float(getattr(spec, "point", 0) or 0)
                df = orch.client.rates(symbol, "M5", self._profile_bars)
                prof = hour_profile(
                    df, point=point, max_spread_points=float(cfg.max_spread_points), rules=rules
                )
                if prof:
                    symbols[symbol] = prof
            except Exception as exc:  # noqa: BLE001
                errors += 1
                log.warning("Profil jam %s gagal: %s", symbol, exc)
            if self._pause > 0:
                time.sleep(self._pause)
        with self._lock:
            self._profile_at = time.monotonic()
            if symbols:
                weeks = [p["weeks"] for p in symbols.values()]
                self._profile = {
                    "symbols": symbols,
                    "weeks": round(sum(weeks) / len(weeks), 1),
                    "bars": int(sum(p["n_bars"] for p in symbols.values()) / len(symbols)),
                }
                self._computed_at = utc_iso(self._now())
                self._state = "ready"
                self._error = ""
            elif self._profile is None:
                self._state = "error"
                self._error = "Riwayat M5 tidak tersedia" + (f" ({errors} simbol gagal)" if errors else "")
            else:
                self._state = "ready"  # pertahankan profil lama

    def _compute_profile_safe(self) -> None:
        try:
            self.compute_profile()
        except Exception as exc:  # noqa: BLE001
            log.exception("Profil jam gagal")
            with self._lock:
                self._profile_at = time.monotonic()
                if self._profile is None:
                    self._state = "error"
                    self._error = str(exc)[:200]

    def _maybe_start_profile(self) -> None:
        if not self._autostart:
            return
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            age = time.monotonic() - self._profile_at
            due = (
                self._state == "idle"
                or (self._state == "ready" and age > PROFILE_TTL_SECONDS)
                or (self._state == "error" and age > PROFILE_RETRY_SECONDS)
            )
            if not due:
                return
            if self._state in ("idle", "error"):
                self._state = "computing"
            self._thread = threading.Thread(
                target=self._compute_profile_safe, name="entry-profile", daemon=True
            )
            self._thread.start()

    # ------------------------------------------------------------ snapshot
    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            if self._snap and time.monotonic() - self._snap[0] < SNAPSHOT_TTL_SECONDS:
                return self._snap[1]
        with self._build_lock:
            with self._lock:
                if self._snap and time.monotonic() - self._snap[0] < SNAPSHOT_TTL_SECONDS:
                    return self._snap[1]
            self._maybe_start_profile()
            data = _clean(self._build())
            with self._lock:
                self._snap = (time.monotonic(), data)
            return data

    def _build(self) -> dict[str, Any]:
        orch = self.orch
        now = self._now()
        rules = cost_rules(orch.risk_cfg)
        params = params_from_config(orch.risk_cfg)
        windows = session_windows_from_config(orch.risk_cfg)
        try:
            server_off_h = float(orch.client.server_offset_seconds()) / 3600.0
        except Exception:  # noqa: BLE001
            server_off_h = 0.0
        ny_off_h = server_off_h - SERVER_MINUS_NY_HOURS
        local_off_h = local_offset_hours(now)
        tz = local_tz_label(local_off_h)
        now_local = now + timedelta(hours=local_off_h)  # jam dinding lokal (hanya .hour/.minute dipakai)
        now_local_min = now_local.hour * 60 + now_local.minute
        ny_now_h = local_to_ny_hour(now_local.hour, local_off_h, ny_off_h)
        rollover_text = (
            f"{utc_hour_to_local(rules['rollover_start_utc_hour'], local_off_h)}-"
            f"{utc_hour_to_local(rules['rollover_end_utc_hour'], local_off_h)} {tz}"
        )
        with self._lock:
            profile = self._profile
            state = self._state
            error = self._error
            computed_at = self._computed_at

        rows: list[dict[str, Any]] = []
        for symbol, cfg in orch.symbols_cfg.symbols.items():
            if not cfg.enabled:
                continue
            try:
                rows.append(
                    self._symbol_row(
                        symbol, cfg, now=now, rules=rules, params=params, windows=windows,
                        profile=profile, local_off_h=local_off_h, ny_off_h=ny_off_h,
                        now_local_min=now_local_min, ny_now_h=ny_now_h, rollover_text=rollover_text,
                    )
                )
            except Exception as exc:  # noqa: BLE001
                log.warning("Kondisi masuk %s gagal: %s", symbol, exc)
                rows.append(
                    {
                        "symbol": symbol, "status": "no_data", "status_label": STATUS_LABELS["no_data"],
                        "reason": f"Gagal membaca data: {str(exc)[:80]}", "market_open": False,
                        "fails": [], "flags": [], "strip": None, "best": None, "typical": None,
                    }
                )

        counts = {key: 0 for key in STATUS_ORDER}
        for row in rows:
            counts[row["status"]] = counts.get(row["status"], 0) + 1
        tradable = counts["ok"] + counts["cost_fail"] + counts["off_spread"] + counts["over_limit"] + counts["rollover"]
        return {
            "as_of": utc_iso(now),
            "local_tz": tz,
            "local_offset_hours": local_off_h,
            "now_local": f"{now_local.hour:02d}:{now_local.minute:02d}",
            "now_local_hour": now_local.hour,
            "server_offset_hours": server_off_h,
            "ny_utc_offset_hours": ny_off_h,
            "ny_hour_now": ny_now_h,
            "rollover_local": rollover_text,
            "rollover_active": bool(in_rollover(now, params)),
            "rules": {k: _r(v, 6) for k, v in rules.items()},
            "profile": {
                "state": state,
                "error": error,
                "computed_at": computed_at,
                "bars": (profile or {}).get("bars"),
                "weeks": (profile or {}).get("weeks"),
                "timeframe": "M5",
            },
            "summary": {"total": len(rows), "tradable": tradable, "counts": counts, "pass_now": counts["ok"]},
            "symbols": rows,
        }

    def _symbol_row(
        self,
        symbol: str,
        cfg: Any,
        *,
        now: datetime,
        rules: dict[str, float],
        params: dict[str, float],
        windows: dict[str, tuple[str, str]],
        profile: dict[str, Any] | None,
        local_off_h: float,
        ny_off_h: float,
        now_local_min: int,
        ny_now_h: int,
        rollover_text: str,
    ) -> dict[str, Any]:
        orch = self.orch
        client, market = orch.client, orch.market
        max_pts = float(cfg.max_spread_points)
        focus = session_focus(list(cfg.sessions or []) or None, now, windows=windows, params=params)
        mode = focus["mode"]
        row: dict[str, Any] = {
            "symbol": symbol,
            "resolved": None,
            "cluster": cfg.cluster,
            "status": "no_data",
            "mode": mode,
            "open_sessions": focus.get("open_sessions") or [],
            "session_text": session_label(focus, windows),
            "max_spread_points": max_pts,
            "market_open": False,
            "spread_points": None,
            "atr_points": None,
            "ratio": None,
            "level": None,
            "tp_points": None,
            "spread_pct_of_tp": None,
            "required_mult": None,
            "limit_points": None,
            "margin_points": None,
            "symbol_limit_points": None,
            "fails": [],
            "typical": None,
            "strip": None,
            "best": None,
            "flags": [],
            "bot_note": str((getattr(orch, "last_pipeline", None) or {}).get(symbol, ""))[:MAX_NOTE],
        }
        resolved = client.resolve_symbol(symbol)
        row["resolved"] = resolved
        gate: dict[str, Any] | None = None
        spread_points: float | None = None

        # Profil jam: strip 24 jam, jam termurah, nilai tipikal jam ini.
        prof = ((profile or {}).get("symbols") or {}).get(symbol)
        if prof:
            hours = prof["hours"]
            strip = build_strip(hours, local_offset_h=local_off_h, ny_offset_h=ny_off_h, rules=rules)
            row["strip"] = strip
            row["best"] = best_window(strip, now_local_minutes=now_local_min)
            stat = hours.get(ny_now_h)
            if stat and stat.get("ratio") is not None:
                row["typical"] = {
                    "ratio": _r(stat["ratio"], 4), "spread_points": _r(stat["spread_pts"], 2),
                    "atr_points": _r(stat["atr_pts"], 1), "gate_share": _r(stat["gate_share"], 3), "n": stat["n"],
                }
            ok_sp = [c["spread_pts"] for c in strip if c["state"] == "ok" and c.get("spread_pts")]
            if ok_sp and max_pts > 0 and min(ok_sp) > max_pts * rules["spread_limit_multiplier"]:
                row["flags"].append("limit_never_met")
                row["lowest_typical_spread_points"] = _r(min(ok_sp), 2)

        if not resolved:
            row["status"] = "no_symbol"
        else:
            spec = client.symbol_spec(symbol)
            point = float(getattr(spec, "point", 0) or 0)
            is_open = bool(client.market_open(symbol))
            row["market_open"] = is_open
            tick = client.tick(resolved) or {}
            bid, ask = float(tick.get("bid") or 0), float(tick.get("ask") or 0)
            spread_price = (ask - bid) if (ask > 0 and bid > 0) else float(getattr(spec, "spread", 0) or 0) * point
            feat = compute_features(
                market.rates(symbol, "M1", 120, ttl=10),
                market.rates(symbol, "M5", 260, ttl=30),
                now=now,
            )
            atr = float(feat.get("m5_atr14") or 0.0) if feat.get("ok") else 0.0
            if point > 0 and atr > 0:
                gate = cost_gate(
                    mode="off" if mode == "off" else "in",
                    spread_price=spread_price, atr_price=atr, point=point,
                    max_spread_points=max_pts, rules=rules,
                )
                spread_points = spread_price / point
                row.update(
                    spread_points=_r(spread_points, 2),
                    atr_points=_r(atr / point, 1),
                    ratio=_r(gate["ratio"], 4),
                    level=cost_level(gate["ratio"], rules["max_ratio_in"]),
                    tp_points=_r(gate["tp_points"], 1),
                    spread_pct_of_tp=_r(gate["spread_pct_of_tp"], 1),
                    required_mult=gate["required_mult"],
                    limit_points=_r(gate["limit_points"], 2),
                    margin_points=_r(gate["margin_points"], 2),
                    symbol_limit_points=_r(gate["symbol_limit_points"], 2),
                    fails=list(gate["fails"]),
                )
                if row["typical"] and row["typical"].get("ratio"):
                    row["typical"]["vs_typical"] = _r(gate["ratio"] / row["typical"]["ratio"], 2)
            if not is_open:
                row["status"] = "closed"
            elif mode == "rollover":
                row["status"] = "rollover"
            elif gate is None:
                row["status"] = "no_data"
            elif gate["ok"]:
                row["status"] = "ok"
            else:
                row["status"] = gate["fails"][0]

        row["status_label"] = STATUS_LABELS[row["status"]]
        row["reason"] = explain(
            row["status"], gate=gate, rules=rules, mode=mode, max_spread_points=max_pts,
            spread_points=spread_points, rollover_text=rollover_text,
        )
        return row


_SERVICE_LOCK = threading.Lock()


def get_service(app: Any, orch: Any) -> EntryConditionsService:
    """Satu layanan per aplikasi (menyimpan cache snapshot dan profil jam)."""
    svc = getattr(app.state, "entry_conditions", None)
    if svc is None or getattr(svc, "orch", None) is not orch:
        with _SERVICE_LOCK:
            svc = getattr(app.state, "entry_conditions", None)
            if svc is None or getattr(svc, "orch", None) is not orch:
                svc = EntryConditionsService(orch)
                app.state.entry_conditions = svc
    return svc
