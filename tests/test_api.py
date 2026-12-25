import unittest
from unittest.mock import AsyncMock, patch

import httpx

from app import main


class ApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        main._latest_snapshot.update(markets=[], scout=[], updated_at=None)
        main._last_monitor_error = None
        main._last_monitor_success = None
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=main.app),
            base_url="http://test",
        )

    async def asyncTearDown(self):
        await self.client.aclose()

    async def test_health_is_read_only_and_reports_watchlist(self):
        response = await self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertFalse(data["trading_enabled"])
        self.assertEqual(data["mode"], "read-only")
        self.assertIn("BTCUSDT", data["watchlist"])

    async def test_health_reports_degraded_monitor(self):
        main._last_monitor_error = "ValueError"
        response = await self.client.get("/api/health")
        self.assertEqual(response.json()["status"], "degraded")
        self.assertEqual(response.json()["last_monitor_error"], "ValueError")

    async def test_markets_returns_selected_watchlist(self):
        ticker = {
            "symbol": "BTCUSDT",
            "lastPrice": "65000",
            "priceChangePercent": "1.2",
            "quoteVolume": "1000000",
        }
        with patch.object(main, "fetch_json", new=AsyncMock(return_value=[ticker])):
            response = await self.client.get("/api/markets")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([x["symbol"] for x in response.json()["markets"]], ["BTCUSDT"])

    async def test_analysis_rejects_symbol_outside_watchlist(self):
        response = await self.client.get("/api/analysis/NOTREAL")
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
