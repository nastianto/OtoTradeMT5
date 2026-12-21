<#
  server_control.ps1 - Kontrol server OtoTrade MT5 di Windows: jalankan, matikan, mulai ulang, status.

  Dipanggil oleh kontrol_server.bat (dan file pintasan di Desktop). Boleh juga dipanggil langsung:
    powershell -NoProfile -ExecutionPolicy Bypass -File server_control.ps1 -Action Stop

  Aksi (-Action):
    Auto     (bawaan) server mati -> jalankan; server hidup -> tampilkan menu.
    Start    nyalakan MetaTrader 5 (bila belum jalan) lalu server. Tidak pernah membuat server kedua.
    Stop     matikan server dengan rapi (Ctrl+C ke jendelanya); dipaksa hanya bila macet.
    Restart  Stop lalu Start.
    Status   tampilkan keadaan (hanya membaca).

  Opsi: -Yes (jangan tanya konfirmasi), -NoBrowser, -NoMt5, -DryRun (hanya tampilkan rencana),
        -GraceSeconds (batas tunggu berhenti rapi, bawaan 40), -StartTimeoutSec (bawaan 90),
        -Port, -AppMatch, -Launcher (untuk menguji dengan server tiruan).

  Kode keluar: 0 ok | 2 sudah berjalan | 3 port dipakai program lain | 4 prasyarat kurang |
               5 perintah lain sedang berjalan | 6 gagal/belum siap | 7 dibatalkan |
               8 gagal berhenti | 9 error tak terduga.

  Keamanan: yang dihentikan hanya proses python dengan baris perintah "uvicorn ... app.main:app"
  (server OtoTrade) dan jendela cmd (.bat) pembungkusnya. Program lain tidak disentuh.
  Menjalankan server kedua dicegah karena server kedua memulai bot kedua pada akun yang sama.
#>
[CmdletBinding()]
param(
    [ValidateSet('Auto', 'Start', 'Stop', 'Restart', 'Status', 'SendCtrlC')]
    [string]$Action = 'Auto',
    [int]$Port = 8010,
    [string]$AppMatch = 'app.main:app',
    [string]$Launcher = '',
    [int]$GraceSeconds = 40,
    [int]$StartTimeoutSec = 90,
    [int]$Mt5SettleSeconds = 20,
    [int]$TargetPid = 0,
    [switch]$Yes,
    [switch]$NoBrowser,
    [switch]$NoMt5,
    [switch]$DryRun
)

# ---- mode internal: kirim Ctrl+C ke konsol milik proses lain (dipanggil oleh Stop) ----------
if ($Action -eq 'SendCtrlC') {
    Add-Type -Namespace OtoCtl -Name Native -MemberDefinition @'
[DllImport("kernel32.dll", SetLastError = true)] public static extern bool FreeConsole();
[DllImport("kernel32.dll", SetLastError = true)] public static extern bool AttachConsole(uint dwProcessId);
[DllImport("kernel32.dll", SetLastError = true)] public static extern bool SetConsoleCtrlHandler(IntPtr HandlerRoutine, bool Add);
[DllImport("kernel32.dll", SetLastError = true)] public static extern bool GenerateConsoleCtrlEvent(uint dwCtrlEvent, uint dwProcessGroupId);
'@
    [void][OtoCtl.Native]::FreeConsole()
    if (-not [OtoCtl.Native]::AttachConsole([uint32]$TargetPid)) { exit 21 }
    [void][OtoCtl.Native]::SetConsoleCtrlHandler([IntPtr]::Zero, $true)
    $sent = [OtoCtl.Native]::GenerateConsoleCtrlEvent(0, 0)
    Start-Sleep -Milliseconds 1200
    [void][OtoCtl.Native]::FreeConsole()
    if ($sent) { exit 0 } else { exit 22 }
}

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
try { [System.Net.WebRequest]::DefaultWebProxy = $null } catch { }

