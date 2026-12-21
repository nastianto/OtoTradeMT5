"""Helper jaringan lokal: deteksi IP LAN mesin ini dan pola origin CORS.

Modul ini sengaja tidak mengimpor ``config`` supaya bisa dipakai skrip
peluncur (``backend/scripts/lan_ip.py``) tanpa memuat seluruh aplikasi.
"""

from __future__ import annotations

import re
import socket

# Rentang IPv4 privat RFC1918 + link-local? Tidak: cukup private network yang
# diminta (10/8, 172.16/12, 192.168/16).
_PRIVATE_IPV4 = (
    r"(?:"
    r"10(?:\.\d{1,3}){3}|"
    r"192\.168(?:\.\d{1,3}){2}|"
    r"172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}"
    r")"
)


def detect_lan_ip() -> str:
    """Tebak alamat IPv4 LAN mesin ini (tanpa mengirim paket apa pun).

    Trik ``UDP connect`` hanya meminta kernel memilih rute/antarmuka keluar;
    tidak ada data yang dikirim. Fallback ke resolusi hostname bila tidak ada
    rute default. Kembalikan ``127.0.0.1`` bila semuanya gagal.
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
        if ip and not ip.startswith("127."):
            return ip
    except OSError:
        pass
    finally:
        sock.close()
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            if not ip.startswith("127.") and not ip.startswith("169.254."):
                return ip
    except OSError:
        pass
    return "127.0.0.1"


def private_origin_regex(port: int) -> str:
    """Regex origin CORS untuk perangkat lain di LAN pada port yang dipakai.

    Hanya alamat privat RFC1918 pada port aplikasi (http/https). Origin publik
    atau port lain tetap tidak diizinkan.
    """
    return rf"^https?://{_PRIVATE_IPV4}:{re.escape(str(port))}$"
