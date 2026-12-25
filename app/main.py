import os
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
import httpx
from app.analysis import scout, strategist, lab, shield, coordinator

app = FastAPI(title="Crypto Intelligence", version="0.1.0")
BASE = "https://api.binance.com"
WATCHLIST = [s.strip().upper() for s in os.getenv("WATCHLIST", "BTCUSDT,ETHUSDT,SOLUSDT").split(",") if s.strip()]

async def get_json(path: str, params: dict | None = None):
    try:
        async with httpx.AsyncClient(timeout=12) as client:
            response = await client.get(BASE + path, params=params)
            response.raise_for_status()
            return response.json()
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Public market-data provider unavailable: {exc.__class__.__name__}")

@app.get("/api/health")
async def health():
    return {"status": "ok", "mode": "read-only", "trading_enabled": False}

@app.get("/api/markets")
async def markets():
    data = await get_json("/api/v3/ticker/24hr")
    by_symbol = {x["symbol"]: x for x in data}
    selected = [by_symbol[s] for s in WATCHLIST if s in by_symbol]
    return {"provider": "Binance public market data", "markets": selected, "scout": scout(selected)}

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
