from __future__ import annotations

import json
import logging
import time
from collections import defaultdict

from sqlalchemy import func

from .db import TradeMemory, add_event, get_setting, session_scope, set_setting
from .utils import db_now, session_name, utc_iso

log = logging.getLogger("ototrade.learning")

# Aturan pembelajaran (deterministik, tanpa LLM).
COOLDOWN_MINUTES = 120       # jeda entry setelah loss beruntun
LOSS_STREAK_BLOCK = 3        # jumlah loss beruntun yang memicu cooldown
MIN_SAMPLE = 4               # minimal trade agar statistik simbol dipercaya
GLOBAL_STREAK_PENALTY = 5    # penalti global bila 5 trade terakhir semua loss
WIN_RATE_HOT = 0.60          # WR >= ini -> bonus skor
WIN_RATE_COLD = 0.40         # WR <= ini -> penalti skor
KNOWLEDGE_KEY = "knowledge_state"   # snapshot knowledge (versi + waktu update)
CHECK_INTERVAL = 15.0               # detik minimal antar pengecekan trade baru


def pattern_tag(reasons) -> str:
    """Petakan daftar alasan kandidat menjadi tag pola yang konsisten."""
    text = " | ".join(str(r) for r in (reasons or [])).lower()
    if "momentum sniper" in text:
        return "momentum_sniper"
    if "williams" in text:
        return "williams_bounce"
    if "volume spike" in text:
        return "volume_spike"
    if "alignment" in text:
        return "trend_alignment"
    if "candle pattern" in text:
        return "candle_pattern"
    if "near ema" in text or "ema value area" in text:
        return "ema_pullback"
    if "adx" in text:
        return "adx_trend"
    if "rsi" in text:
        return "rsi_setup"
    return "other"


def streak_of(results) -> int:
    """Jumlah loss beruntun dari trade terbaru (list terurut terbaru->lama)."""
    n = 0
    for r in results:
        if r == "loss":
            n += 1
        else:
            break
    return n


def aggregate(rows: list[dict]) -> dict:
    n = len(rows)
    wins = sum(1 for r in rows if r.get("result") == "win")
    losses = n - wins
    pnl = sum(float(r.get("profit") or 0) for r in rows)
    avg_r = (sum(float(r.get("r") or 0) for r in rows) / n) if n else 0.0
    results = [r.get("result") or "" for r in rows]
    return {
        "n": n,
        "wins": wins,
        "losses": losses,
        "win_rate": round(wins / n, 3) if n else 0.0,
        "pnl": round(pnl, 2),
        "avg_r": round(avg_r, 2),
        "streak": streak_of(results),
        "last": "".join("W" if r == "win" else "L" for r in results[:8]),
    }


def _rows(symbol: str | None = None, limit: int = 300) -> list[dict]:
    try:
        with session_scope() as s:
            q = (
                s.query(TradeMemory)
                .order_by(TradeMemory.created_at.desc(), TradeMemory.id.desc())
            )
            if symbol:
                q = q.filter(TradeMemory.symbol == symbol)
            rows = q.limit(limit).all()
            return [
                {
                    "symbol": r.symbol,
                    "side": r.side or "",
                    "result": r.result or "",
                    "profit": float(r.profit or 0),
                    "r": float(r.r_multiple or 0),
                    "pattern": r.pattern or "",
                    "close_reason": r.close_reason or "",
                    "created_at": r.created_at,
                }
                for r in rows
            ]
    except Exception:  # noqa: BLE001
        log.exception("Gagal membaca trade memory")
        return []


def cooldown_reason(symbol: str, rows: list[dict] | None = None) -> str | None:
    """Entry diblokir bila simbol sedang loss beruntun dan masih dalam jeda."""
    rows = rows if rows is not None else _rows(symbol, 60)
    if not rows:
        return None
    st = aggregate(rows)
    if st["streak"] < LOSS_STREAK_BLOCK:
        return None
    last_loss = rows[0].get("created_at")
    if last_loss is None:
        return None
    age_min = (db_now() - last_loss).total_seconds() / 60.0
    if age_min >= COOLDOWN_MINUTES:
        return None
    return (
        f"{symbol}: {st['streak']} loss beruntun (trade terakhir {age_min:.0f} menit lalu) "
        f"-> cooldown {COOLDOWN_MINUTES} menit"
    )


