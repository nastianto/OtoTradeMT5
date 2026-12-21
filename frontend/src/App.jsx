import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { apiGet, apiPost, wsUrl } from './api.js'

// ------------------------------------------------------------------ formatting
const moneyFmt = new Intl.NumberFormat('en-US', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})
const compactFmt = new Intl.NumberFormat('en-US', { notation: 'compact', maximumFractionDigits: 1 })

function money(value, currency = '$') {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—'
  const n = Number(value)
  return `${n < 0 ? '-' : ''}${currency}${moneyFmt.format(Math.abs(n))}`
}

function signedMoney(value) {
  if (value === null || value === undefined) return '—'
  const n = Number(value)
  return `${n > 0 ? '+' : n < 0 ? '-' : ''}$${moneyFmt.format(Math.abs(n))}`
}

function num(value, digits = 2) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—'
  return Number(value).toFixed(digits)
}

function price(value, digits = 5) {
  if (value === null || value === undefined || Number(value) === 0) return '—'
  return Number(value).toFixed(digits)
}

function pct(value, digits = 1) {
  if (value === null || value === undefined) return '—'
  return `${Number(value).toFixed(digits)}%`
}

function when(iso) {
  if (!iso) return '—'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleString('id-ID', {
    day: '2-digit',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  })
}

function shortWhen(iso) {
  if (!iso) return '—'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleTimeString('id-ID', { hour: '2-digit', minute: '2-digit' })
}

function tone(value) {
  const n = Number(value)
  if (!Number.isFinite(n) || n === 0) return 'flat'
  return n > 0 ? 'up' : 'down'
}

// Kontrol (pause/resume/kill/config) hanya diizinkan dari mesin lokal.
// Backend juga menolak POST /api dari non-loopback dengan 403.
const LOCAL_ACCESS = (() => {
  const host = window.location.hostname
  return host === 'localhost' || host === '127.0.0.1' || host === '::1' || host === '[::1]'
})()

// ------------------------------------------------------------------ primitives
function Pill({ children, color = 'gray', title }) {
  return (
    <span className={`pill pill-${color}`} title={title}>
      {children}
    </span>
  )
}

function Card({ title, subtitle, action, children, className = '' }) {
  return (
    <section className={`card ${className}`}>
      {(title || action) && (
        <div className="card-head">
          <div>
            {title && <h2>{title}</h2>}
            {subtitle && <p className="subtitle">{subtitle}</p>}
          </div>
          {action}
        </div>
      )}
      {children}
    </section>
  )
}

function Kpi({ label, value, sub, valueTone = '' }) {
  return (
    <div className="kpi">
      <span className="kpi-label">{label}</span>
      <strong className={`kpi-value ${valueTone}`}>{value}</strong>
      {sub ? <span className="kpi-sub">{sub}</span> : null}
    </div>
  )
}

function Sparkline({ points }) {
  if (!points || points.length < 2) {
    return <div className="empty">Belum ada snapshot equity. Tunggu satu menit.</div>
  }
  const values = points.map((p) => Number(p.equity) || 0)
  const min = Math.min(...values)
  const max = Math.max(...values)
  const span = max - min || Math.max(1, max * 0.0001)
  const w = 900
  const h = 240
  const pad = 10
  const coords = values.map((v, i) => {
    const x = pad + (i / Math.max(1, values.length - 1)) * (w - pad * 2)
    const y = pad + (1 - (v - min) / span) * (h - pad * 2)
    return [x, y]
  })
  const line = coords.map(([x, y], i) => `${i ? 'L' : 'M'}${x.toFixed(1)},${y.toFixed(1)}`).join(' ')
  const area = `${line} L${coords.at(-1)[0].toFixed(1)},${h - pad} L${coords[0][0].toFixed(1)},${h - pad} Z`
  const last = values.at(-1)
  const first = values[0]
  const change = last - first
  return (
    <div className="spark-wrap">
      <div className="spark-meta">
        <span className="muted">30–60 menit terakhir</span>
        <span className={tone(change)}>
          {change >= 0 ? '+' : ''}
          {moneyFmt.format(change)} ({pct((change / (first || 1)) * 100, 2)})
        </span>
      </div>
      <svg viewBox={`0 0 ${w} ${h}`} preserveAspectRatio="none" className="spark-svg" role="img">
        <defs>
          <linearGradient id="eqGradient" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#38bdf8" stopOpacity="0.35" />
            <stop offset="100%" stopColor="#38bdf8" stopOpacity="0" />
          </linearGradient>
        </defs>
        <path d={area} fill="url(#eqGradient)" />
        <path d={line} fill="none" stroke="#38bdf8" strokeWidth="2" vectorEffect="non-scaling-stroke" />
      </svg>
      <div className="spark-axis">
        <span>min {moneyFmt.format(min)}</span>
        <span>max {moneyFmt.format(max)}</span>
      </div>
    </div>
  )
}

function DecisionBadge({ value }) {
  const color = value === 'BUY' ? 'green' : value === 'SELL' ? 'red' : value === 'WAIT' ? 'amber' : 'gray'
  return <Pill color={color}>{value || '—'}</Pill>
}

function LevelBadge({ level }) {
  const map = { error: 'red', warning: 'amber', trade: 'green', info: 'blue' }
  return <Pill color={map[level] || 'gray'}>{level || 'info'}</Pill>
}

function Empty({ children }) {
  return <div className="empty">{children}</div>
}

