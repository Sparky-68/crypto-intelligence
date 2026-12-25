"""Deterministic market-observation indicators. No trading or order functionality exists."""
from math import sqrt
from statistics import mean, pstdev


def ema(values: list[float], period: int) -> float:
    if len(values) < period:
        raise ValueError("Not enough values for EMA")
    multiplier = 2 / (period + 1)
    result = mean(values[:period])
    for value in values[period:]:
        result = (value * multiplier) + (result * (1 - multiplier))
    return result


def rsi(values: list[float], period: int = 14) -> float:
    if len(values) <= period:
        raise ValueError("Not enough values for RSI")
    changes = [b - a for a, b in zip(values, values[1:])]
    gains = [max(change, 0) for change in changes[-period:]]
    losses = [max(-change, 0) for change in changes[-period:]]
    average_gain, average_loss = mean(gains), mean(losses)
    if average_loss == 0:
        return 100.0 if average_gain > 0 else 50.0
    relative_strength = average_gain / average_loss
    return 100 - (100 / (1 + relative_strength))



def _pivot_indices(values: list[float], kind: str, radius: int = 3) -> list[int]:
    pivots = []
    for index in range(radius, len(values) - radius):
        window = values[index - radius:index + radius + 1]
        left, right = values[index - radius:index], values[index + 1:index + radius + 1]
        if kind == "low" and values[index] < min(left) and values[index] < min(right):
            pivots.append(index)
        elif kind == "high" and values[index] > max(left) and values[index] > max(right):
            pivots.append(index)
    return pivots


