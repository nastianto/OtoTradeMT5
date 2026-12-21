"""Cegah Windows masuk sleep selama server OtoTrade berjalan.

Memakai API Windows ``SetThreadExecutionState`` (sama seperti pemutar video
atau presentasi): sistem tetap menyala, sedangkan layar boleh mati agar hemat
daya. Begitu server berhenti, status dikembalikan dan pengaturan daya Windows
berlaku normal lagi. Di OS lain fungsi ini tidak melakukan apa-apa.

Catatan: menutup layar laptop (lid) tetap mengikuti pengaturan "When I close
the lid" di Windows; lihat panduan pemasangan.
"""
from __future__ import annotations

import logging
import sys

log = logging.getLogger("ototrade.keepawake")

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_AWAYMODE_REQUIRED = 0x00000040

_active = False


def enable() -> bool:
    """Minta Windows tetap menyala. True bila berhasil."""
    global _active
    if not sys.platform.startswith("win"):
        return False
    try:
        import ctypes

        prev = ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
        _active = bool(prev)
        if _active:
            log.info("Keep-awake aktif: laptop/PC tidak akan sleep selama server berjalan (layar tetap boleh mati).")
        else:
            log.warning("Keep-awake gagal diaktifkan (SetThreadExecutionState mengembalikan 0).")
        return _active
    except Exception:  # noqa: BLE001
        log.exception("Keep-awake gagal diaktifkan")
        return False


def disable() -> None:
    """Kembalikan pengaturan daya normal."""
    global _active
    if not _active or not sys.platform.startswith("win"):
        return
    try:
        import ctypes

        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS)
        log.info("Keep-awake dimatikan: pengaturan sleep Windows kembali normal.")
    except Exception:  # noqa: BLE001
        log.exception("Keep-awake gagal dimatikan")
    _active = False


def is_active() -> bool:
    return _active
