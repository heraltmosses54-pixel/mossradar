"""Tests for the rule-based explainer — fixed fixtures, no network."""
import unittest

from mossradar.explain import explain_coin
from mossradar.mood import rotation_reading


def _scored(symbol="SOL", pct24=8.2, pct7d=12.0, turnover=0.31,
            percentile=0.95, score=82.0):
    return {"name": "Solana", "symbol": symbol, "score": score,
            "percent_change_24h": pct24, "percent_change_7d": pct7d,
            "turnover": turnover, "turnover_percentile": percentile,
            "volume_24h_usd": 3_100_000_000}


def _listings():
    # Median turnover 0.10 across the fixture list.
    out = []
    for i in range(5):
        out.append({"quote": {"USD": {"volume_24h": 100_000_000,
                                      "market_cap": 1_000_000_000}}})
    return out


class TestExplainer(unittest.TestCase):
    def test_names_numbers_present(self):
        text = explain_coin(_scored(), _listings(), {"btc_dominance": None,
                                                     "altcoin_season_index": None})
        self.assertIn("Solana (SOL)", text)
        self.assertIn("up 8.2%", text)
        self.assertIn("3.1x the top-200 median", text)
        self.assertIn("82/100", text)

    def test_no_catalyst_says_so(self):
        text = explain_coin(_scored(), _listings(), {"btc_dominance": None,
                                                     "altcoin_season_index": None})
        self.assertIn("No catalyst is visible in market data.", text)
        # Never claims a news event.
        for word in ("news", "announced", "partnership", "listing", "whale"):
            self.assertNotIn(word, text.lower())

    def test_rotation_context_when_present(self):
        mood = {"btc_dominance": 58.0, "altcoin_season_index": 82}
        text = explain_coin(_scored(), _listings(), mood)
        self.assertIn("rotation into alts", text)

    def test_down_move_wording(self):
        text = explain_coin(_scored(pct24=-6.5), _listings(),
                            {"btc_dominance": None, "altcoin_season_index": None})
        self.assertIn("is down 6.5%", text)


class TestRotationReading(unittest.TestCase):
    def test_none_when_no_data(self):
        self.assertIsNone(rotation_reading({"btc_dominance": None,
                                            "altcoin_season_index": None}))

    def test_bitcoin_season(self):
        text = rotation_reading({"btc_dominance": 62.0, "altcoin_season_index": 18})
        self.assertIn("Bitcoin season", text)
        self.assertIn("favouring Bitcoin", text)


if __name__ == "__main__":
    unittest.main()
