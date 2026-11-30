"""Live test — hits the real keyless simple/price endpoint.

Asserts shape only (BTC id 1, ETH id 1027, numeric prices). Skipped
cleanly if offline / the endpoint is unreachable, so the suite stays
green without network.
"""
import unittest

from mossradar.cmc import CMCClient, CMCError


class TestLiveSimplePrice(unittest.TestCase):
    def test_btc_eth_price_shape(self):
        client = CMCClient()
        try:
            data = client.simple_price()
        except (CMCError, OSError) as exc:
            self.skipTest(f"keyless endpoint unreachable: {exc}")
        for coin_id in ("1", "1027"):
            self.assertIn(coin_id, data)
            price = data[coin_id].get("price")
            self.assertIsInstance(price, (int, float))
            self.assertGreater(price, 0)


if __name__ == "__main__":
    unittest.main()
