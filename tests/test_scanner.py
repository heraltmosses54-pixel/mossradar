"""Tests for spike scoring — fixed fixtures, no network."""
import unittest

from mossradar.scanner import median_turnover, normalise_change, rank_spikes, score_coin


def _coin(symbol, volume, mcap, pct24, pct7d, rank=1):
    return {"id": rank, "name": symbol, "symbol": symbol, "cmc_rank": rank,
            "quote": {"USD": {"price": 1.0, "volume_24h": volume,
                              "market_cap": mcap,
                              "percent_change_24h": pct24,
                              "percent_change_7d": pct7d}}}


class TestNormalise(unittest.TestCase):
    def test_bounds(self):
        self.assertEqual(normalise_change(-20), 0.0)
        self.assertEqual(normalise_change(50), 1.0)
        self.assertEqual(normalise_change(100), 1.0)  # clamped
        self.assertEqual(normalise_change(-99), 0.0)  # clamped
        self.assertEqual(normalise_change(None), 0.5)  # neutral on missing

    def test_midpoint(self):
        self.assertAlmostEqual(normalise_change(15), 0.5)


class TestScoring(unittest.TestCase):
    def test_turnover_drives_score(self):
        # 100 coins, identical price moves; the one with 10x turnover wins.
        coins = [_coin(f"C{i}", 1_000_000, 100_000_000, 2.0, 2.0, i + 1)
                 for i in range(99)]
        coins.append(_coin("HOT", 10_000_000, 100_000_000, 2.0, 2.0, 100))
        top = rank_spikes(coins, top_n=3)
        self.assertEqual(top[0]["symbol"], "HOT")
        self.assertGreater(top[0]["score"], top[1]["score"])

    def test_score_range(self):
        coins = [_coin(f"C{i}", 1_000_000, 100_000_000, -50.0, -50.0, i + 1)
                 for i in range(10)]
        for c in rank_spikes(coins):
            self.assertGreaterEqual(c["score"], 0.0)
            self.assertLessEqual(c["score"], 100.0)

    def test_alert_threshold(self):
        # Score >= 70 AND 24h >= 5% -> alert; high score alone is not enough.
        coins = [_coin(f"C{i}", 1_000_000, 100_000_000, 1.0, 1.0, i + 1)
                 for i in range(99)]
        coins.append(_coin("PUMP", 50_000_000, 100_000_000, 40.0, 30.0, 100))
        coins.append(_coin("VOLONLY", 50_000_000, 100_000_000, 1.0, 1.0, 101))
        top = rank_spikes(coins, top_n=200)
        by_sym = {c["symbol"]: c for c in top}
        self.assertTrue(by_sym["PUMP"]["is_alert"])
        self.assertFalse(by_sym["VOLONLY"]["is_alert"])

    def test_zero_market_cap_is_safe(self):
        turnovers = [0.01, 0.0]
        scored = score_coin(_coin("ZERO", 1_000, 0, 5.0, 5.0), turnovers)
        self.assertEqual(scored["turnover"], 0.0)
        self.assertTrue(0.0 <= scored["score"] <= 100.0)

    def test_median_turnover(self):
        coins = [_coin("A", 1_000, 100_000, 0, 0),
                 _coin("B", 2_000, 100_000, 0, 0),
                 _coin("C", 3_000, 100_000, 0, 0)]
        self.assertAlmostEqual(median_turnover(coins), 0.02)


if __name__ == "__main__":
    unittest.main()
