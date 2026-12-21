from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import feedparser
import httpx
from dateutil import parser as date_parser

from .config import get_settings
from .utils import parse_iso, utc_iso, utcnow

log = logging.getLogger("ototrade.news")

UTC = timezone.utc

FEEDS = [
    ("ForexLive", "https://www.forexlive.com/feed/news"),
    ("Investing", "https://www.investing.com/rss/news_1.rss"),
    ("FederalReserve", "https://www.federalreserve.gov/feeds/press_all.xml"),
    ("ECB", "https://www.ecb.europa.eu/rss/press.html"),
]

CALENDAR_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"

SYMBOL_CURRENCIES = {
    "EURUSD": ["EUR", "USD"],
    "GBPUSD": ["GBP", "USD"],
    "USDJPY": ["USD", "JPY"],
    "XAUUSD": ["XAU", "USD", "GOLD"],
}

KEYWORDS = {
    "USD": ["dollar", "fed", "fomc", "powell", "usd", "united states", "treasury", "yield"],
    "EUR": ["euro", "ecb", "lagarde", "eur", "eurozone", "germany"],
    "GBP": ["pound", "boe", "bailey", "gbp", "uk", "britain", "england"],
    "JPY": ["yen", "boj", "ueda", "jpy", "japan"],
    "XAU": ["gold", "xau", "bullion", "precious metal"],
}


