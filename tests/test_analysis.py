import unittest
from app.analysis import scout, strategist, lab, shield

class AnalysisTests(unittest.TestCase):
    def test_scout_flags_large_move(self):
        result = scout([{"symbol": "BTCUSDT", "priceChangePercent": "4.2", "quoteVolume": "100"}])
        self.assertEqual(result[0]["symbol"], "BTCUSDT")
        self.assertEqual(result[0]["direction"], "positive")

    def test_strategist_requires_data(self):
        self.assertEqual(strategist([])["status"], "insufficient_data")

    def test_lab_is_descriptive(self):
        candles = [[0, 0, 0, 0, str(x), 0] for x in range(1, 5)]
        result = lab(candles)
        self.assertEqual(result["sample_candles"], 4)
        self.assertIn("not a validated backtest", result["note"].lower())

    def test_shield_flags_large_move(self):
        result = shield({"priceChangePercent": "9"}, {"status": "observation"})
        self.assertEqual(result["risk_level"], "high")
        self.assertTrue(result["flags"])

if __name__ == "__main__":
    unittest.main()