def detect_divergence(prices: list[float], oscillator: list[float], name: str) -> dict:
    """Compare the oscillator at the latest two confirmed price swing points."""
    result = {"indicator": name, "signal": "none", "type": "none", "swing_indices": []}
    if len(prices) != len(oscillator) or len(prices) < 15:
        result["signal"] = "insufficient_data"
        return result

    lows = [i for i in _pivot_indices(prices, "low") if oscillator[i] is not None]
    highs = [i for i in _pivot_indices(prices, "high") if oscillator[i] is not None]
    if len(lows) >= 2:
        first, second = lows[-2:]
        if prices[second] < prices[first] and oscillator[second] > oscillator[first]:
            result = {"indicator": name, "signal": "bullish", "type": "regular_bullish",
                      "swing_indices": [first, second],
                      "price_change_pct": round((prices[second] / prices[first] - 1) * 100, 3),
                      "oscillator_change": round(oscillator[second] - oscillator[first], 3)}
    if len(highs) >= 2:
        first, second = highs[-2:]
        if prices[second] > prices[first] and oscillator[second] < oscillator[first]:
            bearish = {"indicator": name, "signal": "bearish", "type": "regular_bearish",
                       "swing_indices": [first, second],
                       "price_change_pct": round((prices[second] / prices[first] - 1) * 100, 3),
                       "oscillator_change": round(oscillator[second] - oscillator[first], 3)}
            if result["signal"] == "none":
                result = bearish
            elif result["signal"] != "bearish":
                result["signal"] = "mixed"
                result["type"] = "conflicting_divergence"
    return result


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
    if len(candles) < 35:
        return {"status": "insufficient_data", "observation": "At least 35 hourly candles are required for the indicator set."}
    closes = [float(c[4]) for c in candles]
    volumes = [float(c[5]) for c in candles]
    if any(value <= 0 for value in closes):
        return {"status": "invalid_data", "observation": "Candle data contains a non-positive closing price."}

    last = closes[-1]
    sma_7, sma_25 = mean(closes[-7:]), mean(closes[-25:])
    ema_20, ema_50 = ema(closes, 20), ema(closes, 50) if len(closes) >= 50 else None
    rsi_14 = rsi(closes, 14)

    macd_series = []
    for index in range(26, len(closes) + 1):
        segment = closes[:index]
        macd_series.append(ema(segment, 12) - ema(segment, 26))
    macd_line = macd_series[-1]
    signal_line = ema(macd_series, 9) if len(macd_series) >= 9 else None
    macd_state = ("bullish" if macd_line > signal_line else "bearish" if macd_line < signal_line else "neutral") if signal_line is not None else "insufficient_data"

    band_values = closes[-20:]
    band_mid = mean(band_values)
    band_width = 2 * pstdev(band_values)
    upper_band, lower_band = band_mid + band_width, band_mid - band_width
    band_position = ((last - lower_band) / (upper_band - lower_band) * 100) if upper_band != lower_band else 50.0

    recent_volume, previous_volume = mean(volumes[-10:]), mean(volumes[-20:-10])
    volume_state = "increasing" if recent_volume > previous_volume * 1.05 else "decreasing" if recent_volume < previous_volume * 0.95 else "stable"

    # Build aligned oscillator histories so divergence compares values at the same price swings.
    rsi_series = [None] * len(closes)
    for index in range(14, len(closes)):
        rsi_series[index] = rsi(closes[:index + 1], 14)
    macd_aligned = [None] * len(closes)
    for index in range(25, len(closes)):
        segment = closes[:index + 1]
        macd_aligned[index] = ema(segment, 12) - ema(segment, 26)
    divergences = [
        detect_divergence(closes, rsi_series, "RSI"),
        detect_divergence(closes, macd_aligned, "MACD"),
    ]
    active_divergences = [item for item in divergences if item["signal"] in ("bullish", "bearish", "mixed")]

    signals = {
        "sma": "positive" if sma_7 > sma_25 else "negative" if sma_7 < sma_25 else "neutral",
        "ema": "positive" if last > ema_20 and (ema_50 is None or ema_20 > ema_50) else "negative" if last < ema_20 and (ema_50 is None or ema_20 < ema_50) else "neutral",
        "rsi": "positive" if rsi_14 > 50 else "negative" if rsi_14 < 50 else "neutral",
        "macd": "positive" if macd_state == "bullish" else "negative" if macd_state == "bearish" else "neutral",
        "price_vs_ema20": "positive" if last > ema_20 else "negative" if last < ema_20 else "neutral",
    }
    positive = sum(value == "positive" for value in signals.values())
    negative = sum(value == "negative" for value in signals.values())
    score = positive - negative
    overall = "positive" if score >= 2 else "negative" if score <= -2 else "mixed"
    return {
        "status": "observation", "last_price": round(last, 8),
        "sma_7": round(sma_7, 8), "sma_25": round(sma_25, 8),
        "ema_20": round(ema_20, 8), "ema_50": round(ema_50, 8) if ema_50 is not None else None,
        "rsi_14": round(rsi_14, 2), "macd": round(macd_line, 8),
        "macd_signal": round(signal_line, 8) if signal_line is not None else None,
        "macd_observation": macd_state,
        "bollinger": {"upper": round(upper_band, 8), "middle": round(band_mid, 8),
                      "lower": round(lower_band, 8), "position_pct": round(band_position, 2)},
        "volume_observation": volume_state,
        "divergence": {"status": "detected" if active_divergences else "none",
                       "signals": active_divergences,
                       "note": "Potential momentum divergence only; it is not a confirmed reversal."},
        "signals": signals, "positive_signals": positive, "negative_signals": negative,
        "trend_score": score, "trend_score_out_of": len(signals), "trend": overall,
        "observation": f"{positive} positive and {negative} negative directional indicators; overall reading is {overall}.",
        "indicator_note": "RSI, MACD, moving averages, Bollinger Bands and volume are descriptive indicators, not forecasts."
    }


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
            "trend_indicators": strategy,
            "risk": risk["risk_level"], "risk_flags": risk["flags"],
            "summary": strategy.get("observation", "No trend observation available."),
            "historical_sample": lab_result,
            "disclaimer": "Informational market observations only. Not a recommendation or guaranteed outcome."}