$Root = $PSScriptRoot
if (-not $Root) { $Root = Split-Path -Parent $MyInvocation.MyCommand.Path }
$DefaultLauncher = Join-Path $Root 'run_backend.bat'
if (-not $Launcher) { $Launcher = $DefaultLauncher }
$UsingRealLauncher = ($Launcher -ieq $DefaultLauncher)
$BaseUrl = 'http://127.0.0.1:' + $Port
$script:RC = 0

# ---- tampilan ---------------------------------------------------------------------------------
function Say([string]$t) { Write-Host $t }
function SayInfo([string]$t) { Write-Host ('[INFO] ' + $t) }
function SayOk([string]$t) { Write-Host ('[OK]   ' + $t) -ForegroundColor Green }
function SayWarn([string]$t) { Write-Host ('[PERINGATAN] ' + $t) -ForegroundColor Yellow }
function SayErr([string]$t) { Write-Host ('[ERROR] ' + $t) -ForegroundColor Red }
function Show-Header([string]$title) {
    Write-Host ('=' * 60)
    Write-Host (' OtoTrade MT5 - ' + $title)
    Write-Host ('=' * 60)
}
function Confirm-Yes([string]$question) {
    try { $a = Read-Host ($question + ' [y/N]') } catch { return $false }
    return ([string]$a -match '^\s*(y|ya|yes)\s*$')
}
function Format-Age([datetime]$since) {
    $d = (Get-Date) - $since
    if ($d.TotalDays -ge 1) { return ('{0} hari {1} jam' -f [int]$d.Days, $d.Hours) }
    if ($d.TotalHours -ge 1) { return ('{0} jam {1} menit' -f [int][math]::Floor($d.TotalHours), $d.Minutes) }
    if ($d.TotalMinutes -ge 1) { return ('{0} menit {1} detik' -f $d.Minutes, $d.Seconds) }
    return ('{0} detik' -f [int]$d.TotalSeconds)
}
function Wait-Seconds([int]$n) {
    for ($i = 0; $i -lt $n; $i++) { Start-Sleep -Seconds 1; Write-Host -NoNewline '.' }
    Write-Host ''
}

# ---- membaca keadaan --------------------------------------------------------------------------
function Get-Json([string]$path, [int]$timeoutMs) {
    try {
        $req = [System.Net.HttpWebRequest]::Create($BaseUrl + $path)
        $req.Method = 'GET'
        $req.Timeout = $timeoutMs
        $req.ReadWriteTimeout = $timeoutMs
        $req.Proxy = $null
        $resp = $req.GetResponse()
        try {
            $sr = New-Object System.IO.StreamReader($resp.GetResponseStream(), [System.Text.Encoding]::UTF8)
            $txt = $sr.ReadToEnd()
        } finally { $resp.Close() }
        return ($txt | ConvertFrom-Json)
    } catch { return $null }
}

# Proses server OtoTrade: proses python* dengan baris perintah memuat "uvicorn" dan $AppMatch.
# Peluncur venv menghasilkan dua proses: .venv\Scripts\python.exe (peluncur) dan anaknya, yang pada
# Python dari Microsoft Store bernama python3.13.exe (bukan python.exe) dan memegang port. Keduanya cocok.
function Get-ServerProcesses {
    $list = New-Object System.Collections.ArrayList
    $all = Get-CimInstance -ClassName Win32_Process -Filter "Name LIKE 'python%'" -ErrorAction SilentlyContinue
    foreach ($p in $all) {
        if (-not $p) { continue }
        $cl = [string]$p.CommandLine
        if ($cl -and $cl.Contains('uvicorn') -and $cl.Contains($AppMatch)) { [void]$list.Add($p) }
    }
    return , @($list.ToArray())
}

