import unittest

from app.analysis import lab, scout, shield, strategist


def make_candles(closes, volumes=None):
    volumes = volumes or [100.0] * len(closes)
    return [[0, 0, 0, 0, str(close), str(volume)] for close, volume in zip(closes, volumes)]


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
        self.assertEqual(scout([{"symbol": "BTCUSDT", "priceChangePercent": "2.99"}]), [])

    def test_strategist_requires_enough_data(self):
        self.assertEqual(strategist(make_candles([1] * 30))["status"], "insufficient_data")

    def test_strategist_identifies_rising_market(self):
        result = strategist(make_candles(list(range(1, 101))))
        self.assertEqual(result["status"], "observation")
        self.assertEqual(result["trend"], "positive")
        self.assertIn(result["macd_observation"], ("bullish", "bearish", "neutral"))
        self.assertGreater(result["rsi_14"], 50)
        self.assertEqual(result["trend_score_out_of"], 5)


    def test_detects_regular_bullish_divergence(self):
        from app.analysis import detect_divergence
        prices = [10.0] * 40
        oscillator = [50.0] * 40
        prices[8], prices[16] = 8.0, 7.0
        oscillator[8], oscillator[16] = 30.0, 38.0
        result = detect_divergence(prices, oscillator, "RSI")
        self.assertEqual(result["signal"], "bullish")
        self.assertEqual(result["type"], "regular_bullish")

    def test_detects_regular_bearish_divergence(self):
        from app.analysis import detect_divergence
        prices = [10.0] * 40
        oscillator = [50.0] * 40
        prices[8], prices[16] = 12.0, 13.0
        oscillator[8], oscillator[16] = 70.0, 62.0
        result = detect_divergence(prices, oscillator, "MACD")
        self.assertEqual(result["signal"], "bearish")
        self.assertEqual(result["type"], "regular_bearish")

    def test_strategist_returns_all_indicator_groups(self):
        result = strategist(make_candles([100 + (i % 2) for i in range(100)]))
        self.assertIn("ema_20", result)
        self.assertIn("ema_50", result)
        self.assertIn("rsi_14", result)
        self.assertIn("macd_signal", result)
        self.assertIn("bollinger", result)
        self.assertIn("volume_observation", result)
        self.assertIn("signals", result)

    def test_strategist_detects_increasing_volume(self):
        volumes = [100] * 90 + [150] * 10
        result = strategist(make_candles(list(range(1, 101)), volumes))
        self.assertEqual(result["volume_observation"], "increasing")

    def test_strategist_rejects_non_positive_close(self):
        result = strategist(make_candles([100] * 99 + [0]))
        self.assertEqual(result["status"], "invalid_data")

    def test_lab_is_descriptive(self):
        result = lab(make_candles([1, 2, 3, 4]))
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