// ------------------------------------------------------------------ main
export default function App() {
  const [tab, setTab] = useState('overview')
  const [status, setStatus] = useState(null)
  const [config, setConfig] = useState(null)
  const [lists, setLists] = useState({
    trades: [],
    positions: [],
    decisions: [],
    briefs: [],
    events: [],
    orders: [],
    equity: [],
    symbols: [],
    agents: [],
    news: null,
    usage: null,
    memory: null,
  })
  const [selected, setSelected] = useState(null)
  const [detail, setDetail] = useState(null)
  const [busy, setBusy] = useState('')
  const [toast, setToast] = useState(null)
  const [error, setError] = useState('')
  const toastTimer = useRef(null)

  const notify = useCallback((message, color = 'blue') => {
    setToast({ message, color })
    if (toastTimer.current) clearTimeout(toastTimer.current)
    toastTimer.current = setTimeout(() => setToast(null), 5000)
  }, [])

  const loadStatus = useCallback(async () => {
    try {
      const data = await apiGet('/api/status')
      setStatus(data)
      setError('')
    } catch (exc) {
      setError(exc.message)
    }
  }, [])

  const loadLists = useCallback(async () => {
    const safe = async (path, fallback) => {
      try {
        return await apiGet(path)
      } catch {
        return fallback
      }
    }
    const [trades, positions, decisions, briefs, events, orders, equity, symbols, agents, news, usage, cfg, memory] =
      await Promise.all([
        safe('/api/trades?limit=150', { trades: [] }),
        safe('/api/positions', { positions: [] }),
        safe('/api/decisions?limit=80', { decisions: [] }),
        safe('/api/briefs?limit=40', { briefs: [] }),
        safe('/api/events?limit=120', { events: [] }),
        safe('/api/orders?limit=80', { orders: [] }),
        safe('/api/equity?limit=360', { equity: [] }),
        safe('/api/symbols', { symbols: [] }),
        safe('/api/agents', { agents: [], llm: null }),
        safe('/api/news', { items: [], calendar: [], status: {} }),
        safe('/api/usage', { usage: [], llm: null }),
        safe('/api/config', null),
        safe('/api/memory', { memory: [], summary: {}, learning: {} }),
      ])
    setLists({
      trades: trades.trades || [],
      positions: positions.positions || [],
      decisions: decisions.decisions || [],
      briefs: briefs.briefs || [],
      events: events.events || [],
      orders: orders.orders || [],
      equity: equity.equity || [],
      symbols: symbols.symbols || [],
      agents: agents.agents || [],
      news,
      usage,
      memory,
    })
    if (cfg) setConfig(cfg)
  }, [])

  useEffect(() => {
    loadStatus()
    loadLists()
    const statusTimer = setInterval(loadStatus, 5000)
    const listTimer = setInterval(loadLists, 2000)
    return () => {
      clearInterval(statusTimer)
      clearInterval(listTimer)
    }
  }, [loadStatus, loadLists])

  useEffect(() => {
    let socket = null
    let retry = null
    let closed = false
    const connect = () => {
      if (closed) return
      try {
        socket = new WebSocket(wsUrl('/api/ws'))
        socket.onmessage = (event) => {
          try {
            const payload = JSON.parse(event.data)
            if (payload && !payload.error) {
              setStatus(payload)
              setError('')
            }
          } catch {
            /* ignore malformed frame */
          }
        }
        socket.onclose = () => {
          if (!closed) retry = setTimeout(connect, 4000)
        }
        socket.onerror = () => socket?.close()
      } catch {
        retry = setTimeout(connect, 6000)
      }
    }
    connect()
    return () => {
      closed = true
      if (retry) clearTimeout(retry)
      socket?.close()
    }
  }, [])

  useEffect(() => {
    if (!selected) {
      setDetail(null)
      return
    }
    let alive = true
    apiGet(`/api/symbols/${selected}`)
      .then((data) => {
        if (alive) setDetail(data)
      })
      .catch((exc) => {
        if (alive) notify(exc.message, 'red')
      })
    return () => {
      alive = false
    }
  }, [selected, notify])

  const control = useCallback(
    async (action, needsConfirm = false, extra = {}) => {
      if (!LOCAL_ACCESS) {
        notify('Kontrol hanya tersedia dari mesin lokal (localhost).', 'red')
        return
      }
      const labels = {
        pause: 'Hentikan entry baru?',
        resume: 'Lanjutkan trading?',
        scan: 'Jalankan analisa manual semua simbol? Ini memakai kuota LLM.',
        closeall: 'Tutup SEMUA posisi sekarang?',
        kill: 'Aktifkan kill switch dan tutup semua posisi?',
        hold: 'Bekukan manajemen posisi ini?',
        holdall: 'Bekukan manajemen SEMUA posisi terbuka?',
        resetdaily: 'Reset limit harian (trades/decisions/LLM) ke 0? Riwayat tetap tersimpan.',
        telegram_test: 'Kirim pesan tes ke Telegram?',
      }
      if (needsConfirm && !window.confirm(labels[action] || `Jalankan ${action}?`)) return
      setBusy(action)
      try {
        const q = new URLSearchParams()
        if (needsConfirm) q.set('confirm', 'true')
        if (extra.ticket != null) q.set('ticket', String(extra.ticket))
        if (extra.state != null) q.set('state', String(extra.state))
        const suffix = q.toString() ? `?${q.toString()}` : ''
        const response = await apiPost(`/api/control/${action}${suffix}`)
        notify(`Aksi ${action} selesai.`, 'green')
        if (response?.results) {
          const lines = response.results
            .map((r) => `${r.symbol || ''}: ${r.status || ''}${r.score != null ? ` (${r.score})` : ''}`)
            .join(' · ')
          if (lines) notify(lines, 'blue')
        }
      } catch (exc) {
        notify(exc.message, 'red')
      } finally {
        setBusy('')
        loadStatus()
        loadLists()
      }
    },
    [loadStatus, loadLists, notify],
  )

  const stats = status?.stats || {}
  const terminal = status?.terminal || {}
  const account = status?.account || {}
  const controlsDisabled = !LOCAL_ACCESS || !!busy
  const equityPoints = lists.equity
  const openPositions = lists.symbols.length
    ? lists.symbols
    : []

  const tabs = useMemo(
    () => [
      ['overview', 'Overview'],
      ['signals', `Sinyal (${lists.decisions.length})`],
      ['trades', `Trade (${lists.trades.length})`],
      ['market', 'Market & News'],
      ['entry', 'Kondisi masuk'],
      ['agents', 'AI Agents'],
      ['events', 'Log'],
      ['config', 'Config'],
    ],
    [lists.decisions.length, lists.trades.length],
  )

  if (!status) {
    return (
      <div className="boot">
        <div className="boot-logo">OT</div>
        <h1>OtoTrade MT5</h1>
        <p>{error ? `Gagal terhubung ke backend: ${error}` : 'Menghubungkan ke engine trading…'}</p>
        {error && (
          <button className="btn" onClick={loadStatus}>
            Coba lagi
          </button>
        )}
      </div>
    )
  }

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <div className="logo">OT</div>
          <div>
            <h1>OtoTrade MT5</h1>
            <p>Research → Portfolio Manager → Executor</p>
          </div>
        </div>
        <div className="topbar-badges">
          <Pill color={status.mode === 'live' ? 'red' : status.mode === 'demo' ? 'blue' : 'gray'}>
            {String(status.mode || '').toUpperCase()}
          </Pill>
          <Pill color={status.auto_execute ? 'green' : 'gray'}>
            AUTO {status.auto_execute ? 'ON' : 'OFF'}
          </Pill>
          <Pill color={status.paused ? 'amber' : 'green'}>
            {status.paused ? 'PAUSED' : 'RUNNING'}
          </Pill>
          {status.kill_switch && <Pill color="red">KILL SWITCH</Pill>}
          {status.demo_permissive?.active && <Pill color="red">DEMO PERMISSIVE</Pill>}
          {status.demo_force_entry?.active && <Pill color="amber">ENTRY PAKSA UJI</Pill>}
          <Pill color={terminal.connected ? 'green' : 'red'}>
            {terminal.connected ? 'MT5 CONNECTED' : 'MT5 OFFLINE'}
          </Pill>
        </div>
      </header>

      {status.mode !== 'paper' && !terminal.trade_allowed && (
        <div className="banner banner-red">
          <strong>AutoTrading MT5 masih OFF.</strong>
          <span>
            Buka terminal MetaTrader 5, klik tombol <b>Algo Trading</b> sampai hijau. Selama OFF,
            semua order demo/live akan ditolak oleh risk engine.
          </span>
        </div>
      )}
      {status.demo_force_entry?.active && (
        <div className="banner banner-amber">
          <strong>🚨 ENTRY PAKSA UJI AKTIF — EV GATE DILEWATI DI AKUN DEMO.</strong>
          <span>
            Jalur ini membuka maksimal satu posisi demo dengan lot minimum untuk membuktikan
            eksekusi bisa berjalan. Ini <b>BUKAN sinyal strategi</b> dan bukan bukti edge.
            Order ditandai <code>FORCED-DEMO</code> dan trade ditandai <code>demo_force_entry</code>.
            Matikan dengan <code>DEMO_FORCE_ENTRY=0</code>.
          </span>
        </div>
      )}
      {status.demo_force_entry?.requested && !status.demo_force_entry?.active && (
        <div className="banner banner-red">
          <strong>Entry paksa uji ditolak.</strong>
          <span>{status.demo_force_entry.reason}</span>
        </div>
      )}
      {!terminal.connected && (
        <div className="banner banner-red">
          <strong>Terminal MT5 tidak terhubung.</strong>
          <span>Pastikan MetaTrader 5 berjalan dan login ke akun demo. Engine akan mencoba reconnect.</span>
        </div>
      )}
      {status.kill_switch && (
        <div className="banner banner-red">
          <strong>Kill switch aktif.</strong>
          <span>Semua entry dihentikan. Periksa kerugian, lalu tekan Resume / Unkill setelah evaluasi.</span>
        </div>
      )}
      {status.demo_permissive?.active && (
        <div className="banner banner-red">
          <strong>⚠️ MODE UJI DEMO_PERMISSIVE AKTIF — BUKAN STRATEGI TERVALIDASI.</strong>
          <span>
            Gate kualitas strategi sengaja dilonggarkan: tahap 4 (trigger M1) opsional,
            skor minimum {status.demo_permissive.min_candidate_score}, confidence minimum{' '}
            {status.demo_permissive.min_brief_confidence}. Hasil riset sebelumnya menunjukkan EV negatif;
            jangan menyimpulkan edge dari mode ini. Trade dari mode ini diberi penanda dan tidak masuk
            memori pelajaran. Matikan dengan <code>demo_permissive: false</code> di config/agents.yaml
            atau <code>DEMO_PERMISSIVE=0</code>, lalu restart.
          </span>
        </div>
      )}
      {status.demo_permissive?.requested && !status.demo_permissive?.active && (
        <div className="banner banner-amber">
          <strong>Mode uji demo_permissive ditolak.</strong>
          <span>{status.demo_permissive.reason}</span>
        </div>
      )}
      {!LOCAL_ACCESS && (
        <div className="banner banner-amber">
          <strong>Mode baca-saja dari LAN.</strong>
          <span>
            Dashboard dibuka dari <b>{window.location.host}</b>. Pause/Resume/Kill dan perubahan
            config hanya bisa dilakukan dari mesin lokal (<code>http://127.0.0.1:8010</code>);
            tombol kontrol dinonaktifkan.
          </span>
        </div>
      )}
      {status.last_error && !terminal.connected && (
        <div className="banner banner-amber">
          <strong>Engine note.</strong>
          <span>{status.last_error}</span>
        </div>
      )}

      <div className="controls">
        <button
          className={`btn ${status.paused ? 'btn-green' : 'btn-amber'}`}
          onClick={() => control(status.paused ? 'resume' : 'pause')}
          disabled={controlsDisabled}
        >
          {status.paused ? '▶ Resume' : '⏸ Pause'}
        </button>
        <button className="btn" onClick={() => control('scan', true)} disabled={controlsDisabled}>
          🔍 Scan now
        </button>
        <button className="btn" onClick={() => control('telegram_test')} disabled={controlsDisabled}>
          ✈ Telegram test
        </button>
        <a className="btn" href="/virtual-office.html" target="_blank" rel="noreferrer">
          🏛 Virtual Office 3D
        </a>
        <button className="btn btn-red" onClick={() => control('closeall', true)} disabled={controlsDisabled}>
          ✖ Close all
        </button>
        <button className="btn btn-red" onClick={() => control('kill', true)} disabled={controlsDisabled}>
          Kill switch
        </button>
        <button className={`btn ${status.hold_all ? 'btn-amber' : ''}`} onClick={() => control('holdall', true, { state: !status.hold_all })} disabled={controlsDisabled}>
          {status.hold_all ? 'Release all' : 'Hold all'}
        </button>
        <button className="btn btn-amber" onClick={() => control('resetdaily', true)} disabled={controlsDisabled}>
          Reset limit harian
        </button>
        <span className="spacer" />
        <span className="sync-note">
          Monitoring {status.last_monitor ? shortWhen(status.last_monitor) : '—'} · Scan{' '}
          {status.last_scan ? shortWhen(status.last_scan) : '—'}
        </span>
        <button className="btn btn-ghost" onClick={() => { loadStatus(); loadLists() }}>
          ⟳
        </button>
      </div>

      {toast && <div className={`toast toast-${toast.color}`}>{toast.message}</div>}

      <nav className="tabs">
        {tabs.map(([key, label]) => (
          <button key={key} className={tab === key ? 'tab active' : 'tab'} onClick={() => setTab(key)}>
            {label}
          </button>
        ))}
      </nav>

      <main>
        {tab === 'overview' && (
          <Overview
            status={status}
            stats={stats}
            lists={lists}
            equityPoints={equityPoints}
            onSelectSymbol={setSelected}
          />
        )}
        {tab === 'signals' && <Signals decisions={lists.decisions} briefs={lists.briefs} />}
        {tab === 'trades' && <Trades trades={lists.trades} orders={lists.orders} positions={lists.positions} events={lists.events} memory={lists.memory} control={control} busy={busy} />}
        {tab === 'market' && (
          <Market lists={lists} onSelectSymbol={setSelected} selected={selected} detail={detail} onClose={() => setSelected(null)} />
        )}
        {tab === 'entry' && <EntryConditions />}
        {tab === 'agents' && <Agents agents={lists.agents} usage={lists.usage} status={status} config={config} />}
        {tab === 'events' && <Events events={lists.events} />}
        {tab === 'config' && <Config config={config} status={status} onReload={() => { loadLists(); loadStatus() }} />}
      </main>

      {selected && detail && (
        <SymbolModal detail={detail} onClose={() => setSelected(null)} />
      )}

      <footer>
        <span>
          Demo / paper only. Tidak ada jaminan profit. LLM tidak pernah mengirim order langsung —
          semua eksekusi lewat risk engine deterministik.
        </span>
        <span>API {status.mode} · build v0.1.0</span>
      </footer>
    </div>
  )
}