def adjust_score(symbol: str, score: dict) -> dict:
    """Sesuaikan skor kandidat berdasarkan pengalaman trade sebelumnya."""
    direction = (score or {}).get("direction") or ""
    current = int((score or {}).get("score") or 0)
    notes: list[str] = []
    delta = 0

    rows = _rows(symbol, 60)
    st = aggregate(rows)

    # Global: 5 trade terakhir semua loss -> penalti ke semua simbol.
    glob_rows = _rows(None, 10)
    glob = aggregate(glob_rows)
    if glob["n"] >= 5 and glob["streak"] >= 5:
        delta -= GLOBAL_STREAK_PENALTY
        notes.append(f"memory: 5 trade terakhir semua loss -> {delta}")

    if st["n"] >= MIN_SAMPLE:
        if st["win_rate"] >= WIN_RATE_HOT:
            delta += 6
            notes.append(f"memory: {symbol} WR {st['win_rate']:.0%} ({st['n']} trade) -> +6")
        elif st["win_rate"] <= WIN_RATE_COLD:
            delta -= 10
            notes.append(f"memory: {symbol} WR {st['win_rate']:.0%} ({st['n']} trade) -> -10")

    # Arah per simbol: SELL yang sering loss (atau sebaliknya) ditekan.
    if direction in ("BUY", "SELL") and rows:
        side_rows = [r for r in rows if r.get("side") == direction]
        if len(side_rows) >= 3:
            sst = aggregate(side_rows)
            if sst["win_rate"] <= 0.34:
                delta -= 8
                notes.append(f"memory: {direction} {symbol} WR {sst['win_rate']:.0%} -> -8")
            elif sst["win_rate"] >= 0.67:
                delta += 4
                notes.append(f"memory: {direction} {symbol} WR {sst['win_rate']:.0%} -> +4")

    # Pola setup: pola yang terbukti rugi ditekan, yang terbukti cuan didorong.
    tag = pattern_tag((score or {}).get("reasons"))
    if rows:
        pat_rows = [r for r in rows if (r.get("pattern") or "") == tag]
        if len(pat_rows) >= 3:
            pst = aggregate(pat_rows)
            if pst["win_rate"] <= 0.34:
                delta -= 8
                notes.append(f"memory: pola {tag} WR {pst['win_rate']:.0%} -> -8")
            elif pst["win_rate"] >= 0.67:
                delta += 5
                notes.append(f"memory: pola {tag} WR {pst['win_rate']:.0%} -> +5")

    cd = cooldown_reason(symbol, rows)
    new_score = max(0, min(100, current + delta))
    return {
        "score": new_score,
        "delta": delta,
        "notes": notes,
        "stats": st,
        "pattern": tag,
        "cooldown": cd,
        "lesson": lesson_for(symbol, rows=rows),
    }


def lesson_for(symbol: str, rows: list[dict] | None = None) -> str:
    """Ringkasan pelajaran untuk simbol (ditampilkan ke LLM & dashboard)."""
    rows = rows if rows is not None else _rows(symbol, 60)
    if not rows:
        return f"{symbol}: belum ada riwayat trade."
    st = aggregate(rows)
    parts = [
        f"{symbol}: {st['n']} trade, WR {st['win_rate']:.0%}, avgR {st['avg_r']:+.2f}, "
        f"PnL ${st['pnl']:+.2f}, streak {st['last']}"
    ]
    by_pattern: dict[str, list[dict]] = defaultdict(list)
    by_side: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_pattern[r.get("pattern") or "other"].append(r)
        if r.get("side"):
            by_side[r["side"]].append(r)
    hot = []
    cold = []
    for tag, grp in by_pattern.items():
        if len(grp) < 3:
            continue
        wr = aggregate(grp)["win_rate"]
        (hot if wr >= 0.6 else cold if wr <= 0.4 else []).append(f"{tag} {wr:.0%}")
    if hot:
        parts.append("pola cuan: " + ", ".join(hot))
    if cold:
        parts.append("pola rugi: " + ", ".join(cold))
    for side, grp in by_side.items():
        if len(grp) < 3:
            continue
        wr = aggregate(grp)["win_rate"]
        if wr <= 0.4:
            parts.append(f"{side} sering rugi (WR {wr:.0%}) -> hindari")
    cd = cooldown_reason(symbol, rows)
    if cd:
        parts.append("COOLDOWN aktif: " + cd)
    return ". ".join(parts)


