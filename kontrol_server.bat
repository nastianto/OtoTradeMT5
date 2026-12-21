@echo off
rem ============================================================
rem  OtoTrade MT5 - Jalankan atau Matikan Server (Windows)
rem
rem  Klik dua kali:
rem    - server belum jalan  -> MetaTrader 5 dan server dijalankan
rem    - server sedang jalan -> menu: buka dashboard / matikan / mulai ulang
rem
rem  Dari terminal / skrip:
rem    kontrol_server.bat start     jalankan (tidak pernah membuat server kedua)
rem    kontrol_server.bat stop      matikan dengan rapi
rem    kontrol_server.bat restart   matikan lalu jalankan
rem    kontrol_server.bat status    lihat keadaan (hanya membaca)
rem  Logika ada di server_control.ps1 (folder yang sama).
rem ============================================================
setlocal
title OtoTrade MT5 - Kontrol Server
set "HERE=%~dp0"
if not exist "%HERE%server_control.ps1" (
  echo [ERROR] server_control.ps1 tidak ditemukan di %HERE%
  pause
  exit /b 1
)

set "ACT=%~1"
if "%ACT%"=="" set "ACT=Auto"

powershell -NoProfile -ExecutionPolicy Bypass -File "%HERE%server_control.ps1" -Action %ACT% %2 %3 %4 %5 %6 %7 %8 %9
set "RC=%ERRORLEVEL%"

rem 0 = berhasil, 2 = server sudah berjalan, 7 = dibatalkan pengguna: tutup sendiri.
if "%RC%"=="0" goto selesai
if "%RC%"=="2" goto selesai
if "%RC%"=="7" goto selesai
echo.
echo Ada masalah (kode %RC%). Baca pesan di atas.
if not "%OTO_NOWAIT%"=="1" pause
endlocal & exit /b %RC%

:selesai
if /I "%ACT%"=="status" (
  if not "%OTO_NOWAIT%"=="1" pause
) else (
  if not "%OTO_NOWAIT%"=="1" ping -n 6 127.0.0.1 >nul
)
endlocal & exit /b %RC%