// ------------------------------------------------------------------ overview
function Overview({ status, stats, lists, equityPoints, onSelectSymbol }) {
  const positions = lists.positions || []
  const latest = lists.decisions.slice(0, 6)
  const closePosition = async (ticket) => {
    if (!LOCAL_ACCESS) { alert('Menutup posisi hanya bisa dari mesin lokal (localhost).'); return }
    if (!window.confirm('Tutup posisi #' + ticket + '?')) return
    try { await apiPost('/api/control/close?ticket=' + ticket, {})
      const d = await apiGet('/api/trades?limit=150'); /* noop */
    } catch (e) { alert(e.message) }
  }
  return (
    <div className="stack">
      <div className="kpi-grid">
        <Kpi label="Balance" value={money(stats.balance)} sub={status.account?.currency || 'USD'} />
        <Kpi label="Equity" value={money(stats.equity)} sub={`free ${money(status.account?.margin_free)}`} />
        <Kpi
          label="Open PnL"
          value={signedMoney(stats.open_pnl)}
          valueTone={tone(stats.open_pnl)}
          sub={`${status.open_trades} posisi`}
        />
        <Kpi
          label="Today PnL"
          value={signedMoney(stats.closed_pnl_today)}
          valueTone={tone(stats.closed_pnl_today)}
          sub={`${stats.trades_today} entry · W${stats.wins_today}/L${stats.losses_today}`}
        />
        <Kpi label="Win rate" value={pct(stats.win_rate)} sub={`${stats.total_wins}W / ${stats.total_losses}L`} />
        <Kpi label="Profit factor" value={num(stats.profit_factor)} sub={`avg ${num(stats.avg_r)}R`} />
        <Kpi
          label="Max drawdown"
          value={pct(stats.max_drawdown_pct)}
          valueTone={stats.max_drawdown_pct > 3 ? 'down' : ''}
          sub="rolling 7 hari"
        />
        <Kpi
          label="Daily loss"
          value={pct(stats.daily_loss_pct)}
          valueTone={stats.daily_loss_pct > 1.5 ? 'down' : ''}
          sub="limit 2.5%"
        />
      </div>

      <div className="card">
        <div className="card-head">
          <h3>Posisi Terbuka (Realtime)</h3>
          <span className="muted">{positions.length} posisi</span>
        </div>
        {positions.length === 0 ? (
          <div className="empty">Tidak ada posisi terbuka.</div>
        ) : (
          <div className="stack">
            {positions.map((p) => {
              const reason = (lists.decisions || []).find((d) => d.symbol === p.symbol && (d.decision === 'BUY' || d.decision === 'SELL'))
              const pnl = Number(p.profit || 0)
              return (
                <div key={p.ticket} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '8px 0', borderBottom: '1px solid rgba(255,255,255,.06)' }}>
                  <div>
                    <strong>{p.symbol}</strong> <span className="muted">{p.side} {p.volume} lot</span>
                    {p.strategy_mode ? <Pill color="red">{p.strategy_mode}</Pill> : null}
                    <div className="muted" style={{ fontSize: 12 }}>
                      Entry {price(p.price_open)} -&gt; {price(p.price_current)} | SL {price(p.sl)} | TP {price(p.tp)}
                    </div>
                    {reason && <div className="muted" style={{ fontSize: 12, marginTop: 4 }}>Alasan: {reason.thesis || reason.rationale}</div>}
                  </div>
                  <div style={{ textAlign: 'right' }}>
                    <div className={pnl >= 0 ? 'up' : 'down'} style={{ fontWeight: 700 }}>{signedMoney(pnl)}</div>
                    <button onClick={() => closePosition(p.ticket)} disabled={!LOCAL_ACCESS} style={{ marginTop: 4, padding: '4px 8px', fontSize: 12 }}>Tutup</button>
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>

      <div className="grid two">
        <Card
          title="Equity curve"
          subtitle="Snapshot otomatis setiap 60 detik"
          className="span-2"
        >
          <Sparkline points={equityPoints} />
        </Card>
        <Card title="Engine" subtitle="Status internal">
          <ul className="kv">
            <li><span>Terminal</span><b className={status.terminal.connected ? 'up' : 'down'}>{status.terminal.connected ? 'connected' : 'offline'}</b></li>
            <li><span>AutoTrading</span><b className={status.terminal.trade_allowed ? 'up' : 'down'}>{status.terminal.trade_allowed ? 'ON' : 'OFF'}</b></li>
            <li><span>Server offset</span><b>UTC{status.terminal.server_offset_seconds >= 0 ? '+' : ''}{Math.round(status.terminal.server_offset_seconds / 3600)}h</b></li>
            <li><span>LLM calls</span><b>{status.llm?.calls_today ?? 0} / {status.llm?.max_calls_per_day ?? 0}</b></li>
            <li><span>Scheduler</span><b className={status.scheduler_running ? 'up' : 'down'}>{status.scheduler_running ? 'running' : 'stopped'}</b></li>
            <li><span>Last scan</span><b>{status.last_scan ? shortWhen(status.last_scan) : '—'}</b></li>
          </ul>
          <div className="pipeline">
            {Object.entries(status.pipelines || {}).map(([sym, note]) => (
              <div key={sym} className="pipeline-row">
                <span>{sym}</span><small>{note}</small>
              </div>
            ))}
          </div>
        </Card>
      </div>

      <Card
        title="Posisi terbuka"
        subtitle={`${positions.length} posisi tercatat · ${status.open_trades} di engine`}
        action={<Pill color={positions.length ? 'green' : 'gray'}>{positions.length} open</Pill>}
      >
        {positions.length === 0 ? (
          <Empty>Tidak ada posisi terbuka. Engine akan entry saat ada setup yang lolos semua gate.</Empty>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Ticket</th><th>Symbol</th><th>Side</th><th>Vol</th><th>Entry</th>
                  <th>SL</th><th>TP</th><th>PnL</th><th>R</th><th>Dibuka</th>
                </tr>
              </thead>
              <tbody>
                {positions.map((t) => (
                  <tr key={t.id}>
                    <td className="mono">{t.ticket}</td>
                    <td><b>{t.symbol}</b></td>
                    <td><DecisionBadge value={t.side} /></td>
                    <td className="mono">{num(t.remaining_volume || t.volume, 2)}</td>
                    <td className="mono">{price(t.entry_price, 5)}</td>
                    <td className="mono">{price(t.sl, 5)}</td>
                    <td className="mono">{price(t.tp, 5)}</td>
                    <td className={`mono ${tone(t.profit)}`}>{signedMoney(t.profit)}</td>
                    <td className={`mono ${tone(t.r_multiple)}`}>{num(t.r_multiple)}</td>
                    <td className="muted">{when(t.opened_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <div className="two-col">
        <Card title="Sinyal terbaru" subtitle="Keputusan Agent 2 setelah validasi risiko">
          {latest.length === 0 ? <Empty>Belum ada keputusan. Tunggu scan otomatis atau tekan Scan.</Empty> : (
            <div className="feed">
              {latest.map((d) => (
                <div key={d.id} className="feed-item">
                  <div className="feed-line">
                    <DecisionBadge value={d.decision} />
                    <b>{d.symbol}</b>
                    <span className="muted">conf {num(d.confidence)}</span>
                    <Pill color={d.risk_approved ? 'green' : 'gray'}>
                      {d.risk_approved ? `RISK OK · ${num(d.risk_lot, 2)} lot` : 'RISK REJECT'}
                    </Pill>
                    <span className="spacer" />
                    <span className="muted">{when(d.created_at)}</span>
                  </div>
                  <p>{d.thesis || '—'}</p>
                  {!d.risk_approved && d.risk_reasons?.length > 0 && (
                    <small className="down">{d.risk_reasons.join(' · ')}</small>
                  )}
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card title="Watchlist" subtitle="Klik simbol untuk detail multi-timeframe">
          <div className="symbol-grid">
            {lists.symbols.map((s) => (
              <button key={s.symbol} className="symbol-card" onClick={() => onSelectSymbol(s.symbol)}>
                <div className="symbol-head">
                  <b>{s.symbol}</b>
                  <Pill color={s.spread_points != null && s.spread_points <= s.max_spread_points ? 'green' : 'amber'}>
                    {s.spread_points != null ? `${num(s.spread_points, 1)} pts` : '—'}
                  </Pill>
                </div>
                <div className="symbol-price">{price(s.bid, s.digits)} / {price(s.ask, s.digits)}</div>
                <div className="symbol-meta">
                  <span>{s.cluster}</span>
                  <span>RR ≥ {s.min_rr}</span>
                  <span>risk {s.risk_pct}%</span>
                </div>
              </button>
            ))}
          </div>
        </Card>
      </div>
    </div>
  )
}

// ------------------------------------------------------------------ signals
function Signals({ decisions, briefs }) {
  return (
    <div className="stack">
      <Card title="Keputusan Agent 2" subtitle="Portfolio manager + hard risk checks">
        {decisions.length === 0 ? <Empty>Belum ada keputusan.</Empty> : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Waktu</th><th>Symbol</th><th>Decision</th><th>Conf</th><th>Risk</th>
                  <th>Lot</th><th>RR</th><th>Thesis</th>
                </tr>
              </thead>
              <tbody>
                {decisions.map((d) => {
                  const rr = d.payload?.rr ?? d.payload?.take_profits?.[0]?.price
                  return (
                    <tr key={d.id}>
                      <td className="muted">{when(d.created_at)}</td>
                      <td><b>{d.symbol}</b></td>
                      <td><DecisionBadge value={d.decision} /></td>
                      <td className="mono">{num(d.confidence)}</td>
                      <td>
                        <Pill color={d.risk_approved ? 'green' : 'red'}>
                          {d.risk_approved ? `OK ${num(d.risk_lot, 2)}` : 'REJECT'}
                        </Pill>
                      </td>
                      <td className="mono">{d.risk_lot ? num(d.risk_lot, 2) : '—'}</td>
                      <td className="mono">{rr != null ? num(rr) : '—'}</td>
                      <td className="thesis">
                        {d.thesis || '—'}
                        {!d.risk_approved && d.risk_reasons?.length > 0 && (
                          <div className="reasons">↳ {d.risk_reasons.join(' · ')}</div>
                        )}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Card title="Riset Agent 1" subtitle="Market brief multi-timeframe + fundamental">
        {briefs.length === 0 ? <Empty>Belum ada brief.</Empty> : (
          <div className="brief-grid">
            {briefs.map((b) => (
              <article key={b.id} className="brief">
                <div className="brief-head">
                  <b>{b.symbol}</b>
                  <Pill color={b.bias === 'bullish' ? 'green' : b.bias === 'bearish' ? 'red' : 'gray'}>
                    {b.bias}
                  </Pill>
                  <span className="muted">conf {num(b.confidence)}</span>
                  <span className="spacer" />
                  <span className="muted">{when(b.created_at)}</span>
                </div>
                <div className="brief-meta">
                  <span>regime: {b.regime}</span>
                  {b.payload?.scenarios?.length > 0 && <span>{b.payload.scenarios.length} scenario</span>}
                </div>
                <p>{b.narrative || '—'}</p>
                {b.payload?.key_levels && (
                  <div className="levels">
                    <span>support: {Object.values(b.payload.key_levels).flat().filter(Boolean).slice(0, 3).map((x) => num(x, 5)).join(' · ') || '—'}</span>
                  </div>
                )}
              </article>
            ))}
          </div>
        )}
      </Card>
    </div>
  )
}

// ------------------------------------------------------------------ trades
function Trades({ trades, orders, positions = [], events = [], memory = null, control, busy = '' }) {
  const closed = trades.filter((t) => t.status === 'closed')
  const openTrades = trades.filter((t) => t.status === 'open')
  const wins = closed.filter((t) => t.profit > 0).length
  const posByTicket = {}
  for (const p of positions || []) posByTicket[p.ticket] = p
  const mgmtEvents = (events || []).filter((e) =>
    /trailing|BE aktif|partial tp|invalidation|time_stop/i.test(String(e.message || ''))
  ).slice(0, 25)

  // Ringkasan per sesi (buy/sell + PnL)
  const sessionSummary = (() => {
    const buckets = {}
    for (const t of closed) {
      const d = new Date(t.opened_at)
      const h = d.getUTCHours()
      let sess = 'closed'
      if (h >= 0 && h < 7) sess = 'asian'
      else if (h >= 7 && h < 12) sess = 'london'
      else if (h >= 12 && h < 16) sess = 'london_ny'
      else if (h >= 16 && h < 21) sess = 'newyork'
      if (!buckets[sess]) buckets[sess] = { session: sess, buy: 0, sell: 0, pnl: 0, wins: 0, total: 0 }
      const b = buckets[sess]
      b.total += 1
      if (t.side === 'BUY') b.buy += 1; else b.sell += 1
      b.pnl += Number(t.profit || 0)
      if (t.profit > 0) b.wins += 1
    }
    return Object.values(buckets).sort((a, b) => b.total - a.total)
  })()
  return (
    <div className="stack">
      <div className="kpi-grid four">
        <Kpi label="Total trade" value={trades.length} />
        <Kpi label="Closed" value={closed.length} />
        <Kpi label="Wins" value={wins} valueTone="up" />
        <Kpi label="Losses" value={closed.length - wins} valueTone="down" />
      </div>

      <Card title="Ringkasan per sesi" subtitle="Tipe posisi (Buy/Sell) dan profit/loss per sesi trading">
        {sessionSummary.length === 0 ? <Empty>Belum ada trade tertutup.</Empty> : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Sesi</th><th>Total</th><th>Buy</th><th>Sell</th><th>Wins</th><th>Win rate</th><th>PnL</th></tr>
              </thead>
              <tbody>
                {sessionSummary.map((s) => (
                  <tr key={s.session}>
                    <td><b>{s.session}</b></td>
                    <td className="mono">{s.total}</td>
                    <td className="mono up">{s.buy}</td>
                    <td className="mono down">{s.sell}</td>
                    <td className="mono">{s.wins}</td>
                    <td className="mono">{s.total ? ((s.wins / s.total) * 100).toFixed(0) : 0}%</td>
                    <td className={`mono ${tone(s.pnl)}`}>{signedMoney(s.pnl)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Card title="Belajar dari trade sebelumnya" subtitle="Win rate, streak, dan pelajaran per simbol/pola — dipakai untuk menahan & menyesuaikan entry berikutnya">
        {memory?.knowledge?.version ? (
          <div className="muted" style={{ fontSize: '.78rem', marginBottom: 10 }}>
            📚 Knowledge v{memory.knowledge.version} · update {String(memory.knowledge.updated_at || '').replace('T', ' ').slice(0, 19)} UTC · {memory.knowledge.total} trade · WR {(Number(memory.knowledge.win_rate) * 100).toFixed(0)}% · PnL {signedMoney(memory.knowledge.pnl)}
          </div>
        ) : null}
        {!memory?.learning?.symbols || Object.keys(memory.learning.symbols).length === 0 ? (
          <Empty>Belum ada data pembelajaran. Trade yang tertutup akan otomatis dicatat.</Empty>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Simbol</th><th>N</th><th>Win rate</th><th>Avg R</th><th>PnL</th><th>Streak</th><th>Status</th><th>Pelajaran</th></tr>
              </thead>
              <tbody>
                {Object.entries(memory.learning.symbols).sort((a, b) => b[1].pnl - a[1].pnl).map(([sym, s]) => (
                  <tr key={sym}>
                    <td><b>{sym}</b></td>
                    <td className="mono">{s.n}</td>
                    <td className="mono">{(s.win_rate * 100).toFixed(0)}%</td>
                    <td className={`mono ${tone(s.avg_r)}`}>{s.avg_r >= 0 ? '+' : ''}{s.avg_r}</td>
                    <td className={`mono ${tone(s.pnl)}`}>{signedMoney(s.pnl)}</td>
                    <td className="mono">{s.last || '-'}</td>
                    <td>{s.cooldown ? <span className="badge" style={{ background: 'rgba(239,68,68,.15)', borderColor: 'rgba(239,68,68,.4)', color: '#f87171' }}>cooldown</span> : <span className="badge">aktif</span>}</td>
                    <td className="muted" style={{ maxWidth: 360, fontSize: '.78rem' }}>{s.lesson}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {memory?.learning?.patterns && Object.keys(memory.learning.patterns).length > 0 && (
          <div className="table-wrap" style={{ marginTop: 12 }}>
            <table>
              <thead>
                <tr><th>Pola setup</th><th>N</th><th>Win rate</th><th>Avg R</th><th>PnL</th><th>Evaluasi</th></tr>
              </thead>
              <tbody>
                {Object.entries(memory.learning.patterns).sort((a, b) => b[1].win_rate - a[1].win_rate).map(([tag, p]) => (
                  <tr key={tag}>
                    <td><b>{tag}</b></td>
                    <td className="mono">{p.n}</td>
                    <td className="mono">{(p.win_rate * 100).toFixed(0)}%</td>
                    <td className={`mono ${tone(p.avg_r)}`}>{p.avg_r >= 0 ? '+' : ''}{p.avg_r}</td>
                    <td className={`mono ${tone(p.pnl)}`}>{signedMoney(p.pnl)}</td>
                    <td className="muted" style={{ fontSize: '.78rem' }}>
                      {p.win_rate >= 0.6 ? 'dorong' : p.win_rate <= 0.4 ? 'tekan' : 'netral'}
                      {p.streak >= 3 ? ` · loss beruntun ${p.streak}` : ''}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Card title="Manajemen posisi terbuka" subtitle="SL awal → SL sekarang, R-now, breakeven, partial, umur (bukti trailing)">
        {openTrades.length === 0 ? <Empty>Tidak ada posisi terbuka.</Empty> : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Symbol</th><th>Side</th><th>Vol</th><th>Entry</th>
                  <th>SL awal</th><th>SL sekarang</th><th>TP</th>
                  <th>R-now</th><th>Floating</th><th>BE</th><th>Partial</th><th>Umur</th><th>Hold</th>
                </tr>
              </thead>
              <tbody>
                {openTrades.map((t) => {
                  const pos = posByTicket[t.ticket]
                  const price = Number(pos?.price_current || t.entry_price || 0)
                  const entry = Number(t.entry_price || 0)
                  const slNow = Number(t.sl || 0)
                  const slInit = Number(t.plan?.stop_loss || t.sl || 0)
                  const tp = Number(t.tp || 0)
                  const riskDist = Math.abs(entry - slInit)
                  const rNow = riskDist > 0 ? ((t.side === 'BUY' ? price - entry : entry - price) / riskDist) : 0
                  const trailDelta = t.side === 'BUY' ? (slNow - slInit) : (slInit - slNow)
                  const ageMin = t.opened_at ? (Date.now() - new Date(t.opened_at).getTime()) / 60000 : 0
                  const floating = Number(pos?.profit ?? (t.side === 'BUY' ? (price - entry) * Number(t.volume || 0) * 100000 : (entry - price) * Number(t.volume || 0) * 100000))
                  return (
                    <tr key={t.id} className="row-open">
                      <td><b>{t.symbol}</b>{t.strategy_mode ? <div className="micro"><Pill color="red">{t.strategy_mode}</Pill></div> : null}</td>
                      <td><DecisionBadge value={t.side} /></td>
                      <td className="mono">{num(t.volume, 2)}</td>
                      <td className="mono">{price(t.entry_price, 5)}</td>
                      <td className="mono">{price(slInit, 5)}</td>
                      <td className="mono">{price(slNow, 5)}{trailDelta !== 0 ? <span className="micro"> ({trailDelta > 0 ? '+' : ''}{num(trailDelta, 5)})</span> : ''}</td>
                      <td className="mono">{price(tp, 5)}</td>
                      <td className={`mono ${tone(rNow)}`}>{num(rNow)}</td>
                      <td className={`mono ${tone(floating)}`}>{signedMoney(floating)}</td>
                      <td>{t.breakeven_done ? <Pill color="green">BE</Pill> : <Pill color="gray">—</Pill>}</td>
                      <td>{t.partial_done ? <Pill color="amber">TP1</Pill> : <Pill color="gray">—</Pill>}</td>
                      <td className="muted">{ageMin.toFixed(0)}m</td>
                      <td>
                        {t.held ? <Pill color="amber">HELD</Pill> : null}
                        <button
                          className={`btn btn-ghost ${t.held ? 'btn-amber' : ''}`}
                          onClick={() => control('hold', false, { ticket: t.ticket, state: !t.held })}
                          disabled={!LOCAL_ACCESS || !!busy}
                          style={{ marginLeft: 4 }}
                        >
                          {t.held ? 'Release' : 'Hold'}
                        </button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Card title="Riwayat trade" subtitle="Semua fill paper/demo beserta hasil R">
        {trades.length === 0 ? <Empty>Belum ada trade.</Empty> : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Dibuka</th><th>Symbol</th><th>Side</th><th>Vol</th><th>Entry</th>
                  <th>Exit</th><th>SL</th><th>TP</th><th>PnL</th><th>R</th>
                  <th>Reason</th><th>Status</th>
                </tr>
              </thead>
              <tbody>
                {trades.map((t) => (
                  <tr key={t.id} className={t.status === 'open' ? 'row-open' : ''}>
                    <td className="muted">{when(t.opened_at)}</td>
                    <td><b>{t.symbol}</b><div className="micro">{t.mode}{t.strategy_mode ? ` · ${t.strategy_mode}` : ''}</div></td>
                    <td><DecisionBadge value={t.side} /></td>
                    <td className="mono">{num(t.volume, 2)}</td>
                    <td className="mono">{price(t.entry_price, 5)}</td>
                    <td className="mono">{t.exit_price ? price(t.exit_price, 5) : '—'}</td>
                    <td className="mono">{price(t.sl, 5)}</td>
                    <td className="mono">{price(t.tp, 5)}</td>
                    <td className={`mono ${tone(t.profit)}`}>{signedMoney(t.profit)}</td>
                    <td className={`mono ${tone(t.r_multiple)}`}>{num(t.r_multiple)}</td>
                    <td className="muted">{t.close_reason || '—'}</td>
                    <td><Pill color={t.status === 'open' ? 'blue' : t.profit > 0 ? 'green' : t.profit < 0 ? 'red' : 'gray'}>{t.status}</Pill></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Card title="Timeline manajemen" subtitle="Trail SL, breakeven, partial TP, invalidation, time stop (audit trail)">
        {mgmtEvents.length === 0 ? <Empty>Belum ada event manajemen.</Empty> : (
          <div className="event-list">
            {mgmtEvents.map((e) => (
              <div key={e.id} className={`event event-${e.level}`}>
                <div className="event-head">
                  <LevelBadge level={e.level} />
                  <span className="micro">{e.source}</span>
                  <span className="spacer" />
                  <span className="muted">{when(e.created_at)}</span>
                </div>
                <p>{e.message}</p>
              </div>
            ))}
          </div>
        )}
      </Card>

      <Card title="Order log" subtitle="Termasuk limit yang pending / ditolak">
        {orders.length === 0 ? <Empty>Belum ada order.</Empty> : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Waktu</th><th>Symbol</th><th>Side</th><th>Type</th><th>Vol</th><th>Price</th><th>Status</th><th>Retcode</th><th>Pesan</th></tr>
              </thead>
              <tbody>
                {orders.map((o) => (
                  <tr key={o.id}>
                    <td className="muted">{when(o.created_at)}</td>
                    <td><b>{o.symbol}</b>{o.strategy_mode ? <div className="micro"><Pill color="red">{o.strategy_mode}</Pill></div> : null}</td>
                    <td><DecisionBadge value={o.side} /></td>
                    <td>{o.order_type}</td>
                    <td className="mono">{num(o.volume, 2)}</td>
                    <td className="mono">{price(o.price, 5)}</td>
                    <td><Pill color={o.status === 'filled' ? 'green' : o.status === 'rejected' ? 'red' : 'amber'}>{o.status}</Pill></td>
                    <td className="mono">{o.retcode ?? '—'}</td>
                    <td className="muted">{o.message || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  )
}

// ------------------------------------------------------------------ market
function Market({ lists, onSelectSymbol, selected, detail, onClose }) {
  return (
    <div className="stack">
      <div className="two-col">
        <Card title="Watchlist" subtitle="Spread real-time dari MT5">
          <div className="symbol-grid">
            {lists.symbols.map((s) => (
              <button
                key={s.symbol}
                className={`symbol-card ${selected === s.symbol ? 'selected' : ''}`}
                onClick={() => onSelectSymbol(s.symbol)}
              >
                <div className="symbol-head">
                  <b>{s.symbol}</b>
                  <Pill color={s.spread_points != null && s.spread_points <= s.max_spread_points ? 'green' : 'amber'}>
                    {s.spread_points != null ? `${num(s.spread_points, 1)} pts` : '—'}
                  </Pill>
                </div>
                <div className="symbol-price">{price(s.bid, s.digits)} / {price(s.ask, s.digits)}</div>
                <div className="symbol-meta">
                  <span>{(s.sessions || []).join(', ')}</span>
                  <span>{s.resolved || '—'}</span>
                </div>
              </button>
            ))}
          </div>
        </Card>
        <Card title="Detail simbol" subtitle={selected || 'Pilih simbol dari watchlist'}>
          {selected && detail ? <SymbolDetail detail={detail} /> : <Empty>Pilih simbol untuk melihat struktur multi-timeframe.</Empty>}
        </Card>
      </div>

      <div className="two-col">
        <Card title="Berita" subtitle={`${lists.news?.items?.length || 0} headline terbaru`}>
          {!lists.news?.items?.length ? <Empty>Tidak ada berita.</Empty> : (
            <div className="news-list">
              {lists.news.items.map((item, idx) => (
                <a key={`${item.url}-${idx}`} className="news-item" href={item.url} target="_blank" rel="noreferrer">
                  <div className="news-head">
                    <Pill color="blue">{item.source}</Pill>
                    <span className="muted">{when(item.published_at)}</span>
                    <span className="spacer" />
                    {(item.currencies || []).map((c) => <Pill key={c} color="gray">{c}</Pill>)}
                  </div>
                  <b>{item.title}</b>
                  {item.summary && <p>{item.summary}</p>}
                </a>
              ))}
            </div>
          )}
        </Card>

        <Card title="Kalender ekonomi" subtitle="High & medium impact, 48 jam">
          {!lists.news?.calendar?.length ? <Empty>Tidak ada event terjadwal.</Empty> : (
            <div className="table-wrap">
              <table>
                <thead><tr><th>Waktu</th><th>Negara</th><th>Event</th><th>Impact</th><th>Forecast</th><th>Actual</th></tr></thead>
                <tbody>
                  {lists.news.calendar.map((event, idx) => (
                    <tr key={idx}>
                      <td className="muted">{when(event.event_time)}</td>
                      <td><b>{event.country}</b></td>
                      <td>{event.title}</td>
                      <td><Pill color={event.impact === 'high' ? 'red' : 'amber'}>{event.impact}</Pill></td>
                      <td className="mono">{event.forecast || '—'}</td>
                      <td className="mono">{event.actual || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {lists.news?.status?.last_refresh && (
            <p className="micro">Refresh: {when(lists.news.status.last_refresh)} · {lists.news.status.news} news · {lists.news.status.calendar} events</p>
          )}
        </Card>
      </div>
    </div>
  )
}

function SymbolDetail({ detail }) {
  const snap = detail.snapshot || {}
  const features = snap.features || {}
  return (
    <div className="symbol-detail">
      {detail.chart && (
        <img className="chart-img" src={`${detail.chart}?t=${Date.now()}`} alt={`${detail.symbol} chart`} />
      )}
      <div className="detail-badges">
        <Pill color="blue">{snap.session || '—'}</Pill>
        <Pill color={snap.session_ok ? 'green' : 'amber'}>{snap.session_ok ? 'session OK' : 'outside session'}</Pill>
        <Pill color="gray">spread {num(snap.spread_points, 1)} pts</Pill>
        <Pill color="gray">DXY {num(snap.dxy?.change_24h_pct, 2)}%</Pill>
        <Pill color="gray">price {price(snap.price, 5)}</Pill>
      </div>
      <div className="tf-grid">
        {Object.entries(features).map(([tf, f]) => (
          <div key={tf} className="tf-card">
            <div className="tf-head"><b>{tf}</b><span className="muted">{f?.trend?.trend || '—'}</span></div>
            <div className="tf-stats">
              <span>RSI {num(f?.rsi14, 1)}</span>
              <span>ADX {num(f?.adx, 1)}</span>
              <span>ATR {num(f?.atr, 5)}</span>
              <span>EMA20 {num(f?.ema20, 5)}</span>
            </div>
            <div className="tf-levels">
              <span className="up">S { (f?.supports || []).slice(0, 3).map((x) => num(x, 5)).join(' · ') || '—'}</span>
              <span className="down">R { (f?.resistances || []).slice(0, 3).map((x) => num(x, 5)).join(' · ') || '—'}</span>
            </div>
          </div>
        ))}
      </div>
      {snap.dxy?.source && (
        <p className="micro">
          USD strength proxy ({snap.dxy.source}) 24h: {num(snap.dxy.change_24h_pct, 2)}%
        </p>
      )}
    </div>
  )
}

// ------------------------------------------------------------------ kondisi masuk (baca-saja)
// Panel ini hanya MEMBACA GET /api/entry-conditions: tidak ada tombol/aksi trading dan
// tidak mengubah aturan bot. Yang ditampilkan adalah BIAYA masuk (spread dibanding ATR M5).
const EC_STATUS = {
  ok: { color: 'green', glyph: '✓' },
  cost_fail: { color: 'amber', glyph: '▲' },
  off_spread: { color: 'amber', glyph: '▲' },
  over_limit: { color: 'red', glyph: '✕' },
  rollover: { color: 'gray', glyph: '◐' },
  closed: { color: 'gray', glyph: '○' },
  no_data: { color: 'gray', glyph: '…' },
  no_symbol: { color: 'red', glyph: '?' },
}
const EC_ORDER = Object.keys(EC_STATUS)
const EC_LEVEL = { 1: '≤ 1× batas = lolos', 2: '1–2× batas', 3: '2–3× batas', 4: '3–5× batas', 5: '> 5× batas' }
const EC_AXIS = [0, 3, 6, 9, 12, 15, 18, 21]

function ecHour(h) {
  return `${String(((h % 24) + 24) % 24).padStart(2, '0')}:00`
}

function ecClock(iso) {
  const d = iso ? new Date(iso) : null
  if (!d || Number.isNaN(d.getTime())) return '—'
  const p = (n) => String(n).padStart(2, '0')
  return `${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`
}

function ecUtc(hours) {
  const n = Number(hours)
  if (!Number.isFinite(n)) return '—'
  return `UTC${n < 0 ? '−' : '+'}${Math.abs(n)}`
}

function ecIn(minutes) {
  if (minutes === null || minutes === undefined) return ''
  if (minutes <= 0) return 'sedang berlangsung'
  const h = Math.floor(minutes / 60)
  const m = minutes % 60
  const parts = []
  if (h) parts.push(`${h} j`)
  if (m || !h) parts.push(`${m} m`)
  return `mulai ${parts.join(' ')} lagi`
}

function ecCellClass(cell) {
  if (cell.state === 'rollover') return 'st-rollover'
  if (cell.state === 'ok' && cell.level) return `lv${cell.level}`
  return 'st-nodata'
}

function ecCellText(symbol, cell, tz) {
  const range = `${ecHour(cell.h)}–${ecHour(cell.h + 1)} ${tz}`
  if (cell.state === 'rollover') return `${symbol} · ${range}: jam rollover broker, bot tidak membuka posisi`
  if (cell.state !== 'ok' || cell.ratio === null || cell.ratio === undefined) {
    return `${symbol} · ${range}: riwayat belum cukup untuk jam ini`
  }
  const share = cell.gate_share === null || cell.gate_share === undefined ? '—' : `${num(cell.gate_share * 100, 0)}%`
  return (
    `${symbol} · ${range}: spread tipikal ${num(cell.spread_pts, 1)} poin ÷ ATR ${num(cell.atr_pts, 0)} poin ` +
    `= ${num(cell.ratio, 3)} (${EC_LEVEL[cell.level] || '—'}); ${share} bar M5 lolos gerbang`
  )
}

function EcStrip({ row, nowHour, tz, onHover }) {
  if (!row.strip) return <span className="muted">—</span>
  const best = row.best?.text ? `, termurah ${row.best.text} ${tz}` : ''
  return (
    <div className="ec-strip" role="img" aria-label={`Biaya masuk per jam untuk ${row.symbol}${best}. Angka lengkap ada di tabel per jam di bawah.`}>
      {row.strip.map((cell) => (
        <span
          key={cell.h}
          className={`ec-cell ${ecCellClass(cell)}${cell.h === nowHour ? ' now' : ''}`}
          title={ecCellText(row.symbol, cell, tz)}
          onMouseEnter={() => onHover({ symbol: row.symbol, cell })}
          onMouseLeave={() => onHover(null)}
        />
      ))}
    </div>
  )
}

function EcHoursTable({ rows, nowHour, tz }) {
  const withStrip = rows.filter((r) => r.strip)
  if (!withStrip.length) return <Empty>Profil jam belum tersedia.</Empty>
  return (
    <div className="table-wrap">
      <table className="ec-hours">
        <caption className="micro">Spread ÷ ATR tipikal per jam {tz}; R = rollover (bot tidak masuk), · = riwayat belum cukup</caption>
        <thead>
          <tr>
            <th>Simbol</th>
            {Array.from({ length: 24 }, (_, h) => (
              <th key={h} className={h === nowHour ? 'now' : ''}>{String(h).padStart(2, '0')}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {withStrip.map((row) => (
            <tr key={row.symbol}>
              <th scope="row">{row.symbol}</th>
              {row.strip.map((cell) => (
                <td key={cell.h} className={`${ecCellClass(cell)}${cell.h === nowHour ? ' now' : ''}`} title={ecCellText(row.symbol, cell, tz)}>
                  {cell.state === 'rollover' ? 'R' : cell.state === 'ok' && cell.ratio !== null ? num(cell.ratio, 2) : '·'}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function EntryConditions() {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [hover, setHover] = useState(null)
  const busy = useRef(false)

  useEffect(() => {
    let alive = true
    const load = async () => {
      if (busy.current) return
      busy.current = true
      try {
        const next = await apiGet('/api/entry-conditions')
        if (alive) {
          setData(next)
          setError('')
        }
      } catch (err) {
        if (alive) setError(err?.message || String(err))
      } finally {
        busy.current = false
      }
    }
    load()
    const timer = setInterval(() => {
      if (!document.hidden) load()
    }, 5000)
    return () => {
      alive = false
      clearInterval(timer)
    }
  }, [])

  const rows = useMemo(() => {
    const list = (data?.symbols || []).map((row, index) => ({ row, index }))
    list.sort((a, b) => {
      const sa = EC_ORDER.indexOf(a.row.status)
      const sb = EC_ORDER.indexOf(b.row.status)
      return (sa < 0 ? 99 : sa) - (sb < 0 ? 99 : sb) || a.index - b.index
    })
    return list.map((x) => x.row)
  }, [data])

  const missing = /not found|404/i.test(error)
  if (!data) {
    if (!error) return <Card title="Kondisi masuk"><Empty>Memuat kondisi masuk…</Empty></Card>
    return (
      <Card title="Kondisi masuk">
        <Empty>
          {missing
            ? 'Server yang sedang berjalan belum memuat fitur ini (endpoint /api/entry-conditions tidak ada). Restart server agar panel aktif.'
            : `Gagal memuat kondisi masuk: ${error}`}
        </Empty>
      </Card>
    )
  }

  const rules = data.rules || {}
  const profile = data.profile || {}
  const summary = data.summary || { counts: {} }
  const tz = data.local_tz || 'WIB'
  const nowHour = data.now_local_hour
  const profileReady = profile.state === 'ready'
  const profileValue = profileReady
    ? `${num(profile.weeks, 1)} minggu`
    : profile.state === 'error' ? 'Gagal' : 'Menghitung…'
  const profileSub = profileReady
    ? `${Number(profile.bars || 0).toLocaleString('en-US')} bar ${profile.timeframe || 'M5'} · dihitung ${ecClock(profile.computed_at)}`
    : profile.state === 'error' ? (profile.error || 'riwayat tidak tersedia') : 'dari riwayat M5 di MT5, beberapa detik'
  const labelOf = (key) => rows.find((r) => r.status === key)?.status_label || key
  const readout = hover ? ecCellText(hover.symbol, hover.cell, tz) : null

  return (
    <div className="stack ec">
      <Card
        title="Kondisi masuk"
        subtitle={`Biaya masuk scalping per simbol: spread sekarang vs batas gerbang bot, dan jam termurah (${tz}).`}
        action={<Pill color="blue" title="Halaman ini hanya membaca data; tidak ada aksi trading">baca-saja</Pill>}
      >
        <div className="kpi-grid four ec-kpis">
          <Kpi
            label="Lolos gerbang sekarang"
            value={`${summary.pass_now ?? 0} / ${summary.tradable ?? 0}`}
            valueTone={summary.pass_now > 0 ? 'up' : 'flat'}
            sub="simbol dengan biaya masuk wajar"
          />
          <Kpi label="Waktu lokal" value={`${data.now_local} ${tz}`} sub={`server ${ecUtc(data.server_offset_hours)} · New York ${ecUtc(data.ny_utc_offset_hours)}`} />
          <Kpi
            label="Rollover bot"
            value={String(data.rollover_local || '').replace(/ [A-Z]+$/, '').replace('-', '–')}
            valueTone={data.rollover_active ? 'down' : ''}
            sub={data.rollover_active ? `${tz} · AKTIF sekarang, bot tidak masuk` : `${tz} · bot tidak membuka posisi`}
          />
          <Kpi label="Profil jam" value={profileValue} valueTone={profile.state === 'error' ? 'down' : ''} sub={profileSub} />
        </div>
        <div className="ec-chips">
          {EC_ORDER.filter((key) => (summary.counts?.[key] || 0) > 0).map((key) => (
            <Pill key={key} color={EC_STATUS[key].color}>
              <span aria-hidden="true">{EC_STATUS[key].glyph}</span> {labelOf(key)} · {summary.counts[key]}
            </Pill>
          ))}
        </div>
        <p className="ec-note">
          Panel ini mengukur <b>biaya</b> masuk (spread dibanding gerakan wajar ATR), bukan arah harga.
          «Lolos gerbang» berarti biaya wajar bila bot punya sinyal; itu bukan sinyal beli/jual.
        </p>
        {error && (
          <p className="ec-banner" role="status">
            Gagal memperbarui ({error}). Menampilkan data terakhir pukul {ecClock(data.as_of)}.
          </p>
        )}
      </Card>

      <Card
        title="Per simbol"
        subtitle="Yang paling dekat lolos di atas. Warna 24 jam = spread ÷ ATR tipikal tiap jam, relatif terhadap batas gerbang."
        action={<Pill color="gray">diperbarui {ecClock(data.as_of)}</Pill>}
      >
        {!rows.length ? <Empty>Tidak ada simbol aktif.</Empty> : (
          <div className="table-wrap">
            <table className="ec-table">
              <thead>
                <tr>
                  <th>Simbol</th>
                  <th>Status</th>
                  <th className="ec-r">Spread / batas</th>
                  <th className="ec-r">Spread ÷ ATR</th>
                  <th>Jam termurah ({tz})</th>
                  <th>
                    <div className="ec-axis" aria-hidden="true">
                      {EC_AXIS.map((h) => <span key={h} style={{ gridColumn: `${h + 1} / span 3` }}>{String(h).padStart(2, '0')}</span>)}
                    </div>
                    <span className="ec-axis-title">24 jam ({tz})</span>
                  </th>
                </tr>
              </thead>
              {rows.map((r) => {
                const st = EC_STATUS[r.status] || EC_STATUS.no_data
                const best = r.best
                const typ = r.typical
                const limitNever = (r.flags || []).includes('limit_never_met')
                const symLimit = r.symbol_limit_points ?? (r.max_spread_points ? r.max_spread_points * (rules.spread_limit_multiplier || 1) : null)
                const margin = r.margin_points
                return (
                  <tbody key={r.symbol} className={`ec-sym st-${r.status}`}>
                    <tr className="ec-main">
                      <td>
                        <b>{r.symbol}</b>
                        {r.resolved && r.resolved !== r.symbol ? <span className="muted"> → {r.resolved}</span> : null}
                        <div className="ec-sub" title={r.session_text || ''}>
                          {r.cluster || '—'} · {r.mode === 'off' ? 'luar sesi' : r.mode === 'rollover' ? 'rollover' : 'sesi buka'}
                        </div>
                      </td>
                      <td>
                        <Pill color={st.color}><span aria-hidden="true">{st.glyph}</span> {r.status_label}</Pill>
                      </td>
                      <td className="ec-r mono">
                        {num(r.spread_points, 1)}<span className="ec-of"> / {num(r.limit_points, 1)}</span>
                        {margin !== null && margin !== undefined && (
                          <div className="ec-sub">{margin >= 0 ? `sisa ${num(margin, 1)} poin` : `lewat ${num(-margin, 1)} poin`}</div>
                        )}
                      </td>
                      <td className="ec-r mono">
                        {num(r.ratio, 3)}
                        {typ?.ratio ? (
                          <div className="ec-sub">tipikal {num(typ.ratio, 3)}{typ.vs_typical ? ` · ${num(typ.vs_typical, 2)}×` : ''}</div>
                        ) : null}
                      </td>
                      <td className="ec-best">
                        {best ? (
                          <>
                            <b className="mono">
                              {String(best.text || '').split(', ').map((rng, i, arr) => (
                                <span key={rng}>
                                  <span className="ec-rng">{rng}{i < arr.length - 1 ? ',' : ''}</span>{i < arr.length - 1 ? ' ' : ''}
                                </span>
                              ))}
                            </b>
                            <div className="ec-sub">
                              rasio {num(best.best_ratio, 3)} · {best.gate_share_avg === null || best.gate_share_avg === undefined ? '—' : `${num(best.gate_share_avg * 100, 0)}%`} bar lolos
                            </div>
                            <div className="ec-sub">{best.active_now ? 'sedang berlangsung' : ecIn(best.next_in_minutes)}</div>
                          </>
                        ) : <span className="muted">{profileReady ? 'tidak ada' : 'menunggu profil…'}</span>}
                      </td>
                      <td><EcStrip row={r} nowHour={nowHour} tz={tz} onHover={setHover} /></td>
                    </tr>
                    <tr className="ec-detail">
                      <td colSpan={6}>
                        <div className="ec-detail-in">
                          <span className="ec-reason">{r.reason}</span>
                          {limitNever && (
                            <span className="ec-flag">
                              <span aria-hidden="true">▲</span> Batas spread simbol ({num(symLimit, 1)} poin) di bawah spread riwayat terendah
                              ({num(r.lowest_typical_spread_points, 1)} poin): dengan konfigurasi sekarang bot hampir pasti tidak membuka posisi di sini.
                            </span>
                          )}
                          {r.bot_note ? <span className="ec-bot" title={r.bot_note}>Bot: {r.bot_note}</span> : null}
                        </div>
                      </td>
                    </tr>
                  </tbody>
                )
              })}
            </table>
          </div>
        )}
        <p className="ec-readout" aria-live="polite">
          {readout || 'Arahkan kursor ke kotak jam untuk melihat angka jam itu. Semua angka juga ada di tabel per jam di bawah.'}
        </p>
        <div className="ec-legend" aria-label="Legenda warna">
          <span className="micro">Spread ÷ ATR tipikal, terhadap batas {num(rules.max_ratio_in, 3)}:</span>
          {[1, 2, 3, 4, 5].map((lv) => (
            <span key={lv} className="ec-leg"><span className={`ec-cell lv${lv}`} aria-hidden="true" />{EC_LEVEL[lv]}</span>
          ))}
          <span className="ec-leg"><span className="ec-cell st-rollover" aria-hidden="true" />rollover / riwayat kurang</span>
          <span className="ec-leg"><span className="ec-cell now" aria-hidden="true" />garis di bawah kotak = jam sekarang</span>
        </div>
      </Card>

      <Card title="Detail" subtitle="Tabel angka per jam dan cara membaca panel.">
        <details className="ec-details">
          <summary>Tabel angka: spread ÷ ATR tipikal per jam</summary>
          <EcHoursTable rows={rows} nowHour={nowHour} tz={tz} />
        </details>
        <details className="ec-details">
          <summary>Cara membaca panel ini</summary>
          <div className="ec-help">
            <p>
              <b>Spread ÷ ATR</b> membandingkan biaya masuk (spread) dengan gerakan wajar 5 menit (ATR14 M5). Target bot
              = {num(rules.tp_atr_mult, 2)} × ATR dan harus minimal {num(rules.min_tp_spread_multiple, 0)}× spread di sesi pasar
              ({num(rules.off_min_tp_spread_multiple, 0)}× di luar sesi), jadi spread ÷ ATR harus ≤ {num(rules.max_ratio_in, 3)}{' '}
              (≤ {num(rules.max_ratio_off, 3)} di luar sesi). Bot juga menolak spread di atas batas simbol × {num(rules.spread_limit_multiplier, 1)}{' '}
              di config; di luar sesi spread harus ≤ {num((rules.off_max_spread_fraction || 0) * 100, 0)}% batas simbol.
            </p>
            <p>
              <b>Status</b> memakai aturan yang sama dengan bot. «Lolos gerbang biaya» hanya berarti biaya masuk wajar; bot tetap butuh
              sinyal arah sendiri. Riset pola harga (docs/analisis_pola_harga.md) tidak menemukan pola arah yang mengalahkan biaya,
              jadi panel ini membantu memilih simbol dan jam dengan biaya terendah, bukan memprediksi arah.
            </p>
            <p>
              <b>24 jam</b>: tiap kotak adalah satu jam {tz}. Warna = spread ÷ ATR median jam itu dari riwayat M5 broker
              ({profileReady ? `${num(profile.weeks, 1)} minggu` : 'riwayat'}), makin terang makin murah. Garis diagonal = jam rollover
              ({data.rollover_local}) atau riwayat belum cukup; garis putih di bawah kotak = jam sekarang. Spread riwayat M5 adalah jadwal spread broker per jam,
              bukan spread tick nyata, jadi spread «sekarang» selalu dari tick langsung.
            </p>
            <p>
              <b>Jam termurah</b>: tiga jam {tz} dengan rasio tipikal terendah di luar rollover, beserta persentase bar M5 pada jam itu yang
              benar-benar lolos gerbang. Jika persentasenya kecil, jam termurah pun masih mahal untuk scalping.
            </p>
          </div>
        </details>
      </Card>
    </div>
  )
}

// ------------------------------------------------------------------ agents
function Agents({ agents, usage, status, config }) {
  const llm = usage?.llm || status?.llm || {}
  const budget = llm.max_calls_per_day ? Math.min(100, ((llm.calls_today || 0) / llm.max_calls_per_day) * 100) : 0
  const roles = {
    research: 'Agent 1 · Market research: struktur multi-timeframe, candle, berita, kalender, DXY.',
    manager: 'Agent 2 · Portfolio manager: validasi makro/mikro, pilih BUY/SELL/NO_TRADE, susun entry & SL/TP.',
    executor: 'Agent 3 · Execution supervisor: cek pra-trade, verdict proceed/wait/abort, tulis jurnal.',
  }
  return (
    <div className="stack">
      <Card title="LLM budget" subtitle="Batas harian untuk mencegah biaya tak terduga">
        <div className="budget-row">
          <div className="budget-bar"><div style={{ width: `${budget}%` }} /></div>
          <b>{llm.calls_today ?? 0} / {llm.max_calls_per_day ?? 0}</b>
          <span className="muted">cost today {money(llm.cost_today ?? 0)}</span>
        </div>
      </Card>

      <div className="agent-grid">
        {agents.map((agent) => (
          <article key={agent.key} className="agent-card">
            <div className="agent-head">
              <div>
                <span className="micro">{agent.key}</span>
                <h3>{agent.name}</h3>
              </div>
              {agent.vision && <Pill color="blue">vision</Pill>}
            </div>
            <p className="muted">{roles[agent.key] || ''}</p>
            <div className="model-box">
              <span className="micro">MODEL</span>
              <code>{agent.model}</code>
              {agent.fallbacks?.length > 0 && <small>fallback: {agent.fallbacks.join(', ')}</small>}
            </div>
            <div className="agent-stats">
              <div><span>Calls</span><b>{agent.usage?.calls_today ?? 0}</b></div>
              <div><span>Tokens</span><b>{compactFmt.format((agent.usage?.input_tokens_today || 0) + (agent.usage?.output_tokens_today || 0))}</b></div>
              <div><span>Cost</span><b>{money(agent.usage?.cost_today ?? 0)}</b></div>
            </div>
            <small className="muted">Last: {agent.usage?.last_run ? when(agent.usage.last_run) : '—'}</small>
          </article>
        ))}
      </div>

      <div className="two-col">
        <Card title="Guardrails" subtitle="Yang tidak bisa dilanggar LLM">
          <ul className="checklist">
            <li>Order hanya lewat risk engine deterministik; LLM tidak punya akses order_send.</li>
            <li>SL/TP dipasang server-side segera setelah fill.</li>
            <li>SL hanya boleh dipertahankan atau diperketat — tidak pernah dilebarkan.</li>
            <li>Max 2 posisi terbuka, 1 per simbol, 1 per cluster USD/GOLD.</li>
            <li>Risk 0.75%/trade (0.50% gold), daily loss 2.5%, kill switch 5% drawdown.</li>
            <li>News blackout 30 menit untuk high-impact events.</li>
          </ul>
        </Card>
        <Card title="Pipeline" subtitle="Dari config/agents.yaml">
          <ul className="kv">
            <li><span>Min candidate score</span><b>{config?.pipeline?.min_candidate_score ?? '—'}</b></li>
            <li><span>Min brief confidence</span><b>{config?.pipeline?.min_brief_confidence ?? '—'}</b></li>
            <li><span>Min manager confidence</span><b>{config?.pipeline?.min_manager_confidence ?? '—'}</b></li>
            <li><span>Max decisions/day</span><b>{config?.pipeline?.max_decisions_per_day ?? '—'}</b></li>
            <li><span>Symbol cooldown</span><b>{config?.pipeline?.symbol_cooldown_minutes ?? '—'} min</b></li>
            <li><span>Demo permissive</span><b>{config?.pipeline?.demo_permissive ? 'ON (mode uji)' : 'OFF'}</b></li>
            <li><span>H1 research</span><b>{config?.pipeline?.research_on_h1_close ? 'ON' : 'OFF'}</b></li>
          </ul>
        </Card>
      </div>
    </div>
  )
}

// ------------------------------------------------------------------ events
function Events({ events }) {
  return (
    <Card title="Event log" subtitle="Audit trail pipeline, eksekusi, risiko, dan koneksi">
      {events.length === 0 ? <Empty>Belum ada event.</Empty> : (
        <div className="event-list">
          {events.map((event) => (
            <div key={event.id} className={`event event-${event.level}`}>
              <div className="event-head">
                <LevelBadge level={event.level} />
                <span className="micro">{event.source}</span>
                <span className="spacer" />
                <span className="muted">{when(event.created_at)}</span>
              </div>
              <p>{event.message}</p>
            </div>
          ))}
        </div>
      )}
    </Card>
  )
}

// ------------------------------------------------------------------ config
function Config({ config, status, onReload }) {
  const [agents, setAgents] = useState(config?.agents || {})
  const [risk, setRisk] = useState(config?.risk || {})
  const [pipeline, setPipeline] = useState(config?.pipeline || {})
  const [saving, setSaving] = useState('')
  const [msg, setMsg] = useState('')

  useEffect(() => {
    if (config) {
      setAgents(config.agents || {})
      setRisk(config.risk || {})
      setPipeline(config.pipeline || {})
    }
  }, [config])

  const saveAgents = async () => {
    if (!LOCAL_ACCESS) { setMsg('Perubahan config hanya bisa dari mesin lokal (localhost).'); return }
    setSaving('agents')
    setMsg('')
    try {
      await apiPost('/api/config/agents', { agents, pipeline })
      setMsg('Model AI tersimpan & dimuat ulang.')
      onReload?.()
    } catch (exc) {
      setMsg(`Gagal: ${exc.message}`)
    } finally {
      setSaving('')
    }
  }

  const saveRisk = async () => {
    if (!LOCAL_ACCESS) { setMsg('Perubahan config hanya bisa dari mesin lokal (localhost).'); return }
    setSaving('risk')
    setMsg('')
    try {
      await apiPost('/api/config/risk', { risk, sessions: config?.sessions || {} })
      setMsg('Risk config tersimpan & dimuat ulang.')
      onReload?.()
    } catch (exc) {
      setMsg(`Gagal: ${exc.message}`)
    } finally {
      setSaving('')
    }
  }

  if (!config) return <Empty>Config belum termuat.</Empty>
  // Key harus sama dengan yang dibaca backend (config/risk.yaml, blok risk:).
  // Nilai persen disimpan sebagai FRAKSI equity: 0.03 = 3%.
  const riskRows = [
    ['max_risk_pct_hard', 'Hard cap risk/trade (fraksi, 0.03 = 3%)'],
    ['max_daily_loss_pct', 'Max daily loss (fraksi, 0.03 = 3%)'],
    ['max_daily_profit_pct', 'Profit lock harian (fraksi, 0.04 = 4%)'],
    ['kill_switch_drawdown_pct', 'Kill switch drawdown (fraksi, 0.10 = 10%)'],
    ['max_open_positions', 'Max open positions'],
    ['max_positions_per_symbol', 'Max per symbol'],
    ['max_correlated_positions', 'Max correlated'],
    ['max_trades_per_day', 'Max trades/day'],
    ['max_losses_per_day', 'Max losses/day'],
    ['min_rr', 'Min RR'],
    ['min_ev_r', 'Min EV (R)'],
    ['min_sl_pips', 'Min SL (pips)'],
    ['max_sl_pips', 'Max SL (pips)'],
    ['cooldown_after_loss_minutes', 'Cooldown after loss (min)'],
    ['news_blackout_minutes', 'News blackout (min)'],
    ['be_at_r', 'Breakeven at (R)'],
    ['tp1_r', 'Partial TP at (R)'],
    ['tp1_percent', 'Partial TP (%)'],
    ['trail_after_r', 'Trail after (R)'],
    ['trail_atr_mult', 'Trail ATR mult'],
    ['time_stop_minutes', 'Time stop (min)'],
    ['hard_time_stop_minutes', 'Hard time stop (min)'],
  ]
  return (
    <div className="stack">
      {msg && <div className="banner banner-blue"><span>{msg}</span></div>}
      <Card title="Agen & model AI" subtitle="Ubah model, fallback, temperature, token budget, vision" action={
        <button className="btn btn-green" onClick={saveAgents} disabled={!LOCAL_ACCESS || saving === 'agents'}>
          {saving === 'agents' ? 'Menyimpan…' : '💾 Simpan model'}
        </button>
      }>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Agent</th><th>Model</th><th>Fallback (koma)</th><th>Temp</th><th>Max tokens</th><th>Vision</th></tr></thead>
            <tbody>
              {Object.entries(agents).map(([key, a]) => (
                <tr key={key}>
                  <td><b>{key}</b><div className="micro">{a.name}</div></td>
                  <td><input className="inp" value={a.model || ''} onChange={(e) => setAgents({ ...agents, [key]: { ...a, model: e.target.value } })} /></td>
                  <td><input className="inp" value={(a.fallbacks || []).join(', ')} onChange={(e) => setAgents({ ...agents, [key]: { ...a, fallbacks: e.target.value.split(',').map((x) => x.trim()).filter(Boolean) } })} /></td>
                  <td><input className="inp small" type="number" step="0.1" value={a.temperature ?? 0.2} onChange={(e) => setAgents({ ...agents, [key]: { ...a, temperature: Number(e.target.value) } })} /></td>
                  <td><input className="inp small" type="number" value={a.max_output_tokens ?? 4000} onChange={(e) => setAgents({ ...agents, [key]: { ...a, max_output_tokens: Number(e.target.value) } })} /></td>
                  <td><input type="checkbox" checked={!!a.vision} onChange={(e) => setAgents({ ...agents, [key]: { ...a, vision: e.target.checked } })} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="micro">Perubahan model berlaku langsung (reload config). Model text-only (beam-free) tidak mendukung gambar; fallback otomatis dicoba tanpa gambar.</p>
      </Card>

      <Card title="Pipeline limits" subtitle="Maksimal keputusan & cooldown (simpan lewat tombol Simpan model)">
        <ul className="kv">
          <li><span>Max decisions/day (cap entry)</span><input className="inp small" type="number" value={pipeline.max_decisions_per_day ?? ''} onChange={(e) => setPipeline({ ...pipeline, max_decisions_per_day: Number(e.target.value) })} /></li>
          <li><span>Min candidate score</span><input className="inp small" type="number" value={pipeline.min_candidate_score ?? ''} onChange={(e) => setPipeline({ ...pipeline, min_candidate_score: Number(e.target.value) })} /></li>
          <li><span>Symbol cooldown (min)</span><input className="inp small" type="number" value={pipeline.symbol_cooldown_minutes ?? ''} onChange={(e) => setPipeline({ ...pipeline, symbol_cooldown_minutes: Number(e.target.value) })} /></li>
          <li><span>Candidate cooldown (min)</span><input className="inp small" type="number" value={pipeline.candidate_cooldown_minutes ?? ''} onChange={(e) => setPipeline({ ...pipeline, candidate_cooldown_minutes: Number(e.target.value) })} /></li>
          <li><span>Context cache (min)</span><input className="inp small" type="number" value={pipeline.context_cache_minutes ?? ''} onChange={(e) => setPipeline({ ...pipeline, context_cache_minutes: Number(e.target.value) })} /></li>
          <li><span>Scan interval (s)</span><input className="inp small" type="number" value={pipeline.scan_interval_seconds ?? ''} onChange={(e) => setPipeline({ ...pipeline, scan_interval_seconds: Number(e.target.value) })} /></li>
        </ul>
        <p className="micro">Simpan dengan tombol "Simpan model" di card Agen & model AI.</p>
      </Card>
      <div className="two-col">
        <Card title="Risk limits" subtitle="Hard-coded guardrails" action={
          <button className="btn btn-green" onClick={saveRisk} disabled={!LOCAL_ACCESS || saving === 'risk'}>
            {saving === 'risk' ? 'Menyimpan…' : '💾 Simpan risk'}
          </button>
        }>
          <ul className="kv">
            {riskRows.map(([key, label]) => (
              <li key={key}>
                <span>{label}</span>
                <input className="inp small" type="number" step="any" value={risk[key] ?? ''} onChange={(e) => setRisk({ ...risk, [key]: e.target.value === '' ? undefined : Number(e.target.value) })} />
              </li>
            ))}
          </ul>
        </Card>
        <Card title="Mode & akun" subtitle="Sebagian butuh restart backend">
          <ul className="kv">
            <li><span>Execution mode</span><b>{config.mode}</b></li>
            <li><span>Auto execute</span><b>{config.auto_execute ? 'ON' : 'OFF'}</b></li>
            <li><span>Allow live</span><b>{config.allow_live ? 'YES' : 'NO'}</b></li>
            <li><span>Demo permissive</span><b>{status.demo_permissive?.active ? 'AKTIF (mode uji)' : status.demo_permissive?.requested ? 'DITOLAK' : 'OFF'}</b></li>
            <li><span>Alasan mode uji</span><b>{status.demo_permissive?.reason || '—'}</b></li>
            <li><span>Entry paksa uji</span><b>{status.demo_force_entry?.active ? `AKTIF (${status.demo_force_entry.open_forced}/${status.demo_force_entry.max_forced_positions})` : status.demo_force_entry?.requested ? 'DITOLAK' : 'OFF'}</b></li>
            <li><span>Alasan entry paksa</span><b>{status.demo_force_entry?.reason || '—'}</b></li>
            <li><span>Login</span><b>{status.account?.login}</b></li>
            <li><span>Server</span><b>{status.account?.server}</b></li>
            <li><span>Symbols</span><b>{config.symbols?.join(', ')}</b></li>
            <li><span>LLM budget</span><b>{config.max_llm_calls_per_day}/day</b></li>
          </ul>
          <p className="micro">Mode/auto-execute/allow-live diubah lewat file .env lalu restart backend.</p>
        </Card>
      </div>

      <Card title="Agen & model (ringkasan)" subtitle="Setiap agen memakai model berbeda">
        <div className="table-wrap">
          <table>
            <thead><tr><th>Agent</th><th>Nama</th><th>Model</th><th>Fallback</th><th>Vision</th></tr></thead>
            <tbody>
              {Object.entries(config.agents || {}).map(([key, agent]) => (
                <tr key={key}>
                  <td><b>{key}</b></td>
                  <td>{agent.name}</td>
                  <td><code>{agent.model}</code></td>
                  <td className="muted">{(agent.fallbacks || []).join(', ') || '—'}</td>
                  <td>{agent.vision ? '✓' : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card title="Sesi trading" subtitle="UTC windows">
        <div className="session-grid">
          {Object.entries(config.sessions || {}).map(([name, window]) => (
            <div key={name} className="session">
              <b>{name}</b>
              <span>{window.start_utc} – {window.end_utc} UTC</span>
            </div>
          ))}
        </div>
      </Card>
    </div>
  )
}

// ------------------------------------------------------------------ modal
function SymbolModal({ detail, onClose }) {
  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={(event) => event.stopPropagation()}>
        <div className="modal-head">
          <h2>{detail.symbol}</h2>
          <button className="btn btn-ghost" onClick={onClose}>✕</button>
        </div>
        <SymbolDetail detail={detail} />
      </div>
    </div>
  )
}
