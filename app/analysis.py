"""Deterministic market-observation agents. No trading or order functionality exists."""
from statistics import mean

def scout(tickers: list[dict]) -> list[dict]:
    findings = []
    for t in tickers:
        change = float(t.get("priceChangePercent", 0))
        quote_volume = float(t.get("quoteVolume", 0))
        if abs(change) >= 3:
            findings.append({"symbol": t["symbol"], "type": "momentum_watch",
                "direction": "positive" if change > 0 else "negative",
                "change_24h_pct": round(change, 2), "quote_volume": round(quote_volume, 2),
                "reason": f"24-hour move of {change:.2f}%; review volatility and volume."})
    return sorted(findings, key=lambda x: abs(x["change_24h_pct"]), reverse=True)

def strategist(candles: list[list]) -> dict:
    closes = [float(c[4]) for c in candles]
    if len(closes) < 30:
        return {"status": "insufficient_data", "observation": "Not enough candles for an assessment."}
    last = closes[-1]
    short = mean(closes[-7:])
    long = mean(closes[-25:])
    trend = "positive" if short > long else "negative" if short < long else "flat"
    return {"status": "observation", "last_price": last, "sma_7": round(short, 8),
            "sma_25": round(long, 8), "trend": trend,
            "observation": f"7-period average is {'above' if short > long else 'below' if short < long else 'near'} the 25-period average."}

def lab(candles: list[list]) -> dict:
    closes = [float(c[4]) for c in candles]
    if len(closes) < 2:
        return {"status": "insufficient_data"}
    returns = [(b / a - 1) * 100 for a, b in zip(closes, closes[1:]) if a]
    return {"sample_candles": len(closes), "mean_period_return_pct": round(mean(returns), 4),
            "positive_periods_pct": round(sum(x > 0 for x in returns) / len(returns) * 100, 2),
            "note": "Descriptive historical sample only; not a validated backtest or forecast."}

def shield(ticker: dict, strategy: dict) -> dict:
    change = abs(float(ticker.get("priceChangePercent", 0)))
    flags = []
    if change >= 8: flags.append("Very large 24-hour move: elevated volatility.")
    if change >= 15: flags.append("Extreme move: avoid treating indicator output as a reliable entry signal.")
    if strategy.get("status") != "observation": flags.append("Insufficient indicator data.")
    return {"risk_level": "high" if change >= 8 else "moderate" if change >= 4 else "unrated",
            "flags": flags, "gate": "informational_only",
            "note": "This module cannot approve, execute, or place trades."}

def coordinator(symbol: str, ticker: dict, strategy: dict, lab_result: dict, risk: dict) -> dict:
    return {"symbol": symbol, "price": float(ticker.get("lastPrice", 0)),
            "change_24h_pct": float(ticker.get("priceChangePercent", 0)),
            "trend_observation": strategy.get("trend", "unknown"),
            "risk": risk["risk_level"], "risk_flags": risk["flags"],
            "summary": strategy.get("observation", "No trend observation available."),
            "historical_sample": lab_result,
            "disclaimer": "Informational market observations only. Not a recommendation or guaranteed outcome."}
