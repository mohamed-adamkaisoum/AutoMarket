import unittest
from datetime import datetime, timedelta, timezone

from publish_catalog import build, eligible

NOW = datetime.now(timezone.utc)


def event(status="active", hours=1, price="95000"):
    return dict(list_id=123, status=status, checked_at=(NOW-timedelta(hours=hours)).isoformat(),
                row=dict(list_id="123", prix=price, marque="Dacia", modele="Logan",
                         annee="2018", kilometrage="80000", photo_verified=True,
                         image_url="https://content.avito.ma/classifieds/images/234?t=images"))


class Inventory(unittest.TestCase):
    def test_expiry(self):
        for status in ("expired", "unknown"):
            rows, prices = build([event(), event(status, 0)], [], NOW)
            self.assertFalse(rows)
            self.assertEqual(len(prices[123]), 1)
        self.assertFalse(eligible(event(hours=49), NOW))

    def test_missing_photo(self):
        record = event()
        record["row"]["photo_verified"] = False
        self.assertFalse(eligible(record, NOW))

    def test_price_changes(self):
        rows, history = build([event(hours=2), event(), event(hours=0, price="90000")],
                              [(123, 100000, "2026-01-02")], NOW)
        self.assertEqual([p["price"] for p in history[123]], [100000, 95000, 90000])
        self.assertEqual(rows[0]["prix"], 90000)

    def test_return_after_temporary_failure(self):
        rows, history = build([event(hours=3), event("unknown", 2), event()], [], NOW)
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(history[123]), 1)

    def test_missing_price(self):
        self.assertFalse(eligible(event(price=""), NOW))