function Get-PortListener {
    $owner = 0
    if (Get-Command Get-NetTCPConnection -ErrorAction SilentlyContinue) {
        $c = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($c) { $owner = [int]$c.OwningProcess }
    } else {
        $m = netstat -ano -p tcp | Select-String -Pattern (':' + $Port + '\s+\S+\s+LISTENING\s+(\d+)') | Select-Object -First 1
        if ($m) { $owner = [int]$m.Matches[0].Groups[1].Value }
    }
    if ($owner -le 0) { return $null }
    $pr = Get-CimInstance -ClassName Win32_Process -Filter ('ProcessId=' + $owner) -ErrorAction SilentlyContinue
    $name = '?'
    $cmd = ''
    if ($pr) { $name = [string]$pr.Name; $cmd = [string]$pr.CommandLine }
    return [pscustomobject]@{ Pid = $owner; Name = $name; CommandLine = $cmd }
}

function Describe-PortOwner($l) {
    $t = $l.Name + ' (PID ' + $l.Pid + ')'
    if ($l.Name -ieq 'OtoTradeMT5.exe') { $t += ' = aplikasi desktop OtoTrade MT5; tutup jendela aplikasinya lebih dulu' }
    return $t
}

function Test-PidAlive([int]$id) {
    $pr = Get-Process -Id $id -ErrorAction SilentlyContinue
    return [bool]($pr -and -not $pr.HasExited)
}

function Get-AncestorPids {
    $ids = @($PID)
    $cur = $PID
    for ($i = 0; $i -lt 10; $i++) {
        $p = Get-CimInstance -ClassName Win32_Process -Filter ('ProcessId=' + $cur) -ErrorAction SilentlyContinue
        if (-not $p -or -not $p.ParentProcessId) { break }
        $par = [int]$p.ParentProcessId
        if ($ids -contains $par) { break }
        $ids += $par
        $cur = $par
    }
    return $ids
}

# Jendela cmd (.bat) yang membungkus server: nenek moyang proses server yang berupa cmd.exe
# dengan baris perintah memuat nama peluncur kita. Jendela cmd interaktif milik pengguna tidak dihitung.
function Get-WrapperProcesses($procs) {
    $result = @{}
    $serverIds = @($procs | ForEach-Object { [int]$_.ProcessId })
    $mine = Get-AncestorPids
    $leaf = [System.IO.Path]::GetFileName($Launcher)
    $re = 'run_backend|OtoTrade|' + [regex]::Escape($leaf)
    foreach ($p in $procs) {
        $cur = $p
        for ($i = 0; $i -lt 6; $i++) {
            $par = Get-CimInstance -ClassName Win32_Process -Filter ('ProcessId=' + $cur.ParentProcessId) -ErrorAction SilentlyContinue
            if (-not $par) { break }
            if ($par.CreationDate -gt $cur.CreationDate) { break }   # PID dipakai ulang proses lain
            if ($serverIds -contains [int]$par.ProcessId) { $cur = $par; continue }
            if ($par.Name -ieq 'cmd.exe' -and ([string]$par.CommandLine) -match $re -and ($mine -notcontains [int]$par.ProcessId)) {
                $result[[int]$par.ProcessId] = $par
                $cur = $par
                continue
            }
            break
        }
    }
    return , @($result.Values)
}

function Send-CtrlC([int]$id) {
    $ps = Join-Path $env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $argText = '-NoProfile -ExecutionPolicy Bypass -File "' + $PSCommandPath + '" -Action SendCtrlC -TargetPid ' + $id
    $h = Start-Process -FilePath $ps -ArgumentList $argText -WindowStyle Hidden -Wait -PassThru
    return [int]$h.ExitCode
}

function Wait-Gone([int[]]$ids, [int]$seconds, [bool]$dots) {
    $deadline = (Get-Date).AddSeconds($seconds)
    $tick = 0
    while ($true) {
        $alive = @($ids | Where-Object { Test-PidAlive $_ })
        if ($alive.Count -eq 0) { if ($dots) { Write-Host '' }; return $true }
        if ((Get-Date) -ge $deadline) { if ($dots) { Write-Host '' }; return $false }
        Start-Sleep -Milliseconds 500
        $tick++
        if ($dots -and ($tick % 2 -eq 0)) { Write-Host -NoNewline '.' }
    }
}

