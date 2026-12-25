import unittest

from app.analysis import lab, scout, shield, strategist


class AnalysisTests(unittest.TestCase):
    def test_scout_flags_threshold_and_direction(self):
        result = scout([
            {"symbol": "BTCUSDT", "priceChangePercent": "3.0", "quoteVolume": "100"},
            {"symbol": "ETHUSDT", "priceChangePercent": "-4.2", "quoteVolume": "200"},
            {"symbol": "SOLUSDT", "priceChangePercent": "2.99", "quoteVolume": "300"},
        ])
        self.assertEqual([item["symbol"] for item in result], ["ETHUSDT", "BTCUSDT"])
        self.assertEqual(result[0]["direction"], "negative")
        self.assertEqual(result[1]["direction"], "positive")

    def test_scout_ignores_small_moves(self):
        self.assertEqual(
            scout([{"symbol": "BTCUSDT", "priceChangePercent": "2.99"}]),
            [],
        )

    def test_strategist_requires_data(self):
        self.assertEqual(strategist([])["status"], "insufficient_data")

    def test_strategist_identifies_positive_average_relationship(self):
        candles = [[0, 0, 0, 0, str(x), 0] for x in range(1, 31)]
        result = strategist(candles)
        self.assertEqual(result["status"], "observation")
        self.assertEqual(result["trend"], "positive")

    def test_lab_is_descriptive(self):
        candles = [[0, 0, 0, 0, str(x), 0] for x in range(1, 5)]
        result = lab(candles)
        self.assertEqual(result["sample_candles"], 4)
        self.assertIn("not a validated backtest", result["note"].lower())

    def test_shield_flags_large_move(self):
        result = shield({"priceChangePercent": "9"}, {"status": "observation"})
        self.assertEqual(result["risk_level"], "high")
        self.assertTrue(result["flags"])

    def test_shield_marks_missing_indicator_data(self):
        result = shield({"priceChangePercent": "1"}, {"status": "insufficient_data"})
        self.assertEqual(result["risk_level"], "unrated")
        self.assertIn("Insufficient indicator data.", result["flags"])


if __name__ == "__main__":
    unittest.main()