def overview(limit: int = 500) -> dict:
    """Agregasi semua memory untuk API/dashboard."""
    rows = _rows(None, limit)
    by_symbol: dict[str, list[dict]] = defaultdict(list)
    by_pattern: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_symbol[r["symbol"]].append(r)
        by_pattern[r.get("pattern") or "other"].append(r)

    symbols = {}
    for sym, grp in by_symbol.items():
        st = aggregate(grp)
        st["cooldown"] = bool(cooldown_reason(sym, grp))
        st["lesson"] = lesson_for(sym, rows=grp)
        symbols[sym] = st

    patterns = {tag: aggregate(grp) for tag, grp in by_pattern.items() if len(grp) >= 2}
    return {
        "global": aggregate(rows),
        "symbols": symbols,
        "patterns": patterns,
        "cooldown_minutes": COOLDOWN_MINUTES,
        "loss_streak_block": LOSS_STREAK_BLOCK,
    }


# ---------------------------------------------------------------------------
# Loop pembelajaran berulang: setiap transaksi yang tertutup memicu update
# knowledge (statistik + pelajaran + versi) yang langsung dipakai scan berikut.
# ---------------------------------------------------------------------------
_cache: dict | None = None   # snapshot knowledge in-memory
_last_check = 0.0            # monotonic waktu cek trade baru terakhir


def build_state(version: int, last_id: int) -> dict:
    """Susun snapshot knowledge dari TradeMemory (JSON-safe)."""
    ov = overview()
    g = ov["global"]
    return {
        "version": int(version),
        "updated_at": utc_iso(),
        "last_memory_id": int(last_id),
        "total": g["n"],
        "win_rate": g["win_rate"],
        "pnl": g["pnl"],
        "global": g,
        "cooldown_minutes": COOLDOWN_MINUTES,
        "symbols": ov["symbols"],
        "patterns": ov["patterns"],
    }


def _max_id() -> int | None:
    try:
        with session_scope() as s:
            v = s.query(func.max(TradeMemory.id)).scalar()
        return int(v or 0)
    except Exception:  # noqa: BLE001
        log.exception("Gagal cek id trade memory")
        return None


def _load_persisted() -> dict | None:
    try:
        with session_scope() as s:
            raw = get_setting(s, KNOWLEDGE_KEY)
        return raw if isinstance(raw, dict) else None
    except Exception:  # noqa: BLE001
        return None


def _recompute(new_id: int) -> dict:
    """Hitung ulang knowledge, simpan snapshot + event bila ada trade baru."""
    global _cache
    prev = _cache or {}
    had_prev = bool(prev)
    new_trades = max(0, new_id - int(prev.get("last_memory_id") or 0)) if had_prev else 0
    version = int(prev.get("version") or 0) + (1 if (new_trades > 0 or not had_prev) else 0)
    state = build_state(version, new_id)
    state["new_trades"] = new_trades
    try:
        with session_scope() as s:
            set_setting(s, KNOWLEDGE_KEY, state)
            if new_trades > 0:
                g = state["global"]
                add_event(
                    s,
                    "info",
                    "knowledge",
                    f"📚 Knowledge v{version}: +{new_trades} trade baru | "
                    f"total {g['n']} | WR {g['win_rate']:.0%} | PnL ${g['pnl']:+.2f}",
                    {"version": version, "new_trades": new_trades},
                )
    except Exception:  # noqa: BLE001
        log.exception("Gagal menyimpan knowledge snapshot")
    _cache = state
    if new_trades > 0:
        log.info(
            "Knowledge update v%s: +%s trade baru (total %s, WR %.0f%%)",
            version, new_trades, state["total"], 100 * float(state["win_rate"]),
        )
    return state


def maybe_refresh(min_interval: float = CHECK_INTERVAL, force: bool = False) -> dict | None:
    """Cek apakah ada transaksi baru; bila ya, update knowledge seketika.

    Dipanggil berulang oleh loop monitor (tiap beberapa detik) sehingga setiap
    transaksi yang tertutup otomatis memperbarui knowledge dalam hitungan detik.
    Return state bila knowledge berubah, None bila tidak ada perubahan.
    """
    global _cache, _last_check
    now = time.monotonic()
    if _cache is None:
        _cache = _load_persisted()
    if not force and now - _last_check < min_interval:
        return None
    _last_check = now
    new_id = _max_id()
    if new_id is None:
        return None
    prev_id = int((_cache or {}).get("last_memory_id") or 0)
    if _cache is not None and not force and int(new_id) <= prev_id:
        return None
    return _recompute(int(new_id))


def mark_dirty() -> None:
    """Panggil setelah trade baru ditutup agar refresh berikutnya langsung jalan."""
    global _last_check
    _last_check = 0.0


def state() -> dict:
    """Snapshot knowledge terakhir untuk API/dashboard."""
    if _cache is None:
        maybe_refresh(min_interval=0.0)
    return _cache or {}