function Invoke-Locked([scriptblock]$Body) {
    if ($DryRun) { & $Body; return }
    $m = New-Object System.Threading.Mutex($false, ('Local\OtoTradeMT5.Ctl.' + $Port))
    $got = $false
    try {
        try { $got = $m.WaitOne(0) } catch [System.Threading.AbandonedMutexException] { $got = $true }
        if (-not $got) {
            SayWarn 'Perintah jalankan/matikan lain sedang diproses. Tunggu sebentar lalu coba lagi.'
            $script:RC = 5
            return
        }
        & $Body
    } finally {
        if ($got) { try { $m.ReleaseMutex() } catch { } }
        $m.Dispose()
    }
}

# ---- MetaTrader 5 -----------------------------------------------------------------------------
function Get-Mt5Path {
    $cands = @()
    $envFile = Join-Path $Root '.env'
    if (Test-Path -LiteralPath $envFile) {
        $line = Select-String -LiteralPath $envFile -Pattern '^\s*MT5_TERMINAL_PATH\s*=\s*(.+?)\s*$' | Select-Object -First 1
        if ($line) {
            $v = $line.Matches[0].Groups[1].Value.Trim('"', "'")
            if ($v) { $cands += $v }
        }
    }
    $cands += 'C:\Program Files\MetaTrader 5\terminal64.exe'
    foreach ($c in $cands) { if (Test-Path -LiteralPath $c) { return $c } }
    return $null
}

function Invoke-EnsureMt5 {
    if (Get-Process -Name terminal64 -ErrorAction SilentlyContinue) { SayOk 'MetaTrader 5 sudah berjalan.'; return }
    $exe = Get-Mt5Path
    if (-not $exe) {
        SayWarn 'terminal64.exe tidak ditemukan. Nyalakan MetaTrader 5 secara manual (server tetap dijalankan).'
        return
    }
    if ($DryRun) { SayInfo ('[DRY-RUN] Akan menyalakan MetaTrader 5: ' + $exe + ' lalu menunggu ' + $Mt5SettleSeconds + ' detik.'); return }
    SayInfo 'Menyalakan MetaTrader 5 ...'
    [void](Start-Process -FilePath $exe -WorkingDirectory (Split-Path -Parent $exe) -PassThru)
    Write-Host -NoNewline ('[INFO] Menunggu MetaTrader 5 login (' + $Mt5SettleSeconds + ' detik) ')
    Wait-Seconds $Mt5SettleSeconds
}

# ---- ringkasan --------------------------------------------------------------------------------
function Show-ServerSummary {
    $st = Get-Json '/api/status' 4000
    if (-not $st) { return }
    $auto = 'tidak'; if ($st.auto_execute) { $auto = 'ya' }
    $pause = 'tidak'; if ($st.paused) { $pause = 'ya' }
    $ks = 'tidak'; if ($st.kill_switch) { $ks = 'ya' }
    SayInfo ('Mode: ' + $st.mode + ' | auto-eksekusi: ' + $auto + ' | pause: ' + $pause + ' | kill switch: ' + $ks + ' | posisi terbuka: ' + $st.open_trades)
    if ($st.terminal) {
        $conn = 'tidak'; if ($st.terminal.connected) { $conn = 'ya' }
        SayInfo ('MetaTrader 5 terhubung ke server: ' + $conn)
    }
}

