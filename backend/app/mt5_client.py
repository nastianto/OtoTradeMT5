from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable

import pandas as pd

try:
    import MetaTrader5 as mt5
except ImportError:  # pragma: no cover - only on non-Windows
    mt5 = None  # type: ignore[assignment]

from .config import get_settings, get_symbols_config
from .schemas import AccountSnapshot, PositionView, SymbolSpec
from .utils import json_safe, utcnow

log = logging.getLogger("ototrade.mt5")

TIMEFRAMES: dict[str, int] = {}
if mt5 is not None:
    TIMEFRAMES = {
        "M1": mt5.TIMEFRAME_M1,
        "M5": mt5.TIMEFRAME_M5,
        "M15": mt5.TIMEFRAME_M15,
        "M30": mt5.TIMEFRAME_M30,
        "H1": mt5.TIMEFRAME_H1,
        "H4": mt5.TIMEFRAME_H4,
        "D1": mt5.TIMEFRAME_D1,
        "W1": mt5.TIMEFRAME_W1,
    }

# order_send retcodes
RETCODE_DONE = 10009
RETCODE_PLACED = 10008
RETCODE_DONE_PARTIAL = 10010
RETCODE_INVALID_FILL = 10030
RETCODE_REQUOTE = 10004
RETCODE_PRICE_CHANGED = 10020
RETCODE_PRICE_OFF = 10021
RETCODE_INVALID_STOPS = 10016
RETCODE_NO_MONEY = 10019
RETCODE_MARKET_CLOSED = 10018
RETCODE_TRADE_DISABLED = 10017
RETCODE_AUTOTRADING_DISABLED = 10027

RETRYABLE = {RETCODE_REQUOTE, RETCODE_PRICE_CHANGED, RETCODE_PRICE_OFF}


def magic_matches(item_magic: int, magic: int | Iterable[int] | None) -> bool:
    """Filter magic eksplisit (int / daftar) tanpa wildcard.

    ``None`` berarti semua magic (dipakai untuk pembacaan diagnostik).
    Daftar eksplisit berguna bila instance produksi perlu mengelola posisi
    dari magic tambahan yang terdokumentasi -- bukan wildcard.
    """
    if magic is None:
        return True
    try:
        item = int(item_magic or 0)
    except (TypeError, ValueError):
        item = 0
    if isinstance(magic, int):
        return item == int(magic)
    try:
        return item in {int(m) for m in magic}
    except TypeError:
        return item == int(magic)


def calibrated_tick_value(reported: float, calc_profit) -> float:
    """Nilai 1 tick per 1.0 lot dalam mata uang akun.

    Beberapa broker mengisi ``trade_tick_value`` CFD logam secara salah
    (mis. XAUUSD 10.0 padahal 1 tick 0.01 x 100 oz = 1.0 USD; XAGUSD 0.1
    padahal 0.001 x 5000 oz = 5.0 USD). ``order_calc_profit`` adalah
    hitungan P/L yang benar-benar dipakai terminal, jadi bila keduanya
    berbeda > 5% nilai dari ``order_calc_profit`` yang dipakai.
    ``calc_profit(ticks)`` mengembalikan profit 1.0 lot untuk ``ticks``
    tick (100 tick agar pembulatan sen tidak mengganggu).
    """
    ticks = 100
    try:
        measured = calc_profit(ticks)
    except Exception:  # noqa: BLE001
        measured = None
    if measured is None or not (abs(float(measured)) > 0):
        return float(reported or 0.0)
    per_tick = abs(float(measured)) / ticks
    rep = float(reported or 0.0)
    if rep > 0 and abs(per_tick - rep) / rep <= 0.05:
        return rep
    return per_tick


class MT5Error(RuntimeError):
    pass


