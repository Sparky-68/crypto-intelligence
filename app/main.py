import os
import time
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
import httpx
from app.analysis import scout, strategist, lab, shield, coordinator

app = FastAPI(title="Crypto Intelligence", version="0.1.0")
BASE = "https://api.binance.com"
WATCHLIST = [s.strip().upper() for s in os.getenv("WATCHLIST", "BTCUSDT,ETHUSDT,SOLUSDT").split(",") if s.strip()]
TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT = os.getenv("TELEGRAM_CHAT_ID", "").strip()
_alert_last_sent: dict[str, float] = {}
ALERT_COOLDOWN_SECONDS = 4 * 60 * 60

async def get_json(path: str, params: dict | None = None):
    try:
        async with httpx.AsyncClient(timeout=12) as client:
            response = await client.get(BASE + path, params=params)
            response.raise_for_status()
            return response.json()
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Public market-data provider unavailable: {exc.__class__.__name__}")

async def send_telegram_alerts(findings: list[dict]):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT:
        return
    now = time.time()
    for item in findings:
        key = item["symbol"] + ":" + item["direction"]
        if now - _alert_last_sent.get(key, 0) < ALERT_COOLDOWN_SECONDS:
            continue
        message = (f"Crypto Intelligence — market observation\\n{item['symbol']}\\n"
                   f"24h change: {item['change_24h_pct']:.2f}%\\n"
                   f"{item['reason']}\\nInformational only; no trade has been placed.")
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.post(
                    f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
                    json={"chat_id": TELEGRAM_CHAT, "text": message})
                response.raise_for_status()
            _alert_last_sent[key] = now
        except httpx.HTTPError:
            # A notification failure must not interrupt market-data delivery.
            continue

@app.get("/api/health")
async def health():
    return {"status": "ok", "mode": "read-only", "trading_enabled": False,
            "telegram_configured": bool(TELEGRAM_TOKEN and TELEGRAM_CHAT)}

@app.get("/api/markets")
async def markets():
    data = await get_json("/api/v3/ticker/24hr")
    by_symbol = {x["symbol"]: x for x in data}
    selected = [by_symbol[s] for s in WATCHLIST if s in by_symbol]
    findings = scout(selected)
    await send_telegram_alerts(findings)
    return {"provider": "Binance public market data", "markets": selected, "scout": findings}

@app.get("/api/analysis/{symbol}")
async def analysis(symbol: str):
    symbol = symbol.upper()
    if symbol not in WATCHLIST:
        raise HTTPException(status_code=404, detail="Symbol is not in WATCHLIST")
    tickers = await get_json("/api/v3/ticker/24hr", {"symbol": symbol})
    candles = await get_json("/api/v3/klines", {"symbol": symbol, "interval": "1h", "limit": 100})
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