function Show-RunningInfo($procs) {
    $oldest = $procs | Sort-Object CreationDate | Select-Object -First 1
    $ids = ($procs | ForEach-Object { $_.ProcessId }) -join ', '
    SayInfo ('Server BERJALAN: PID ' + $ids + ', sejak ' + $oldest.CreationDate.ToString('HH:mm:ss') + ' (' + (Format-Age $oldest.CreationDate) + ')')
    $ping = Get-Json '/api/ping' 2000
    if ($ping) { Show-ServerSummary } else { SayWarn ('Server belum/tidak menjawab di port ' + $Port + ' (mungkin masih menyala atau macet).') }
}

# ---- aksi -------------------------------------------------------------------------------------
function Invoke-Status {
    Show-Header 'Status Server'
    $procs = Get-ServerProcesses
    $l = Get-PortListener
    if ($procs.Count -gt 0) {
        Show-RunningInfo $procs
    } else {
        SayInfo 'Server TIDAK berjalan.'
        if ($l) { SayWarn ('Port ' + $Port + ' dipakai program lain: ' + (Describe-PortOwner $l)) }
    }
    if (Get-Process -Name terminal64 -ErrorAction SilentlyContinue) { SayInfo 'MetaTrader 5: berjalan.' } else { SayInfo 'MetaTrader 5: tidak berjalan.' }
    SayInfo ('Dashboard: ' + $BaseUrl)
}

function Invoke-Start {
    Show-Header 'Jalankan Server'
    $procs = Get-ServerProcesses
    if ($procs.Count -gt 0) {
        SayOk 'Server OtoTrade MT5 sudah berjalan. Tidak menjalankan salinan kedua.'
        Show-RunningInfo $procs
        if (-not $NoBrowser -and -not $DryRun) { SayInfo ('Membuka dashboard: ' + $BaseUrl); Start-Process $BaseUrl }
        $script:RC = 2
        return
    }
    $l = Get-PortListener
    if ($l) {
        SayErr ('Port ' + $Port + ' dipakai program lain: ' + (Describe-PortOwner $l) + '. Server tidak dijalankan.')
        $script:RC = 3
        return
    }
    if (-not (Test-Path -LiteralPath $Launcher)) { SayErr ('Peluncur tidak ditemukan: ' + $Launcher); $script:RC = 4; return }
    if (-not (Test-Path -LiteralPath (Join-Path $Root '.venv\Scripts\python.exe'))) {
        SayErr 'Virtual environment .venv belum ada. Jalankan setup.bat dahulu (lihat PANDUAN_INSTALASI.txt).'
        $script:RC = 4
        return
    }

    if ($UsingRealLauncher -and -not $NoMt5) { Invoke-EnsureMt5 } else { SayInfo 'MetaTrader 5: tidak diurus oleh skrip ini.' }

    # cek ulang: selama menunggu MT5, server bisa saja dijalankan dari jalur lain
    $procs = Get-ServerProcesses
    if ($procs.Count -gt 0) { SayOk 'Server ternyata sudah berjalan. Tidak menjalankan salinan kedua.'; $script:RC = 2; return }
    $l = Get-PortListener
    if ($l) { SayErr ('Port ' + $Port + ' dipakai program lain: ' + (Describe-PortOwner $l) + '.'); $script:RC = 3; return }

    if ($DryRun) {
        SayInfo ('[DRY-RUN] Akan menjalankan (jendela diminimalkan): cmd /c "' + $Launcher + '"')
        SayInfo ('[DRY-RUN] Lalu menunggu ' + $BaseUrl + '/api/ping menjawab (maks ' + $StartTimeoutSec + ' detik).')
        return
    }

    SayInfo 'Menjalankan server (jendelanya muncul diminimalkan di taskbar) ...'
    $cmdArgs = '/c ""' + $Launcher + '""'
    $proc = Start-Process -FilePath $env:ComSpec -ArgumentList $cmdArgs -WorkingDirectory $Root -WindowStyle Minimized -PassThru

    $deadline = (Get-Date).AddSeconds($StartTimeoutSec)
    $ready = $false
    $died = $false
    Write-Host -NoNewline '[INFO] Menunggu server siap '
    while ((Get-Date) -lt $deadline) {
        Start-Sleep -Milliseconds 1000
        Write-Host -NoNewline '.'
        $ping = Get-Json '/api/ping' 1500
        if ($ping -and $ping.ok) { $ready = $true; break }
        $exited = $false
        try { if ($proc -and $proc.HasExited) { $exited = $true } } catch { }
        if ($exited -and (Get-ServerProcesses).Count -eq 0) { $died = $true; break }
    }
    Write-Host ''
    if ($ready) {
        $now = Get-ServerProcesses
        $ids = ($now | ForEach-Object { $_.ProcessId }) -join ', '
        SayOk ('Server siap di ' + $BaseUrl + ' (PID ' + $ids + ').')
        Show-ServerSummary
        SayInfo 'Jendela server ada di taskbar (diminimalkan). Untuk mematikan: jalankan file ini lagi lalu pilih M.'
        return
    }
    if ($died) {
        SayErr 'Jendela server tertutup sebelum siap. Jalankan run_backend.bat secara manual untuk melihat pesan errornya.'
    } else {
        SayWarn ('Server belum menjawab setelah ' + $StartTimeoutSec + ' detik. Proses masih berjalan; buka jendela server di taskbar untuk melihat kemajuannya.')
    }
    $script:RC = 6
}

