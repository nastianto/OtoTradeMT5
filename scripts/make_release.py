r"""Buat paket zip OtoTrade MT5 untuk dipasang di PC/laptop lain.

Pemakaian (dari folder proyek):
    .\.venv\Scripts\python.exe scripts\make_release.py

Hasil: release\OtoTradeMT5-<tanggal>.zip berisi folder OtoTradeMT5\.

Yang SENGAJA tidak ikut: .env (rahasia), .venv, data\ (database/log/riwayat),
node_modules, cache, hasil build PyInstaller, log build. Dashboard ikut dalam
bentuk sudah di-build (frontend\dist) sehingga PC tujuan tidak butuh Node.js.

Pemeriksaan kebocoran: sebelum menulis zip, nilai rahasia di .env (kunci yang namanya memuat KEY, TOKEN,
PASSWORD, SECRET, LOGIN, CHAT_ID, ACCOUNT) dicari di isi SEMUA berkas yang akan masuk. Bila ada yang cocok,
pembuatan zip dibatalkan dan hanya NAMA kunci + nama berkas yang dicetak (nilai tidak pernah dicetak).
"""
from __future__ import annotations

import fnmatch
import sys
import zipfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOP = "OtoTradeMT5"

INCLUDE = [
    "backend", "config", "docs", "scripts", "tests",
    "frontend/src", "frontend/public", "frontend/dist",
    "frontend/index.html", "frontend/package.json", "frontend/package-lock.json", "frontend/vite.config.js",
    "requirements.txt", "README.md", "PANDUAN_INSTALASI.txt", ".env.example", ".gitignore", "pytest.ini",
    "setup.bat", "run_backend.bat", "run_backend_lan.bat", "run_frontend_dev.bat", "run_desktop.py",
]
EXCLUDE_DIRS = {"__pycache__", ".pytest_cache", ".mypy_cache", "node_modules", ".venv", ".vite"}
EXCLUDE_FILES = ["*.pyc", "*.pyo", "*.log", ".env", "*.db", "*.db-*", "*.bak*"]
TEXT_CRLF = {".bat", ".txt"}  # Notepad/cmd ramah CRLF


def _excluded(path: Path) -> bool:
    if any(part in EXCLUDE_DIRS for part in path.parts):
        return True
    return any(fnmatch.fnmatch(path.name, pat) for pat in EXCLUDE_FILES)


SECRET_HINTS = ("KEY", "TOKEN", "PASSWORD", "SECRET", "LOGIN", "CHAT_ID", "ACCOUNT")


def env_secrets() -> dict[str, bytes]:
    """Nilai rahasia dari .env, hanya untuk memeriksa kebocoran (tidak pernah dicetak)."""
    path = ROOT / ".env"
    out: dict[str, bytes] = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if any(h in key.upper() for h in SECRET_HINTS) and len(value) >= 6 and value.lower() not in ("true", "false", "none", "null"):
            out[key] = value.encode("utf-8")
    return out


def find_leaks(files: list[Path], secrets: dict[str, bytes]) -> list[tuple[str, str]]:
    """Pasangan (nama kunci, berkas) yang isinya memuat nilai rahasia. Nilai tidak dikembalikan."""
    leaks: list[tuple[str, str]] = []
    if not secrets:
        return leaks
    for f in files:
        data = f.read_bytes()
        for key, value in secrets.items():
            if value in data:
                leaks.append((key, f.relative_to(ROOT).as_posix()))
    return leaks


def collect() -> list[Path]:
    files: list[Path] = []
    for item in INCLUDE:
        p = ROOT / item
        if not p.exists():
            print(f"[WARN] tidak ada, dilewati: {item}")
            continue
        if p.is_file():
            files.append(p)
        else:
            files.extend(f for f in sorted(p.rglob("*")) if f.is_file() and not _excluded(f.relative_to(ROOT)))
    return files


def main() -> int:
    if not (ROOT / "frontend" / "dist" / "index.html").exists():
        print("[ERROR] frontend/dist belum ada. Jalankan: cd frontend; npm run build")
        return 1
    files = collect()
    leaked = [f for f in files if f.name == ".env" or f.suffix == ".db"]
    if leaked:
        print("[ERROR] file rahasia/data ikut terkumpul:", leaked)
        return 1
    secrets = env_secrets()
    leaks = find_leaks(files, secrets)
    if leaks:
        print("[ERROR] nilai rahasia dari .env ditemukan di berkas yang akan dibungkus (nilai tidak ditampilkan):")
        for key, rel in leaks:
            print(f"        {key} -> {rel}")
        return 1
    print(f"[OK] pemeriksaan kebocoran: {len(secrets)} nilai rahasia .env dicari di {len(files)} berkas, tidak ada yang bocor.")
    out_dir = ROOT / "release"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"OtoTradeMT5-{datetime.now():%Y%m%d-%H%M}.zip"
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in files:
            rel = f.relative_to(ROOT).as_posix()
            data = f.read_bytes()
            if f.suffix.lower() in TEXT_CRLF:
                data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            z.writestr(f"{TOP}/{rel}", data)
        # folder data kosong + penjelasan
        z.writestr(f"{TOP}/data/README.txt",
                   "Folder data aplikasi (database, log, cache) dibuat otomatis saat server berjalan.\r\n"
                   "Untuk memindahkan riwayat dari PC lama, salin data\\ototrade.db saat server mati.\r\n")
    size_mb = out.stat().st_size / 1e6
    print(f"[OK] {out} ({len(files)} file, {size_mb:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