class MT5Client:
    """Serialized wrapper around the MetaTrader5 Python API.

    Only one thread should own the connection; all public calls take an RLock.
    """

    MISSING_SYMBOL_TTL = 600  # detik

    def __init__(self) -> None:
        self.settings = get_settings()
        self.symbols_cfg = get_symbols_config()
        self._lock = threading.RLock()
        self._connected = False
        self._offset: int | None = None
        self._offset_at: float = 0.0
        self._resolved: dict[str, str] = {}
        # Negative cache: simbol yang tidak ada di broker (mis. DXY/USDX) tidak
        # dicari ulang (termasuk symbols_get() penuh) di setiap siklus.
        self._missing: dict[str, float] = {}
        self._tick_value_warned: set[str] = set()

    # ------------------------------------------------------------------ connect
    def connect(self, retries: int = 3) -> bool:
        if mt5 is None:
            raise MT5Error("Package MetaTrader5 tidak terpasang atau bukan Windows.")
        with self._lock:
            for attempt in range(1, retries + 1):
                kwargs = {"timeout": 60_000, "portable": False}
                ok = mt5.initialize(self.settings.mt5_terminal_path, **kwargs)
                if not ok:
                    # If the terminal is already running with another session,
                    # a plain initialize() can still attach.
                    ok = mt5.initialize(**kwargs)
                if ok:
                    info = mt5.terminal_info()
                    account = mt5.account_info()
                    if info is not None and account is not None:
                        self._connected = True
                        # Akun/server bisa berganti saat reconnect: nama simbol
                        # broker lain bisa berbeda, jadi reset cache resolusi.
                        self._resolved.clear()
                        self._missing.clear()
                        log.info(
                            "MT5 connected: build=%s login=%s server=%s mode=%s trade_allowed=%s",
                            getattr(info, "build", "?"),
                            getattr(account, "login", "?"),
                            getattr(account, "server", "?"),
                            {0: "demo", 1: "contest", 2: "real"}.get(
                                getattr(account, "trade_mode", -1), "?"
                            ),
                            getattr(info, "trade_allowed", False),
                        )
                        return True
                err = mt5.last_error()
                log.warning("MT5 initialize attempt %s/%s failed: %s", attempt, retries, err)
                time.sleep(1.5 * attempt)
            self._connected = False
            raise MT5Error(f"Gagal konek MT5: {mt5.last_error()}")

    def ensure_connected(self) -> bool:
        if mt5 is None:
            return False
        with self._lock:
            if self._connected and mt5.terminal_info() is not None:
                return True
            try:
                return self.connect(retries=2)
            except MT5Error:
                self._connected = False
                return False

    def shutdown(self) -> None:
        if mt5 is not None:
            with self._lock:
                mt5.shutdown()
                self._connected = False

    # ------------------------------------------------------------------ account
    def terminal_info(self) -> dict:
        self.ensure_connected()
        with self._lock:
            info = mt5.terminal_info() if mt5 else None
            return json_safe(info._asdict()) if info is not None else {}

    def account_info(self) -> dict:
        with self._lock:
            info = mt5.account_info() if mt5 else None
            return json_safe(info._asdict()) if info is not None else {}

    def account_snapshot(self) -> AccountSnapshot:
        self.ensure_connected()
        info = self.account_info()
        term = self.terminal_info()
        if not info:
            return AccountSnapshot()
        return AccountSnapshot(
            login=int(info.get("login", 0)),
            server=str(info.get("server", "")),
            currency=str(info.get("currency", "USD")),
            balance=float(info.get("balance", 0.0)),
            equity=float(info.get("equity", 0.0)),
            margin=float(info.get("margin", 0.0)),
            margin_free=float(info.get("margin_free", 0.0)),
            margin_level=float(info.get("margin_level", 0.0)),
            leverage=int(info.get("leverage", 0)),
            trade_mode=int(info.get("trade_mode", 0)),
            trade_allowed=bool(term.get("trade_allowed", False)),
            connected=bool(term.get("connected", False)),
            name=str(info.get("name", "")),
        )

    # ------------------------------------------------------------------ symbols
    def resolve_symbol(self, symbol: str) -> str | None:
        if symbol in self._resolved:
            return self._resolved[symbol]
        if mt5 is None:
            return None
        missing_at = self._missing.get(symbol)
        if missing_at is not None and time.time() - missing_at < self.MISSING_SYMBOL_TTL:
            return None
        cfg = self.symbols_cfg.symbols.get(symbol)
        aliases: Iterable[str] = cfg.aliases if cfg and cfg.aliases else [symbol]
        candidates = list(dict.fromkeys([symbol, *aliases]))
        with self._lock:
            for name in candidates:
                info = mt5.symbol_info(name)
                if info is not None:
                    if not info.visible:
                        mt5.symbol_select(name, True)
                    self._resolved[symbol] = name
                    return name
            # Last resort: find a symbol whose base starts with the requested name.
            all_symbols = mt5.symbols_get()
            if all_symbols:
                for item in all_symbols:
                    if item.name.upper().startswith(symbol.upper()):
                        mt5.symbol_select(item.name, True)
                        self._resolved[symbol] = item.name
                        log.info("Resolved %s -> %s (fuzzy)", symbol, item.name)
                        return item.name
        if missing_at is None:
            log.warning("Symbol %s tidak ditemukan di broker (dicek ulang tiap %ss)", symbol, self.MISSING_SYMBOL_TTL)
        self._missing[symbol] = time.time()
        return None

    def symbol_spec(self, symbol: str) -> SymbolSpec | None:
        if mt5 is None:
            return None
        resolved = self.resolve_symbol(symbol)
        if not resolved:
            return None
        with self._lock:
            info = mt5.symbol_info(resolved)
            if info is None:
                return None
            tick_size = float(getattr(info, "trade_tick_size", info.point) or info.point)
            reported_tv = float(getattr(info, "trade_tick_value", 0.0) or 0.0)
            price = float(getattr(info, "bid", 0.0) or getattr(info, "ask", 0.0) or 0.0)

            def _calc(ticks: int) -> float | None:
                if price <= 0:
                    return None
                try:
                    v = mt5.order_calc_profit(mt5.ORDER_TYPE_BUY, resolved, 1.0, price, price + ticks * tick_size)
                except Exception:  # noqa: BLE001
                    return None
                return float(v) if v is not None else None

            tick_value = calibrated_tick_value(reported_tv, _calc)
            if tick_value != reported_tv and resolved not in self._tick_value_warned:
                self._tick_value_warned.add(resolved)
                log.warning(
                    "%s: trade_tick_value broker %.6g tidak cocok dengan order_calc_profit (%.6g/tick); "
                    "memakai nilai order_calc_profit untuk sizing & R.", resolved, reported_tv, tick_value,
                )
            return SymbolSpec(
                symbol=resolved,
                name=str(getattr(info, "description", "")),
                digits=int(info.digits),
                point=float(info.point),
                tick_size=tick_size,
                tick_value=tick_value,
                volume_min=float(info.volume_min),
                volume_max=float(info.volume_max),
                volume_step=float(info.volume_step),
                stops_level=int(getattr(info, "trade_stops_level", 0)),
                freeze_level=int(getattr(info, "trade_freeze_level", 0)),
                filling_mode=int(getattr(info, "filling_mode", 0)),
                spread=int(info.spread),
                trade_mode=int(getattr(info, "trade_mode", 4)),
                contract_size=float(getattr(info, "trade_contract_size", 0.0)),
                currency_profit=str(getattr(info, "currency_profit", "")),
                currency_margin=str(getattr(info, "currency_margin", "")),
                session_deals={"raw": getattr(info, "session_deals", None)},
                description=str(getattr(info, "description", "")),
            )

    def pip_value_per_lot(self, symbol: str) -> float | None:
        """Uang akun per pip per 1.0 lot, diukur dari symbol_info broker.

        pip_value = trade_tick_value * (pip_size / trade_tick_size).
        Mengembalikan None bila tick value/size tidak tersedia --
        pemanggil sizing harus fail-closed, bukan memakai tebakan
        hardcoded seperti 0.10 USD.
        """
        from .scalping import pip_value_per_lot_from_tick
        from .utils import pip_size

        spec = self.symbol_spec(symbol)
        if spec is None:
            return None
        return pip_value_per_lot_from_tick(spec.tick_value, spec.tick_size, pip_size(symbol))

    def list_symbols(self) -> list[dict]:
        with self._lock:
            items = mt5.symbols_get() if mt5 else None
            return [json_safe(x._asdict()) for x in (items or [])]

    def tick(self, symbol: str) -> dict:
        self.ensure_connected()
        with self._lock:
            t = mt5.symbol_info_tick(symbol) if mt5 else None
            return json_safe(t._asdict()) if t is not None else {}

    def market_open(self, symbol: str) -> bool:
        """True if the symbol has a fresh tick and is fully tradeable."""
        self.ensure_connected()
        resolved = self.resolve_symbol(symbol)
        if not resolved:
            return False
        with self._lock:
            info = mt5.symbol_info(resolved) if mt5 else None
            if info is None or int(getattr(info, "trade_mode", 0) or 0) != 4:
                return False
            t = mt5.symbol_info_tick(resolved) if mt5 else None
            if t is None or not getattr(t, "time", 0):
                return False
            age = abs(int(time.time()) + int(self.server_offset_seconds()) - int(t.time))
            return age <= 900


    # ------------------------------------------------------------------ time
    def server_offset_seconds(self, force: bool = False) -> int:
        """Difference between MT5 server time and UTC, rounded to 15 minutes."""
        now = time.time()
        if not force and self._offset is not None and now - self._offset_at < 300:
            return self._offset
        with self._lock:
            tick = mt5.symbol_info_tick("EURUSD") if mt5 else None
            if tick is None and mt5:
                # fall back to any visible symbol
                for name in ("GBPUSD", "USDJPY", "XAUUSD"):
                    tick = mt5.symbol_info_tick(name)
                    if tick is not None:
                        break
            if tick is None:
                return self._offset or 0
            tick_age = int(now) - int(tick.time)
            if abs(tick_age) > 900 and self._offset is not None:
                # Stale tick (e.g. weekend): keep last good offset.
                return self._offset
            raw = int(tick.time) - int(now)
            rounded = int(round(raw / 900.0) * 900)
            if abs(rounded) > 4 * 3600:
                rounded = 0
            self._offset = rounded
            self._offset_at = now
            return rounded

    def server_now(self) -> datetime:
        return utcnow() + timedelta(seconds=self.server_offset_seconds())

    # ------------------------------------------------------------------ rates
    def rates(self, symbol: str, timeframe: str, count: int = 300, start_pos: int = 0) -> pd.DataFrame:
        self.ensure_connected()
        if mt5 is None:
            return pd.DataFrame()
        tf = TIMEFRAMES.get(timeframe.upper())
        if tf is None:
            raise ValueError(f"Timeframe tidak dikenal: {timeframe}")
        resolved = self.resolve_symbol(symbol)
        if not resolved:
            return pd.DataFrame()
        with self._lock:
            data = mt5.copy_rates_from_pos(resolved, tf, int(start_pos or 0), int(count))
        if data is None or len(data) == 0:
            log.warning("Tidak ada rates %s %s: %s", symbol, timeframe, mt5.last_error())
            return pd.DataFrame()
        df = pd.DataFrame(data)
        df["server_time"] = pd.to_datetime(df["time"], unit="s", utc=True)
        offset = self.server_offset_seconds()
        df["time"] = df["server_time"] - pd.Timedelta(seconds=offset)
        df = df.set_index("time").sort_index()
        for col in ("open", "high", "low", "close", "tick_volume", "spread", "real_volume"):
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")
        return df

    def rates_range(
        self, symbol: str, timeframe: str, start: datetime, end: datetime
    ) -> pd.DataFrame:
        if mt5 is None:
            return pd.DataFrame()
        tf = TIMEFRAMES.get(timeframe.upper())
        resolved = self.resolve_symbol(symbol)
        if tf is None or not resolved:
            return pd.DataFrame()
        offset = self.server_offset_seconds()
        start_s = start.replace(tzinfo=timezone.utc) + timedelta(seconds=offset)
        end_s = end.replace(tzinfo=timezone.utc) + timedelta(seconds=offset)
        with self._lock:
            data = mt5.copy_rates_range(resolved, tf, start_s, end_s)
        if data is None or len(data) == 0:
            return pd.DataFrame()
        df = pd.DataFrame(data)
        df["time"] = pd.to_datetime(df["time"], unit="s", utc=True) - pd.Timedelta(seconds=offset)
        return df.set_index("time").sort_index()

    # ------------------------------------------------------------------ positions / orders
    def positions(self, magic: int | None = None, symbol: str | None = None, strict: bool = False) -> list[PositionView]:
        with self._lock:
            if mt5 is None:
                raw = None
            elif symbol:
                raw = mt5.positions_get(symbol=symbol)
            else:
                raw = mt5.positions_get()
        if raw is None:
            if strict:
                raise MT5Error(f"positions_get gagal: {mt5.last_error() if mt5 else 'MT5 tidak aktif'}")
            return []
        out: list[PositionView] = []
        for p in raw or []:
            d = json_safe(p._asdict())
            if not magic_matches(d.get("magic", 0), magic):
                continue
            out.append(self._to_position_view(d))
        return out

    def _to_position_view(self, d: dict) -> PositionView:
        return PositionView(
            ticket=int(d.get("ticket", 0)),
            symbol=str(d.get("symbol", "")),
            side="BUY" if int(d.get("type", 0)) == 0 else "SELL",
            volume=float(d.get("volume", 0.0)),
            price_open=float(d.get("price_open", 0.0)),
            price_current=float(d.get("price_current", 0.0)),
            sl=float(d.get("sl", 0.0)),
            tp=float(d.get("tp", 0.0)),
            profit=float(d.get("profit", 0.0)),
            swap=float(d.get("swap", 0.0)),
            commission=float(d.get("commission", 0.0)),
            magic=int(d.get("magic", 0)),
            comment=str(d.get("comment", "")),
            time=str(d.get("time", "")),
        )

    def position_by_ticket(self, ticket: int) -> PositionView | None:
        if not mt5:
            return None
        with self._lock:
            raw = mt5.positions_get(ticket=int(ticket))
        if not raw:
            return None
        d = json_safe(raw[0]._asdict())
        return self._to_position_view(d)

    def raw_positions(self) -> list[dict]:
        with self._lock:
            raw = mt5.positions_get() if mt5 else None
            return [json_safe(p._asdict()) for p in (raw or [])]

    def orders(self, magic: int | None = None) -> list[dict]:
        with self._lock:
            raw = mt5.orders_get() if mt5 else None
            items = [json_safe(o._asdict()) for o in (raw or [])]
        if magic is not None:
            items = [o for o in items if magic_matches(o.get("magic", 0), magic)]
        return items

    def history_deals(self, start: datetime, end: datetime) -> list[dict]:
        # MT5 Python menafsirkan datetime naive sebagai waktu LOKAL mesin, sementara
        # epoch deal broker bergeser sebesar offset server terhadap UTC. Selaraskan
        # jendela query (geser maju offset server + offset lokal + margin) agar
        # deal yang dicari benar-benar masuk rentang, lalu filter by position_id.
        def _naive_utc(value):
            if value is None:
                return None
            if value.tzinfo is not None:
                return value.astimezone(timezone.utc).replace(tzinfo=None)
            return value
        local_offset = int(-time.timezone) if not time.daylight else int(-time.altzone)
        shift = timedelta(seconds=self.server_offset_seconds()) + timedelta(seconds=local_offset)
        margin = timedelta(hours=6)
        a = _naive_utc(start) + shift - margin
        b = _naive_utc(end) + shift + margin
        with self._lock:
            raw = mt5.history_deals_get(a, b) if mt5 else None
            return [json_safe(d._asdict()) for d in (raw or [])]

    # ------------------------------------------------------------------ trade helpers
    def filling_candidates(self, spec: SymbolSpec, pending: bool = False) -> list[int]:
        flags = int(spec.filling_mode or 0)
        candidates: list[int] = []
        if flags & 1:
            candidates.append(mt5.ORDER_FILLING_FOK)
        if flags & 2:
            candidates.append(mt5.ORDER_FILLING_IOC)
        # Some brokers report 0 but still accept FOK/IOC/RETURN.
        for mode in (mt5.ORDER_FILLING_FOK, mt5.ORDER_FILLING_IOC):
            if mode not in candidates:
                candidates.append(mode)
        if pending or not candidates:
            candidates.append(mt5.ORDER_FILLING_RETURN)
        return candidates

    def _normalize_price(self, spec: SymbolSpec, price: float) -> float:
        return round(float(price), int(spec.digits))

    def normalize_stops(
        self,
        spec: SymbolSpec,
        side: str,
        price: float,
        sl: float | None,
        tp: float | None,
    ) -> tuple[float, float]:
        """Clamp SL/TP to broker minimum distance. Returns (sl, tp) or (0, 0)."""
        point = spec.point or 0.00001
        min_dist = max(int(spec.stops_level), 1) * point
        sl = float(sl or 0.0)
        tp = float(tp or 0.0)
        if side.upper() == "BUY":
            if sl > 0:
                sl = min(sl, price - min_dist)
            if tp > 0:
                tp = max(tp, price + min_dist)
        else:
            if sl > 0:
                sl = max(sl, price + min_dist)
            if tp > 0:
                tp = min(tp, price - min_dist)
        return self._normalize_price(spec, sl) if sl else 0.0, self._normalize_price(spec, tp) if tp else 0.0

    def order_check(self, request: dict) -> dict:
        with self._lock:
            result = mt5.order_check(request) if mt5 else None
            return json_safe(result._asdict()) if result is not None else {}

    def _send(self, request: dict, spec: SymbolSpec, pending: bool = False) -> dict:
        last: dict = {}
        for filling in self.filling_candidates(spec, pending=pending):
            req = dict(request)
            req["type_filling"] = filling
            with self._lock:
                result = mt5.order_send(req) if mt5 else None
            if result is None:
                last = {"retcode": None, "comment": f"order_send None: {mt5.last_error() if mt5 else ''}"}
                continue
            d = json_safe(result._asdict())
            last = d
            if int(d.get("retcode", 0)) != RETCODE_INVALID_FILL:
                return d
            log.warning("Filling mode %s ditolak untuk %s, coba mode lain", filling, spec.symbol)
        return last

    def market_order(
        self,
        symbol: str,
        side: str,
        volume: float,
        sl: float | None = None,
        tp: float | None = None,
        comment: str = "OT",
        magic: int | None = None,
        deviation: int | None = None,
    ) -> dict:
        spec = self.symbol_spec(symbol)
        if spec is None:
            raise MT5Error(f"Symbol spec tidak ditemukan: {symbol}")
        tick = self.tick(spec.symbol)
        if not tick:
            raise MT5Error(f"Tick tidak tersedia: {symbol}")
        is_buy = side.upper() == "BUY"
        price = float(tick["ask"] if is_buy else tick["bid"])
        sl_n, tp_n = self.normalize_stops(spec, side, price, sl, tp)
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": spec.symbol,
            "volume": float(volume),
            "type": mt5.ORDER_TYPE_BUY if is_buy else mt5.ORDER_TYPE_SELL,
            "price": self._normalize_price(spec, price),
            "sl": sl_n,
            "tp": tp_n,
            "deviation": int(deviation if deviation is not None else self.settings.mt5_deviation),
            "magic": int(magic if magic is not None else self.settings.mt5_magic),
            "comment": comment[:31],
            "type_time": mt5.ORDER_TIME_GTC,
        }
        return self._send(request, spec)

    def pending_order(
        self,
        symbol: str,
        side: str,
        volume: float,
        price: float,
        sl: float | None,
        tp: float | None,
        comment: str = "OT",
        magic: int | None = None,
        expiration_minutes: int = 60,
    ) -> dict:
        spec = self.symbol_spec(symbol)
        if spec is None:
            raise MT5Error(f"Symbol spec tidak ditemukan: {symbol}")
        is_buy = side.upper() == "BUY"
        sl_n, tp_n = self.normalize_stops(spec, side, price, sl, tp)
        offset = self.server_offset_seconds()
        expiration = int(time.time()) + int(expiration_minutes) * 60 + offset
        request = {
            "action": mt5.TRADE_ACTION_PENDING,
            "symbol": spec.symbol,
            "volume": float(volume),
            "type": mt5.ORDER_TYPE_BUY_LIMIT if is_buy else mt5.ORDER_TYPE_SELL_LIMIT,
            "price": self._normalize_price(spec, price),
            "sl": sl_n,
            "tp": tp_n,
            "magic": int(magic if magic is not None else self.settings.mt5_magic),
            "comment": comment[:31],
            "type_time": mt5.ORDER_TIME_SPECIFIED,
            "expiration": expiration,
        }
        return self._send(request, spec, pending=True)

    def modify_position(self, ticket: int, sl: float, tp: float = 0.0) -> dict:
        positions = {p.ticket: p for p in self.positions()}
        pos = positions.get(int(ticket))
        if pos is None:
            raise MT5Error(f"Posisi {ticket} tidak ditemukan")
        spec = self.symbol_spec(pos.symbol)
        if spec is None:
            raise MT5Error(f"Symbol spec tidak ditemukan: {pos.symbol}")
        request = {
            "action": mt5.TRADE_ACTION_SLTP,
            "position": int(ticket),
            "symbol": spec.symbol,
            "sl": self._normalize_price(spec, sl) if sl else 0.0,
            "tp": self._normalize_price(spec, tp) if tp else 0.0,
            "magic": int(pos.magic),
            "comment": "OT modify",
        }
        with self._lock:
            result = mt5.order_send(request) if mt5 else None
            return json_safe(result._asdict()) if result is not None else {}

    def close_position(
        self,
        ticket: int,
        volume: float | None = None,
        comment: str = "OT close",
        deviation: int | None = None,
    ) -> dict:
        positions = {p.ticket: p for p in self.positions()}
        pos = positions.get(int(ticket))
        if pos is None:
            raise MT5Error(f"Posisi {ticket} tidak ditemukan")
        spec = self.symbol_spec(pos.symbol)
        if spec is None:
            raise MT5Error(f"Symbol spec tidak ditemukan: {pos.symbol}")
        tick = self.tick(pos.symbol)
        if not tick:
            raise MT5Error(f"Tick tidak tersedia: {pos.symbol}")
        is_buy = pos.side == "BUY"
        close_volume = float(volume if volume is not None else pos.volume)
        close_volume = max(spec.volume_min, round(close_volume, 2))
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "position": int(ticket),
            "symbol": spec.symbol,
            "volume": close_volume,
            "type": mt5.ORDER_TYPE_SELL if is_buy else mt5.ORDER_TYPE_BUY,
            "price": float(tick["bid"] if is_buy else tick["ask"]),
            "deviation": int(deviation if deviation is not None else self.settings.mt5_deviation),
            "magic": int(pos.magic),
            "comment": comment[:31],
            "type_time": mt5.ORDER_TIME_GTC,
        }
        return self._send(request, spec)

    def cancel_order(self, ticket: int) -> dict:
        request = {"action": mt5.TRADE_ACTION_REMOVE, "order": int(ticket)}
        with self._lock:
            result = mt5.order_send(request) if mt5 else None
            return json_safe(result._asdict()) if result is not None else {}

    def calc_margin(self, side: str, symbol: str, volume: float, price: float) -> float | None:
        action = mt5.ORDER_TYPE_BUY if side.upper() == "BUY" else mt5.ORDER_TYPE_SELL
        with self._lock:
            value = mt5.order_calc_margin(action, symbol, float(volume), float(price)) if mt5 else None
        return float(value) if value is not None else None

    def calc_profit(
        self, side: str, symbol: str, volume: float, price_open: float, price_close: float
    ) -> float | None:
        action = mt5.ORDER_TYPE_BUY if side.upper() == "BUY" else mt5.ORDER_TYPE_SELL
        with self._lock:
            value = mt5.order_calc_profit(
                action, symbol, float(volume), float(price_open), float(price_close)
            ) if mt5 else None
        return float(value) if value is not None else None

    # ------------------------------------------------------------------ health
    def health(self) -> dict:
        term = self.terminal_info()
        account = self.account_info()
        return {
            "available": mt5 is not None,
            "connected": bool(term.get("connected", False)),
            "trade_allowed": bool(term.get("trade_allowed", False)),
            "build": term.get("build"),
            "login": account.get("login"),
            "server": account.get("server"),
            "trade_mode": account.get("trade_mode"),
            "server_offset_seconds": self.server_offset_seconds(),
            "server_time": self.server_now().isoformat(),
        }