class NewsService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._news: list[dict] = []
        self._calendar: list[dict] = []
        self._last_refresh: float = 0.0
        self._errors: list[str] = []

    # ------------------------------------------------------------------ fetch
    def refresh(self, force: bool = False) -> dict:
        ttl = max(60, int(self.settings.news_refresh_minutes) * 60)
        if not force and time.time() - self._last_refresh < ttl:
            return {"cached": True, "news": len(self._news), "calendar": len(self._calendar)}

        errors: list[str] = []
        news: dict[str, dict] = {}
        with httpx.Client(
            timeout=httpx.Timeout(25.0, connect=10.0),
            headers={"user-agent": "Mozilla/5.0 (compatible; OtoTradeMT5/1.0)"},
            follow_redirects=True,
        ) as client:
            for source, url in FEEDS:
                try:
                    response = client.get(url)
                    response.raise_for_status()
                    parsed = feedparser.parse(response.content)
                    for item in parsed.entries[:40]:
                        title = (item.get("title") or "").strip()
                        link = (item.get("link") or "").strip()
                        if not title:
                            continue
                        published = None
                        for key in ("published_parsed", "updated_parsed"):
                            tm = item.get(key)
                            if tm:
                                published = datetime(*tm[:6], tzinfo=UTC)
                                break
                        if published is None:
                            published = utcnow()
                        summary = (item.get("summary") or "").strip()
                        summary = _strip_html(summary)[:500]
                        key = link or title
                        news[key] = {
                            "source": source,
                            "title": title[:300],
                            "summary": summary,
                            "url": link,
                            "published_at": utc_iso(published),
                            "currencies": _match_currencies(title + " " + summary),
                            "relevance": 1,
                        }
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"{source}: {exc}")
                    log.warning("Gagal ambil feed %s: %s", source, exc)

            try:
                response = client.get(CALENDAR_URL)
                response.raise_for_status()
                raw = response.json()
                calendar = []
                for item in raw:
                    dt = _parse_calendar_time(item.get("date"))
                    if dt is None:
                        continue
                    calendar.append(
                        {
                            "title": (item.get("title") or "").strip(),
                            "country": (item.get("country") or "").strip().upper(),
                            "impact": (item.get("impact") or "low").strip().lower(),
                            "event_time": utc_iso(dt),
                            "actual": str(item.get("actual") or ""),
                            "forecast": str(item.get("forecast") or ""),
                            "previous": str(item.get("previous") or ""),
                        }
                    )
                self._calendar = sorted(calendar, key=lambda x: x["event_time"])
            except Exception as exc:  # noqa: BLE001
                errors.append(f"calendar: {exc}")
                log.warning("Gagal ambil kalender ekonomi: %s", exc)

        if news:
            self._news = sorted(news.values(), key=lambda x: x["published_at"], reverse=True)[:250]
        self._last_refresh = time.time()
        self._errors = errors
        log.info("News refreshed: %s news, %s calendar events", len(self._news), len(self._calendar))
        return {
            "cached": False,
            "news": len(self._news),
            "calendar": len(self._calendar),
            "errors": errors,
        }

    # ------------------------------------------------------------------ queries
    def recent_news(self, limit: int = 12, currencies: list[str] | None = None) -> list[dict]:
        if not self._news:
            self.refresh()
        items = self._news
        if currencies:
            wanted = set(c.upper() for c in currencies)
            filtered = [x for x in items if wanted.intersection(set(x.get("currencies", [])))]
            items = filtered or items[:limit]
        return items[:limit]

    def upcoming_events(
        self, hours: int = 24, currencies: list[str] | None = None, impacts: list[str] | None = None
    ) -> list[dict]:
        if not self._calendar:
            self.refresh()
        now = utcnow()
        end = now + timedelta(hours=hours)
        wanted = set(c.upper() for c in currencies) if currencies else None
        impacts_set = set(i.lower() for i in impacts) if impacts else None
        out = []
        for event in self._calendar:
            dt = parse_iso(event.get("event_time"))
            if dt is None or not (now - timedelta(minutes=15) <= dt <= end):
                continue
            if wanted and event.get("country", "").upper() not in wanted and event.get("country", "").upper() not in ("ALL", ""):
                # Gold is driven by USD; allow USD for XAU.
                if "XAU" in wanted and event.get("country", "").upper() == "USD":
                    pass
                else:
                    continue
            if impacts_set and event.get("impact", "").lower() not in impacts_set:
                continue
            out.append(event)
        return out

    def blackout(self, symbol: str, within_minutes: int = 20) -> dict:
        currencies = SYMBOL_CURRENCIES.get(symbol.upper(), ["USD"])
        now = utcnow()
        for event in self.upcoming_events(hours=24, currencies=currencies, impacts=["high"]):
            dt = parse_iso(event.get("event_time"))
            if dt is None:
                continue
            delta = abs((dt - now).total_seconds()) / 60
            if delta <= within_minutes:
                return {
                    "active": True,
                    "reason": f"{event.get('country')} {event.get('title')} ({event.get('impact')})",
                    "event": event,
                    "minutes": round(delta, 1),
                }
        return {"active": False, "reason": "", "event": None, "minutes": None}

    def context(self, symbol: str, within_minutes: int = 20) -> dict:
        currencies = SYMBOL_CURRENCIES.get(symbol.upper(), ["USD"])
        return {
            "headlines": self.recent_news(limit=10, currencies=currencies),
            "upcoming_high_impact": self.upcoming_events(
                hours=24, currencies=currencies, impacts=["high"]
            )[:6],
            "blackout": self.blackout(symbol, within_minutes=within_minutes),
            "errors": self._errors,
            "last_refresh": utc_iso(datetime.fromtimestamp(self._last_refresh, tz=UTC))
            if self._last_refresh
            else None,
        }

    def status(self) -> dict:
        return {
            "news": len(self._news),
            "calendar": len(self._calendar),
            "last_refresh": utc_iso(datetime.fromtimestamp(self._last_refresh, tz=UTC))
            if self._last_refresh
            else None,
            "errors": self._errors,
        }


def _strip_html(value: str) -> str:
    import re

    return re.sub(r"<[^>]+>", " ", value or "").replace("&nbsp;", " ").strip()


def _match_currencies(text: str) -> list[str]:
    text_l = (text or "").lower()
    out = []
    for currency, words in KEYWORDS.items():
        if any(word in text_l for word in words):
            out.append(currency)
    return out


def _parse_calendar_time(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        dt = date_parser.isoparse(str(value))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.astimezone(UTC)
    except (ValueError, TypeError):
        try:
            dt = date_parser.parse(str(value))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=UTC)
            return dt.astimezone(UTC)
        except (ValueError, TypeError):
            return None