function Invoke-Stop {
    Show-Header 'Matikan Server'
    $procs = Get-ServerProcesses
    $l = Get-PortListener
    if ($procs.Count -eq 0) {
        if ($l) {
            SayWarn ('Port ' + $Port + ' dipakai program lain: ' + (Describe-PortOwner $l) + '. Itu bukan server OtoTrade MT5, jadi tidak dihentikan.')
            $script:RC = 3
            return
        }
        SayOk 'Server OtoTrade MT5 tidak sedang berjalan. Tidak ada yang perlu dimatikan.'
        return
    }

    $ids = @($procs | ForEach-Object { [int]$_.ProcessId })
    Show-RunningInfo $procs

    # posisi terbuka: hanya peringatan + konfirmasi (SL/TP tetap dijaga broker)
    $posObj = Get-Json '/api/positions' 3000
    if ($posObj -and $posObj.PSObject.Properties['positions']) {
        $items = @($posObj.positions)
        if ($items.Count -gt 0) {
            SayWarn ('Ada ' + $items.Count + ' posisi terbuka. SL/TP tetap aktif di broker, tetapi bot TIDAK mengelola posisi (trailing/breakeven) selama server mati:')
            foreach ($pp in $items) { Say ('    ' + $pp.symbol + '  lot ' + $pp.volume + '  profit ' + $pp.profit) }
            if (-not $Yes -and -not $DryRun) {
                if (-not (Confirm-Yes 'Tetap matikan server?')) { SayInfo 'Dibatalkan. Server tetap berjalan.'; $script:RC = 7; return }
            }
        }
    }

    $target = $ids[0]
    if ($l -and ($ids -contains $l.Pid)) { $target = $l.Pid }
    $wrappers = @(Get-WrapperProcesses $procs)
    $wrapIds = @($wrappers | ForEach-Object { [int]$_.ProcessId })

    if ($DryRun) {
        SayInfo ('[DRY-RUN] Akan mengirim Ctrl+C ke konsol server (PID ' + $target + '), menunggu maks ' + $GraceSeconds + ' detik.')
        SayInfo ('[DRY-RUN] Bila macet: hentikan paksa PID ' + ($ids -join ', ') + '.')
        if ($wrapIds.Count -gt 0) { SayInfo ('[DRY-RUN] Lalu tutup jendela cmd pembungkus: PID ' + ($wrapIds -join ', ') + '.') } else { SayInfo '[DRY-RUN] Tidak ada jendela cmd pembungkus yang perlu ditutup.' }
        return
    }

    SayInfo 'Mengirim sinyal berhenti (Ctrl+C) ke jendela server ...'
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $rc = Send-CtrlC $target
    if ($rc -ne 0) { SayWarn ('Sinyal berhenti gagal dikirim (kode ' + $rc + '); tetap menunggu lalu memaksa bila perlu.') }
    Write-Host -NoNewline ('[INFO] Menunggu server menutup dengan rapi (maks ' + $GraceSeconds + ' detik) ')
    $gone = Wait-Gone $ids $GraceSeconds $true
    if ($gone) {
        SayOk ('Server berhenti dengan rapi dalam ' + [int]$sw.Elapsed.TotalSeconds + ' detik.')
    } else {
        SayWarn ('Server tidak berhenti dalam ' + $GraceSeconds + ' detik. Dihentikan paksa.')
        foreach ($i in $ids) { Stop-Process -Id $i -Force -ErrorAction SilentlyContinue }
        if (-not (Wait-Gone $ids 10 $false)) {
            SayErr ('Gagal menghentikan paksa PID ' + ($ids -join ', ') + '. Tutup jendela server secara manual.')
            $script:RC = 8
            return
        }
        SayOk 'Server dihentikan paksa.'
    }

    # tutup jendela cmd pembungkus (biasanya menunggu "Terminate batch job (Y/N)?" atau "pause")
    if ($wrapIds.Count -gt 0) {
        Start-Sleep -Milliseconds 1500
        foreach ($w in $wrapIds) {
            if (Test-PidAlive $w) { Stop-Process -Id $w -Force -ErrorAction SilentlyContinue }
        }
        SayInfo 'Jendela server ditutup.'
    }

    $after = Get-PortListener
    if ($after) { SayWarn ('Port ' + $Port + ' masih dipakai: ' + (Describe-PortOwner $after)) } else { SayOk ('Port ' + $Port + ' bebas. Server OtoTrade MT5 sudah mati.') }
    SayInfo 'MetaTrader 5 tidak ikut dimatikan.'
}

