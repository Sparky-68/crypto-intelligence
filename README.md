# Crypto Intelligence

A self-hosted, read-only cryptocurrency market intelligence dashboard for Umbrel/Portainer.

## Safety boundary

- Public market-data endpoints only.
- No exchange account credentials, wallet keys, trading permissions, order endpoints, or withdrawal functionality.
- All outputs are informational. Nothing places trades.
- Signals are rule-based observations, not guaranteed predictions or financial advice.

## Initial scope

- Live public crypto prices and 24-hour market statistics.
- Configurable watchlist.
- Market snapshots and basic technical indicators.
- Separate Scout, Strategist, Lab, Shield, and Coordinator modules.
- Optional Telegram notifications.
- Docker Compose deployment suitable for Portainer.

## Run locally or in Portainer

1. Copy `.env.example` to `.env`.
2. Optionally add a Telegram bot token and chat ID.
3. Deploy with Docker Compose.
4. Open port 8080.

No API key is required for the initial public market-data feed.

## Data source

The first implementation uses Binance public market-data endpoints. Availability and symbol coverage depend on that provider. A future provider adapter can add alternatives.

## Status

Initial foundation. Do not treat the dashboard as a validated trading strategy. Backtesting and live paper-observation are required before relying on any signal.
