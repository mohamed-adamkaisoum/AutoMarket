import unittest
import pandas as pd
from fastapi.testclient import TestClient
from auto_market_ai.api.main import app
from auto_market_ai.ml.predict import apply_market_reference, load_model

client = TestClient(app)


class Portfolio(unittest.TestCase):
    def test_budget(self):
        for budget in (100000, 150000, 200000):
            rows = client.post("/search", json=dict(budget=budget, top_n=24)).json()["results"]
            self.assertLessEqual(len(rows), 24)
            self.assertTrue(all(r["prix"] <= budget and 0 <= r["similarity_score"] <= 1 for r in rows))

    def test_deal(self):
        car = dict(marque="Dacia", modele="Logan", annee=2019, kilometrage=100000,
                   carburant="Diesel", boite_vitesses="Manuelle", ville="Casablanca", prix=110000)
        deal = client.post("/deal-analysis", json=car).json()
        self.assertLess(deal["estimated_low"], deal["predicted_price"])
        self.assertGreater(deal["estimated_high"], deal["predicted_price"])
        self.assertEqual(len(deal["factors"]), 5)
        car["prix"] *= 2
        self.assertEqual(client.post("/predict", json=car).json()["predicted_price"], deal["predicted_price"])

    def test_reference(self):
        data = pd.DataFrame(dict(prix=[10000, 300000], marque="x", ville="y", brand_model="x_z", annee=2018))
        ref = apply_market_reference(data, load_model())
        self.assertEqual(ref.brand_model_year_median_price.nunique(), 1)

    def test_dashboard(self):
        for path in ("/market-signals", "/catalog/facets", "/model-metrics"):
            self.assertEqual(client.get(path).status_code, 200)

    def test_recent_listing(self):
        rows = client.post("/search", json=dict(budget=5000000, recent=True)).json()["results"]
        if not rows:
            self.skipTest("Aucune fiche récente disponible")
        row = rows[0]
        details = client.get("/listing/" + str(row["list_id"])).json()
        self.assertEqual(row["estimate"], details["predicted_price"])
        self.assertTrue(row["image_url"].startswith("https://content.avito.ma/"))
        self.assertLessEqual(pd.Timestamp.now(tz="UTC") - pd.Timestamp(row["checked_at"]), pd.Timedelta(hours=48))

    def test_only_verified_cards(self):
        from auto_market_ai.catalog import load_catalog
        from avito_scraper import is_photo
        data = load_catalog()
        self.assertTrue(data.list_id.is_unique)
        for row in data.itertuples():
            self.assertTrue(is_photo(row.image_url))
            self.assertTrue(row.photo_verified)
            self.assertEqual(row.prix, row.price_history[-1]["price"])
            self.assertLessEqual(pd.Timestamp.now(tz="UTC") - pd.Timestamp(row.checked_at), pd.Timedelta(hours=48))
        for endpoint in ("/recommendations", "/search"):
            results = client.post(endpoint, json={"budget": 5000000, "top_n":50}).json()["results"]
            self.assertEqual(len(results), min(len(data), 50))
            self.assertTrue(all(r["list_id"] in set(data.list_id) for r in results))
