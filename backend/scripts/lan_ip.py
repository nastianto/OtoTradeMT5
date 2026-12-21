"""Cetak alamat IPv4 LAN mesin ini (dipakai run_backend_lan.bat).

Jalankan:
    .venv\\Scripts\\python.exe backend\\scripts\\lan_ip.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.net import detect_lan_ip  # noqa: E402

if __name__ == "__main__":
    print(detect_lan_ip())
