# Menjalankan laboratorium scalping harian (BACA-SAJA: tidak ada order, tidak mengubah bot/config).
# Dipanggil oleh tugas terjadwal Windows "OtoTrade Lab Harian" (04:30 WIB = 21:30 UTC). Bisa juga dijalankan manual.
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\lab_harian.ps1
# Isi: scalp_lab.py --daily = tarik bar M1 dari MT5 yang SUDAH berjalan -> autopsi trade -> simulasi 90 varian -> laporan.
# Bila MT5 tidak berjalan, lab dilewati (tidak menyalakan terminal). Log: data\lab\daily.log (dirotasi di 512 KB).
$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
$logDir = Join-Path $root "data\lab"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$log = Join-Path $logDir "daily.log"
if ((Test-Path -LiteralPath $log) -and ((Get-Item -LiteralPath $log).Length -gt 524288)) {
    Move-Item -LiteralPath $log -Destination "$log.1" -Force
}
function Write-Log([string]$text) {
    Add-Content -LiteralPath $log -Value $text -Encoding UTF8
}
$t0 = Get-Date
Write-Log ("=== {0} mulai lab harian ===" -f $t0.ToString("yyyy-MM-dd HH:mm:ss"))
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $py)) {
    Write-Log ("GAGAL: python venv tidak ditemukan di {0}" -f $py)
    exit 2
}
$outF = Join-Path $logDir "daily.out.tmp"
$errF = Join-Path $logDir "daily.err.tmp"
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"
$code = 1
try {
    $p = Start-Process -FilePath $py -ArgumentList @("scripts\scalp_lab.py", "--daily") -WorkingDirectory $root `
        -RedirectStandardOutput $outF -RedirectStandardError $errF -WindowStyle Hidden -PassThru
    $null = $p.Handle          # agar ExitCode terbaca setelah proses selesai
    if (-not $p.WaitForExit(1500000)) {
        Write-Log "GAGAL: melewati batas 25 menit; proses dihentikan (hanya proses lab ini)."
        try { $p.Kill() } catch { }
        $code = 3
    } else {
        $code = $p.ExitCode
    }
} catch {
    Write-Log ("GAGAL menjalankan lab: {0}" -f $_.Exception.Message)
    $code = 4
}
foreach ($f in @($outF, $errF)) {
    if (Test-Path -LiteralPath $f) {
        $lines = Get-Content -LiteralPath $f -Encoding UTF8 -ErrorAction SilentlyContinue
        if ($lines) {
            # peringatan pandas/numpy bukan galat; tampilkan seperlunya
            $keep = $lines | Where-Object { $_ -and ($_ -notmatch "Warning:") -and ($_ -notmatch "^\s+(return|df\[|self\.)") }
            foreach ($l in $keep) { Write-Log ("  " + $l) }
        }
        Remove-Item -LiteralPath $f -Force -ErrorAction SilentlyContinue
    }
}
$dur = [int]((Get-Date) - $t0).TotalSeconds
Write-Log ("=== selesai: kode keluar {0}, {1} dtk ===" -f $code, $dur)
exit $code
