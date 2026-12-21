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

echo ============================================================
echo  OtoTrade MT5
echo  Pastikan MetaTrader 5 berjalan dan tombol Algo Trading HIJAU.
echo  Dashboard: http://127.0.0.1:8010
echo.
.\.venv\Scripts\python.exe backend\scripts\startup_mode.py
echo ============================================================
start "" http://127.0.0.1:8010

.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8010

endlocal
pause
