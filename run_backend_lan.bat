@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo [ERROR] Virtual environment .venv tidak ditemukan.
  echo Jalankan: python -m venv .venv
  echo Lalu:    .venv\Scripts\python.exe -m pip install -r requirements.txt
  pause
  exit /b 1
)

if not exist "frontend\dist\index.html" (
  echo [INFO] Build dashboard frontend...
  pushd frontend
  if not exist node_modules (
    call npm install
  )
  call npm run build
  popd
)

set "LANIP=127.0.0.1"
for /f "delims=" %%i in ('.venv\Scripts\python.exe backend\scripts\lan_ip.py') do set "LANIP=%%i"

echo ============================================================
echo  OtoTrade MT5 - MODE LAN (bind 0.0.0.0:8010)
echo  Pastikan MetaTrader 5 berjalan dan tombol Algo Trading HIJAU.
echo.
echo  Di mesin ini      : http://127.0.0.1:8010
echo  Dari perangkat lain: http://%LANIP%:8010
echo  (IP LAN bisa berubah karena DHCP; alamat di atas dibaca
echo   otomatis saat skrip dijalankan.)
echo.
echo  KEAMANAN: hanya endpoint BACA yang bisa diakses dari LAN.
echo  Pause/Resume/Kill dan ubah config ditolak (403) dari
echo  perangkat lain; tombolnya juga dinonaktifkan di dashboard.
echo.
.\.venv\Scripts\python.exe backend\scripts\startup_mode.py
echo.
echo  Jika perangkat lain tidak bisa membuka: izinkan
echo  python.exe pada jaringan Privat di Windows Firewall
echo  (lihat README bagian Mode LAN). Firewall tidak diubah
echo  otomatis oleh skrip ini.
echo ============================================================
start "" http://127.0.0.1:8010

.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8010

endlocal
pause
