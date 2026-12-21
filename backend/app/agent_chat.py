"""Percakapan pengguna dengan 4 agen di Virtual Office.

Agen menjawab HANYA dari data sistem (status, posisi, keputusan, kejadian,
alasan quick scalp per simbol). Chat ini baca-saja: tidak bisa membuka,
menutup, atau mengubah order/konfigurasi. Bila LLM tidak tersedia (gagal,
budget habis), jawaban dibuat deterministik dari data yang sama.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any

log = logging.getLogger("ototrade.agent_chat")

AGENTS = [
    {"key": "macro", "name": "Pak Budi", "role": "Analis makro & regime (konteks pasar, berita, bias H1/H4)",
     "style": "tenang, bijak, suka memberi konteks besar"},
    {"key": "hunter", "name": "Andi", "role": "Pemburu sinyal quick scalp (trend M5, pullback M1)",
     "style": "energik, cepat, to the point"},
    {"key": "manager", "name": "Siti", "role": "Manajer risiko & portofolio (batas rugi, sizing, aturan risk engine)",
     "style": "teliti, hati-hati, jujur soal risiko"},
    {"key": "executor", "name": "Rudi", "role": "Supervisor eksekusi (order, posisi terbuka, BE/time stop)",
     "style": "lugas, operasional, fokus fakta order"},
]

MAX_MESSAGE = 500
MAX_HISTORY = 6

ROUTE_WORDS = [
    (0, r"makro|berita|news|fundamental|bias|regime|h4|d1|dolar|usd|kalender|sentimen"),
    (1, r"sinyal|setup|scalp|entry|pullback|ema|m1|m5|peluang|kenapa belum|belum (open|entry|trade)"),
    (2, r"risiko|risk|rugi|loss|batas|limit|drawdown|lot|sizing|aman|kill|ev\b|win ?rate"),
    (3, r"order|posisi|eksekusi|fill|close|tutup|sl\b|tp\b|breakeven|\bbe\b|time stop|profit|terbuka"),
]


def route_agent(message: str) -> int:
    """Pilih agen yang paling relevan untuk pertanyaan ('auto')."""
    text = (message or "").lower()
    best, hits = 1, 0
    for idx, pattern in ROUTE_WORDS:
        n = len(re.findall(pattern, text))
        if n > hits:
            best, hits = idx, n
    return best


def _safe(fn, default):
    try:
        return fn()
    except Exception:  # noqa: BLE001
        log.debug("konteks chat gagal", exc_info=True)
        return default


def build_context(orch: Any) -> dict:
    st = _safe(orch.status, {}) or {}
    stats = st.get("stats") or {}
    positions = _safe(orch.positions, []) or []
    decisions = _safe(lambda: orch.decisions(limit=6), []) or []
    events = _safe(lambda: orch.events(limit=10), []) or []
    pipelines = dict(getattr(orch, "last_pipeline", {}) or {})
    risk_cfg = getattr(orch, "risk_cfg", None)
    profile = _safe(lambda: risk_cfg.get("strategy_profile", ""), "") if risk_cfg is not None else ""
    return {
        "mode": st.get("mode"),
        "paused": st.get("paused"),
        "can_trade": st.get("can_trade"),
        "kill_switch": st.get("kill_switch"),
        "strategy_profile": profile or "formula 6 tahap",
        "account": {k: (st.get("account") or {}).get(k) for k in ("balance", "equity", "currency")},
        "stats": {k: stats.get(k) for k in (
            "closed_pnl_today", "trades_today", "wins_today", "losses_today", "win_rate",
            "consecutive_losses", "daily_loss_pct", "open_pnl")},
        "open_positions": [
            {k: p.get(k) for k in ("symbol", "side", "volume", "price_open", "profit", "sl", "tp", "ticket")}
            for p in positions[:6]
        ],
        "last_decisions": [
            {k: d.get(k) for k in ("created_at", "symbol", "decision", "risk_approved", "risk_reasons", "thesis")}
            for d in decisions[:6]
        ],
        "recent_events": [
            {k: e.get(k) for k in ("created_at", "source", "level", "message")} for e in events[:10]
        ],
        "symbol_status": pipelines,
        "last_scan": st.get("last_scan"),
    }


def _fmt_money(v: Any) -> str:
    try:
        return f"${float(v):,.2f}"
    except (TypeError, ValueError):
        return "-"


def rule_reply(idx: int, message: str, ctx: dict) -> str:
    """Jawaban deterministik dari data (cadangan bila LLM tidak tersedia)."""
    text = (message or "").lower()
    st = ctx.get("stats") or {}
    acct = ctx.get("account") or {}
    pos = ctx.get("open_positions") or []
    status = ctx.get("symbol_status") or {}
    paused = ctx.get("paused")
    head = "Sistem sedang PAUSED. " if paused else ""
    if re.search(r"halo|hai|hi\b|selamat|apa kabar", text) and len(text) < 40:
        return f"Halo! Saya {AGENTS[idx]['name']}, {AGENTS[idx]['role'].lower()}. Mau tanya soal apa?"
    if idx == 3 or re.search(r"posisi|order|terbuka", text):
        if not pos:
            return head + "Saat ini tidak ada posisi terbuka. Begitu ada sinyal yang lolos risk engine, saya yang mengirim order dan menjaga BE/time stop-nya."
        rows = "; ".join(f"{p.get('symbol')} {p.get('side')} {p.get('volume')} lot, P/L {_fmt_money(p.get('profit'))}" for p in pos)
        return head + f"Posisi terbuka ({len(pos)}): {rows}."
    if idx == 2 or re.search(r"risiko|rugi|loss|batas", text):
        return head + (
            f"PnL hari ini {_fmt_money(st.get('closed_pnl_today'))}, {st.get('trades_today') or 0} trade, "
            f"{st.get('losses_today') or 0} loss, loss beruntun hari ini {st.get('consecutive_losses') or 0}. "
            f"Equity {_fmt_money(acct.get('equity'))}. Batas: rugi harian 3%, maksimal 2 loss/hari, 2 posisi terbuka."
        )
    if idx == 1 or re.search(r"sinyal|setup|scalp|kenapa", text):
        if not status:
            return head + "Belum ada hasil scan yang tercatat sejak backend jalan. Tunggu beberapa detik, saya cek tiap 15 detik."
        items = list(status.items())[:5]
        return head + "Status terakhir per simbol: " + "; ".join(f"{s}: {r}" for s, r in items) + "."
    # Pak Budi / umum
    decs = ctx.get("last_decisions") or []
    last = decs[0] if decs else None
    base = f"Mode {ctx.get('mode') or '-'}, profil {ctx.get('strategy_profile')}. "
    if last:
        base += f"Keputusan terakhir: {last.get('symbol')} {last.get('decision')}."
    else:
        base += "Belum ada keputusan entry yang tercatat."
    return head + base


def guess_mood(idx: int, text: str, ctx: dict) -> tuple[str, str]:
    """(mood, gesture) untuk animasi agen saat menjawab."""
    t = (text or "").lower()
    if re.search(r"rugi|loss|ditolak|gagal|stop hari ini|hati-hati|bahaya", t):
        return "worried", "shrug"
    if re.search(r"profit|untung|berhasil|tercapai|bagus|mantap", t):
        return "happy", "thumbs_up"
    if re.search(r"halo|hai|selamat", t):
        return "friendly", "wave"
    if idx == 1:
        return "focused", "point_screen"
    if idx == 0:
        return "thinking", "explain"
    return "friendly", "explain"


def _system_prompt(idx: int) -> str:
    a = AGENTS[idx]
    others = ", ".join(f"{x['name']} ({x['role']})" for i, x in enumerate(AGENTS) if i != idx)
    return (
        f"Kamu adalah {a['name']}, {a['role']} di kantor trading otomatis OtoTrade MT5. "
        f"Gaya bicara: {a['style']}. Rekan kerja: {others}.\n"
        "Aturan:\n"
        "- Jawab dalam Bahasa Indonesia santai, singkat (maksimal 3 kalimat), seperti rekan kerja di kantor.\n"
        "- Pakai HANYA data JSON yang diberikan. Jangan mengarang harga, profit, atau kejadian.\n"
        "- Kamu tidak bisa membuka/menutup order atau mengubah setting lewat chat; bila diminta, "
        "jelaskan bahwa itu dilakukan lewat tombol dashboard oleh pengguna.\n"
        "- Jangan menjanjikan profit. Bila ditanya hal di luar data, katakan terus terang tidak tahu.\n"
        "- Bila pertanyaan lebih cocok untuk rekan lain, jawab singkat lalu sebut rekan itu."
    )


def reply(orch: Any, agent: int | str, message: str, history: list[dict] | None = None) -> dict:
    message = str(message or "").strip()[:MAX_MESSAGE]
    if not message:
        raise ValueError("Pesan kosong.")
    if agent in (None, "", "auto", -1, "-1"):
        idx = route_agent(message)
    else:
        idx = int(agent)
        if not 0 <= idx < len(AGENTS):
            raise ValueError("Agen tidak dikenal.")
    ctx = build_context(orch)
    hist = []
    for h in (history or [])[-MAX_HISTORY:]:
        role = "Pengguna" if h.get("from") == "user" else AGENTS[int(h.get("agent", idx)) % 4]["name"]
        hist.append(f"{role}: {str(h.get('text') or '')[:300]}")
    text, source = "", "rule"
    llm = getattr(orch, "llm", None)
    cfg = None
    try:
        cfg = orch.agents_cfg.agents.get(AGENTS[idx]["key"])
    except Exception:  # noqa: BLE001
        cfg = None
    if llm is not None and cfg is not None:
        user = (
            "DATA SISTEM (JSON):\n" + json.dumps(ctx, ensure_ascii=False, default=str)[:6000] + "\n\n"
            + ("Percakapan sebelumnya:\n" + "\n".join(hist) + "\n\n" if hist else "")
            + "Pertanyaan pengguna: " + message
        )
        try:
            res = llm.call_text(
                agent=f"chat_{AGENTS[idx]['key']}",
                model=cfg.model,
                fallbacks=list(cfg.fallbacks or []),
                system=_system_prompt(idx),
                user=user,
                temperature=0.5,
                max_output_tokens=400,
                timeout=45,
            )
            text = (res.text or "").strip()
            if text:
                source = "llm"
        except Exception as exc:  # noqa: BLE001
            log.info("Chat %s memakai jawaban data (LLM: %s)", AGENTS[idx]["name"], exc)
    if not text:
        text = rule_reply(idx, message, ctx)
    text = re.sub(r"\s+", " ", text)[:700]
    mood, gesture = guess_mood(idx, text, ctx)
    return {"agent": idx, "name": AGENTS[idx]["name"], "text": text, "source": source, "mood": mood, "gesture": gesture}
