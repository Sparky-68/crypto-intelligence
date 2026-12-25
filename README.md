# Crypto Intelligence

A self-hosted, read-only cryptocurrency market intelligence dashboard for Umbrel/Portainer.

## Safety boundary

- Public market-data endpoints only.
- No exchange account credentials, wallet keys, trading permissions, order endpoints, or withdrawal functionality.
- All outputs are informational. Nothing places trades.
- Signals are rule-based observations, not guaranteed predictions or financial advice.

## Features

- Public Binance prices and 24-hour market statistics.
- Configurable watchlist.
- Background market monitoring, independent of an open browser.
- Optional Telegram alerts for watchlist moves of 3% or more over 24 hours.
- Per-symbol/per-direction alert cooldown (4 hours by default).
- Optional daily Telegram briefing (08:00 Europe/London by default).
- Responsive dashboard and basic technical observations.

## Configure

1. Copy `.env.example` to `.env`.
2. Set your watchlist and, if wanted, Telegram bot token and chat ID.
3. Set `TIMEZONE`, `DAILY_BRIEFING_TIME`, and `MONITOR_INTERVAL_SECONDS` as required.
4. Deploy with Docker Compose or Portainer and open port 8080.

Telegram credentials belong only in the server-side `.env` file. Do not commit that file or paste the bot token into chat.

## Data source and limitations

The first implementation uses Binance public market-data endpoints. Availability and symbol coverage depend on that provider. No exchange account is connected.

The Scout threshold is a simple 24-hour percentage move. Strategist uses simple moving averages. Lab reports descriptive returns from a small historical sample; it is not a validated backtest. These are not AI predictions or validated trading signals.

The monitor runs inside the application container. Telegram notifications require valid bot credentials and a chat in which the bot can send messages. If Telegram is not configured, the dashboard and background market refresh still operate.

## Deployment security

The Compose service drops Linux capabilities, enables `no-new-privileges`, uses a read-only root filesystem, and restarts automatically. Keep the dashboard behind a trusted network or authenticated reverse proxy; do not expose the unauthenticated dashboard directly to the public internet.

## Verification status

Source-level foundation only until automated tests, image build, container startup, provider connectivity, and Telegram delivery have been exercised in the target environment. Do not treat outputs as a validated strategy.
