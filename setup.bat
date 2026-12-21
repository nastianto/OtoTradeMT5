@echo off
setlocal
cd /d "%~dp0"
echo ============================================================
echo  OtoTrade MT5 - Setup (jalankan sekali di PC baru)
echo ============================================================

set "PY="
py -3.13 -V >nul 2>nul && set "PY=py -3.13"
if not defined PY (
  python -V >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo [ERROR] Python 3.13 64-bit belum terpasang atau tidak ada di PATH.
  echo         Unduh dari https://www.python.org/downloads/ dan centang
  echo         "Add python.exe to PATH" saat instalasi. Lihat PANDUAN_INSTALASI.txt
  pause
  exit /b 1
)
echo [INFO] Memakai: %PY%
%PY% -V

if not exist ".venv\Scripts\python.exe" (
  echo [INFO] Membuat virtual environment .venv ...
  %PY% -m venv .venv
  if errorlevel 1 goto :err
)

echo [INFO] Memasang library Python (butuh internet, beberapa menit) ...
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto :err

if not exist ".env" (
  copy ".env.example" ".env" >nul
  echo [INFO] File .env dibuat dari .env.example.
)

echo.
echo ============================================================
echo  Setup selesai.
echo  1) Isi/cek file .env (akan dibuka di Notepad), terutama
echo     MT5_TERMINAL_PATH dan EXECUTION_MODE. Simpan.
echo  2) Buka MetaTrader 5, login, pastikan Algo Trading HIJAU.
echo  3) Jalankan run_backend.bat
echo ============================================================
start "" notepad ".env"
pause
exit /b 0

:err
echo.
echo [ERROR] Setup gagal. Periksa pesan di atas (internet, Python 64-bit).
echo         Lihat bagian "MASALAH UMUM" di PANDUAN_INSTALASI.txt
pause
exit /b 1
