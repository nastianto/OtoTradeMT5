"""Cetak status MULAI server untuk banner run_backend.bat / run_backend_lan.bat.

Dibaca dari .env (lewat app.config.Settings, sama persis dengan yang dipakai server) dan dari status Pause terakhir
yang tersimpan di database. Hanya mencetak EXECUTION_MODE, AUTO_EXECUTE, ALLOW_LIVE, dan START_PAUSED; TIDAK
mencetak rahasia apa pun. Selalu keluar dengan kode 0 supaya .bat tidak pernah terhenti karena skrip ini.

Aturan mulai di server (orchestrator.init): START_PAUSED=true selalu mulai Pause; START_PAUSED=false mengikuti status
Pause terakhir yang tersimpan (Pause/Resume dari dashboard), dan bila belum pernah di-Pause langsung AKTIF.

Jalankan:
    .venv\\Scripts\\python.exe backend\\scripts\\startup_mode.py
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))


def _b(value: bool) -> str:
    return "true" if value else "false"


def describe(
    execution_mode: str,
    auto_execute: bool,
    allow_live: bool,
    start_paused: bool,
    saved_paused: bool | None,
) -> list[str]:
    """Baris banner (ASCII saja, lebar <= 60) sesuai perilaku server yang sebenarnya."""
    mode = str(execution_mode or "paper").lower()
    lines = [
        " Status saat start (dibaca dari .env):",
        f"   EXECUTION_MODE={mode}  AUTO_EXECUTE={_b(auto_execute)}  ALLOW_LIVE={_b(allow_live)}",
        f"   START_PAUSED={_b(start_paused)}",
    ]
    if start_paused:
        lines += [
            "   >> Server mulai PAUSED (START_PAUSED=true).",
            "      Tidak ada order sebelum Anda menekan Resume",
            "      di dashboard.",
        ]
        return lines
    if saved_paused:
        lines += [
            "   >> Server mulai PAUSED: mengikuti Pause terakhir",
            "      yang tersimpan. Tekan Resume di dashboard untuk",
            "      mulai trading.",
        ]
        return lines
    if mode == "paper":
        lines += [
            "   >> Server mulai AKTIF dalam mode PAPER:",
            "      simulasi lokal, tanpa order ke broker.",
        ]
    elif not auto_execute:
        lines += [
            "   >> Server mulai AKTIF tetapi AUTO_EXECUTE=false:",
            "      hanya menyusun rencana, TIDAK mengirim order.",
        ]
    else:
        target = "REAL (LIVE)" if mode == "live" else "DEMO"
        lines += [
            f"   >> Server mulai AKTIF: order OTOMATIS dikirim ke",
            f"      akun {target} begitu MT5 tersambung dan sinyal",
            "      lolos semua uji risiko.",
            "      Untuk menahan: tekan Pause di dashboard, atau",
            "      set START_PAUSED=true di .env lalu mulai ulang.",
        ]
        if mode == "live" and not allow_live:
            lines.append("      ALLOW_LIVE=false: akun REAL tetap ditolak.")
        elif mode == "live":
            lines.append("      AWAS: ALLOW_LIVE=true, akun REAL diizinkan!")
    return lines


def saved_pause_state(db_path: Path) -> bool | None:
    """Status Pause terakhir di database (None bila belum ada / tidak terbaca). Hanya-baca."""
    try:
        con = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True, timeout=2)
        try:
            row = con.execute("select value from settings where key='paused'").fetchone()
        finally:
            con.close()
        if not row:
            return None
        value = row[0]
        if isinstance(value, str):
            value = json.loads(value)
        if isinstance(value, dict):
            value = value.get("value")
        return None if value is None else bool(value)
    except Exception:  # noqa: BLE001
        return None


def main() -> int:
    try:
        from app.config import get_settings

        s = get_settings()
        lines = describe(s.execution_mode, s.auto_execute, s.allow_live, s.start_paused, saved_pause_state(s.db_path))
    except Exception:  # noqa: BLE001
        lines = [
            " Status saat start: lihat blok 'PERINGATAN KEAMANAN AKUN'",
            " di jendela ini setelah server naik (START_PAUSED, mode).",
        ]
    for line in lines:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
