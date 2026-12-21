from __future__ import annotations

import logging
import threading
import time
from typing import Any

import httpx

from .config import get_settings
from .utils import truncate

log = logging.getLogger("ototrade.telegram")

API = "https://api.telegram.org"


class TelegramNotifier:
    """Small synchronous Telegram client with de-duplication and polling."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.enabled = bool(
            self.settings.telegram_enabled
            and self.settings.telegram_bot_token
            and self.settings.telegram_chat_id
        )
        self.token = self.settings.telegram_bot_token
        self.chat_id = self.settings.telegram_chat_id
        self._lock = threading.Lock()
        self._offset = 0
        self._recent: dict[str, float] = {}
        self._last_error = ""
        self._poll_lock = threading.Lock()      # cegah 2 poller ambil update sama
        self._listener: threading.Thread | None = None
        self._stop = threading.Event()
        self._on_command = None
        self._client = httpx.Client(
            timeout=httpx.Timeout(20.0, connect=8.0),
            headers={"user-agent": "OtoTradeMT5/1.0"},
            follow_redirects=True,
        )

    # ------------------------------------------------------------------ send
    def send(self, text: str, level: str = "info") -> bool:
        if not self.enabled:
            return False
        text = truncate((text or "").strip(), 3900)
        if not text:
            return False
        key = text[:200]
        now = time.time()
        with self._lock:
            last = self._recent.get(key)
            # Avoid spamming identical alerts within 20 seconds.
            if last and now - last < 20:
                return False
            self._recent[key] = now
            if len(self._recent) > 200:
                cutoff = now - 600
                self._recent = {k: v for k, v in self._recent.items() if v >= cutoff}
        return self._post("sendMessage", {"chat_id": self.chat_id, "text": text})

    def send_photo(self, image: bytes, caption: str = "") -> bool:
        if not self.enabled or not image:
            return False
        try:
            response = self._client.post(
                f"{API}/bot{self.token}/sendPhoto",
                data={"chat_id": self.chat_id, "caption": truncate(caption, 900)},
                files={"photo": ("chart.png", image, "image/png")},
            )
            return self._handle_response(response)
        except httpx.HTTPError as exc:
            self._last_error = str(exc)
            log.warning("Telegram sendPhoto gagal: %s", exc)
            return False

    def _post(self, method: str, payload: dict[str, Any]) -> bool:
        try:
            response = self._client.post(f"{API}/bot{self.token}/{method}", json=payload)
            return self._handle_response(response)
        except httpx.HTTPError as exc:
            self._last_error = str(exc)
            log.warning("Telegram %s gagal: %s", method, exc)
            return False

    def _handle_response(self, response: httpx.Response) -> bool:
        if response.status_code == 200:
            try:
                data = response.json()
            except ValueError:
                return True
            if data.get("ok"):
                return True
            self._last_error = str(data.get("description") or "unknown error")
            log.warning("Telegram error: %s", self._last_error)
            return False
        self._last_error = f"HTTP {response.status_code}: {response.text[:300]}"
        log.warning("Telegram HTTP %s", response.status_code)
        return False

    # ------------------------------------------------------------------ poll
    def poll(self, timeout: int = 0) -> list[dict[str, Any]]:
        """Return new text commands from the configured chat only.

        timeout > 0 = long-polling: Telegram menahan request sampai ada
        pesan baru (hingga `timeout` detik) sehingga perintah dieksekusi
        seketika saat dikirim.
        """
        if not self.enabled:
            return []
        with self._poll_lock:
            try:
                # HTTP read timeout harus lebih panjang dari long-poll timeout.
                http_timeout = (
                    httpx.Timeout(timeout + 15.0, connect=8.0) if timeout else None
                )
                response = self._client.get(
                    f"{API}/bot{self.token}/getUpdates",
                    params={
                        "offset": self._offset or None,
                        "timeout": timeout,
                        "allowed_updates": '["message"]',
                    },
                    timeout=http_timeout,
                )
                if response.status_code != 200:
                    self._last_error = f"HTTP {response.status_code}"
                    return []
                data = response.json()
            except (httpx.HTTPError, ValueError) as exc:
                self._last_error = str(exc)
                return []
            out: list[dict[str, Any]] = []
            for item in data.get("result", []) or []:
                self._offset = int(item.get("update_id", 0)) + 1
                message = item.get("message") or {}
                chat_id = str((message.get("chat") or {}).get("id", ""))
                text = str(message.get("text") or "").strip()
                if not text:
                    continue
                if str(self.chat_id) not in chat_id:
                    continue
                out.append(
                    {
                        "chat_id": chat_id,
                        "text": text,
                        "from": (message.get("from") or {}).get("username", ""),
                        "date": message.get("date"),
                    }
                )
            return out

    # ------------------------------------------------------- realtime listener
    def start_listener(self, on_command) -> None:
        """Long-polling thread: eksekusi tiap perintah seketika saat dikirim."""
        if not self.enabled:
            return
        if self._listener and self._listener.is_alive():
            return
        self._on_command = on_command
        self._stop.clear()
        self._listener = threading.Thread(
            target=self._listen_loop, name="telegram-listener", daemon=True
        )
        self._listener.start()
        log.info("Telegram listener aktif (long-poll realtime).")

    def stop_listener(self) -> None:
        self._stop.set()
        thread = self._listener
        if thread and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=2.0)
        self._listener = None

    def _listen_loop(self) -> None:
        backoff = 1.0
        while not self._stop.is_set():
            try:
                commands = self.poll(timeout=30)   # tahan request sampai ada pesan
                backoff = 1.0
            except Exception as exc:  # noqa: BLE001
                self._last_error = str(exc)
                log.warning("Telegram long-poll gagal: %s", exc)
                self._stop.wait(backoff)
                backoff = min(backoff * 2, 30.0)
                continue
            for command in commands:
                if self._stop.is_set():
                    break
                if self._on_command is None:
                    continue
                try:
                    self._on_command(command.get("text", ""))
                except Exception:  # noqa: BLE001
                    log.exception("Eksekusi perintah Telegram gagal")

    @property
    def listener_alive(self) -> bool:
        return bool(self._listener and self._listener.is_alive())

    # ------------------------------------------------------------------ health
    def health(self) -> dict[str, Any]:
        if not self.enabled:
            return {"enabled": False, "ok": False, "error": "Telegram dimatikan / token kosong"}
        try:
            response = self._client.get(f"{API}/bot{self.token}/getMe")
            data = response.json()
            ok = bool(data.get("ok"))
            return {
                "enabled": True,
                "ok": ok,
                "bot": (data.get("result") or {}).get("username"),
                "error": "" if ok else data.get("description", ""),
            }
        except (httpx.HTTPError, ValueError) as exc:
            return {"enabled": True, "ok": False, "error": str(exc)}

    def test_message(self) -> bool:
        return self.send(
            "✅ OtoTrade MT5 terhubung.\n"
            "Perintah: /status /positions /pause /resume /closeall /resetlimit /help"
        )