function Invoke-Restart {
    Invoke-Stop
    if ($script:RC -ne 0) { return }
    if (-not $DryRun) { Start-Sleep -Seconds 2 }
    Invoke-Start
}

function Invoke-Auto {
    $procs = Get-ServerProcesses
    if ($procs.Count -eq 0) { Invoke-Locked { Invoke-Start }; return }
    Show-Header 'Kontrol Server'
    Show-RunningInfo $procs
    Say ''
    Say '  [D] Buka dashboard   (tekan Enter)'
    Say '  [M] Matikan server'
    Say '  [R] Mulai ulang server'
    Say '  [K] Keluar'
    Say ''
    try { $choice = Read-Host '  Pilih' } catch {
        SayInfo 'Tidak ada input interaktif. Pakai: -Action Stop | Restart | Status.'
        return
    }
    switch -Regex (([string]$choice).Trim()) {
        '^(|d)$' { if (-not $NoBrowser) { Start-Process $BaseUrl }; SayInfo ('Membuka dashboard: ' + $BaseUrl) }
        '^m$' { Invoke-Locked { Invoke-Stop } }
        '^r$' { Invoke-Locked { Invoke-Restart } }
        '^(k|q|0|x)$' { }
        default { SayInfo 'Pilihan tidak dikenal. Tidak ada yang dilakukan.' }
    }
}

# ---- jalankan ---------------------------------------------------------------------------------
try {
    switch ($Action) {
        'Status' { Invoke-Status }
        'Start' { Invoke-Locked { Invoke-Start } }
        'Stop' { Invoke-Locked { Invoke-Stop } }
        'Restart' { Invoke-Locked { Invoke-Restart } }
        'Auto' { Invoke-Auto }
    }
} catch {
    SayErr ('Terjadi kesalahan tak terduga: ' + $_.Exception.Message)
    $script:RC = 9
}
exit $script:RC
