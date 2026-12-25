import asyncio
import os
import time
from contextlib import asynccontextmanager, suppress
from datetime import datetime, time as clock_time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from app.analysis import scout, strategist, lab, shield, coordinator

BASE = "https://api.binance.com"
WATCHLIST = [s.strip().upper() for s in os.getenv("WATCHLIST", "BTCUSDT,ETHUSDT,SOLUSDT,ZECUSDT,HYPEUSDT").split(",") if s.strip()]
TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT = os.getenv("TELEGRAM_CHAT_ID", "").strip()
ALERT_COOLDOWN_SECONDS = max(60, int(os.getenv("ALERT_COOLDOWN_SECONDS", "14400")))
MONITOR_INTERVAL_SECONDS = max(60, int(os.getenv("MONITOR_INTERVAL_SECONDS", "300")))
BRIEFING_TIME = os.getenv("DAILY_BRIEFING_TIME", "08:00")
try:
    LOCAL_TZ = ZoneInfo(os.getenv("TIMEZONE", "Europe/London"))
except ZoneInfoNotFoundError:
    LOCAL_TZ = ZoneInfo("UTC")

_alert_last_sent: dict[str, float] = {}
_last_briefing_date: str | None = None
_latest_snapshot: dict = {"markets": [], "scout": [], "updated_at": None}
_background_task: asyncio.Task | None = None


async def fetch_json(path: str, params: dict | None = None):
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.get(BASE + path, params=params)
        response.raise_for_status()
        return response.json()


async def get_json(path: str, params: dict | None = None):
    try:
        return await fetch_json(path, params)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Public market-data provider unavailable: {exc.__class__.__name__}")


async def telegram_send(message: str) -> bool:
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT:
        return False
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(
                f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
                json={"chat_id": TELEGRAM_CHAT, "text": message},
            )
            response.raise_for_status()
            return True
    except httpx.HTTPError:
        return False


async def send_telegram_alerts(findings: list[dict]):
    now = time.time()
    for item in findings:
        key = item["symbol"] + ":" + item["direction"]
        if now - _alert_last_sent.get(key, 0) < ALERT_COOLDOWN_SECONDS:
            continue
        message = (
            f"Crypto Intelligence — market observation\n{item['symbol']}\n"
            f"24h change: {item['change_24h_pct']:.2f}%\n"
            f"{item['reason']}\nInformational only; no trade has been placed."
        )
        if await telegram_send(message):
            _alert_last_sent[key] = now


async def refresh_markets():
    data = await fetch_json("/api/v3/ticker/24hr")
    by_symbol = {x["symbol"]: x for x in data}
    selected = [by_symbol[s] for s in WATCHLIST if s in by_symbol]
    findings = scout(selected)
    _latest_snapshot.update(markets=selected, scout=findings, updated_at=datetime.now(LOCAL_TZ).isoformat())
    await send_telegram_alerts(findings)
    return _latest_snapshot


async def send_daily_briefing() -> bool:
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT:
        return False
    try:
        snapshot = await refresh_markets()
    except (httpx.HTTPError, KeyError, ValueError):
        return await telegram_send("Crypto Intelligence daily briefing: market data is currently unavailable.")
    markets = snapshot["markets"]
    if not markets:
        return await telegram_send("Crypto Intelligence daily briefing: no watchlist market data was returned.")
    lines = ["Crypto Intelligence — daily market briefing", ""]
    for item in markets:
        lines.append(f"{item['symbol']}: {float(item['lastPrice']):,.8g} ({float(item['priceChangePercent']):+.2f}% / 24h)")
    movers = snapshot["scout"][:3]
    lines.extend(["", "Notable 24-hour moves:"])
    lines.extend([f"• {x['symbol']}: {x['change_24h_pct']:+.2f}%" for x in movers] or ["• No watchlist asset crossed the alert threshold."])
    lines.append("")
    lines.append("Read-only information; not a recommendation. No trades are possible from this service.")
    return await telegram_send("\n".join(lines))


def briefing_due(now: datetime) -> bool:
    try:
        hour, minute = (int(part) for part in BRIEFING_TIME.split(":", 1))
        target = clock_time(hour, minute)
    except (ValueError, TypeError):
        target = clock_time(8, 0)
    return now.time().replace(tzinfo=None) >= target


async def monitor_loop():
    global _last_briefing_date
    while True:
        now = datetime.now(LOCAL_TZ)
        try:
            await refresh_markets()
        except (httpx.HTTPError, KeyError, ValueError):
            # Keep the service alive during provider outages; the next cycle retries.
            pass
        today = now.date().isoformat()
        if briefing_due(now) and _last_briefing_date != today:
            if await send_daily_briefing():
                _last_briefing_date = today
        await asyncio.sleep(MONITOR_INTERVAL_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _background_task
    _background_task = asyncio.create_task(monitor_loop())
    try:
        yield
    finally:
        _background_task.cancel()
        with suppress(asyncio.CancelledError):
            await _background_task


app = FastAPI(title="Crypto Intelligence", version="0.2.0", lifespan=lifespan)


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "mode": "read-only",
        "trading_enabled": False,
        "telegram_configured": bool(TELEGRAM_TOKEN and TELEGRAM_CHAT),
        "monitor_interval_seconds": MONITOR_INTERVAL_SECONDS,
        "daily_briefing_time": BRIEFING_TIME,
        "timezone": str(LOCAL_TZ),
        "market_data_updated_at": _latest_snapshot["updated_at"],
    }


@app.get("/api/markets")
async def markets():
    if _latest_snapshot["updated_at"] is None:
        try:
            await refresh_markets()
        except httpx.HTTPError:
            raise HTTPException(status_code=502, detail="Public market-data provider unavailable")
    return {"provider": "Binance public market data", **_latest_snapshot}


@app.get("/api/analysis/{symbol}")
async def analysis(symbol: str):
    symbol = symbol.upper()
    if symbol not in WATCHLIST:
        raise HTTPException(status_code=404, detail="Symbol is not in WATCHLIST")
    try:
        tickers = await get_json("/api/v3/ticker/24hr", {"symbol": symbol})
        candles = await get_json("/api/v3/klines", {"symbol": symbol, "interval": "1h", "limit": 100})
    except HTTPException:
        raise
    strat = strategist(candles)
    lab_result = lab(candles)
    risk = shield(tickers, strat)
    return coordinator(symbol, tickers, strat, lab_result, risk)


@app.get("/", response_class=HTMLResponse)
async def dashboard():
    try:
        with open("app/static/index.html", encoding="utf-8") as f:
            return f.read()
    except OSError:
        raise HTTPException(status_code=500, detail="Dashboard asset missing")
