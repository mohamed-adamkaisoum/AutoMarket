import unittest
from types import SimpleNamespace
import pandas as pd
from auto_market_ai.ml.v3 import specs, confidence
from auto_market_ai.ml.train import build_market_reference
from auto_market_ai.ml.predict import apply_market_reference


class Features(unittest.TestCase):
    def test_engine(self):
        self.assertEqual(specs("Tiguan R-Line 2,0 TDI 150 ch", "standard"), ("rline","tdi",2.,150))
        self.assertEqual(specs("Clio Intens 1.5 dCi", "standard")[:3], ("intens","dci",1.5))
        self.assertEqual(specs("Ford 2021 70000 km 7 CV", "standard"), ("standard","unknown",-1.,-1))

    def test_no_target(self):
        frame = pd.DataFrame(dict(brand_model=["m_x"],marque=["m"],ville=["r"],annee=[2020],
                                  car_age=[6],prix=[120000]))
        ref = dict(market_reference=build_market_reference(frame))
        frame.prix = 250000
        self.assertAlmostEqual(apply_market_reference(frame, ref).age_adjusted_price.iloc[0],120000)

    def test_unknown(self):
        row = SimpleNamespace(brand_model="unknown", annee=2020, premium_brand=1,
                              carburant="diesel", boite_vitesses="manuelle")
        artifact = dict(counts={},calibration={"premium_rare":dict(n=120,lo=-.2,hi=.3,within_10=.8)})
        result = confidence(row,artifact,100000)
        self.assertEqual(result["confidence"],"faible")
        self.assertEqual(result["estimated_low"],80000)

    def test_active_prediction(self):
        from auto_market_ai.config import MODEL_VERSION
        from auto_market_ai.ml.predict import predict_price_ranges, explain
        if MODEL_VERSION != "v3":
            self.skipTest("Modèle V2 actif")
        row = dict(marque="Volkswagen", modele="Tiguan", annee=2019,
                   carburant="Diesel", boite_vitesses="Automatique", kilometrage=92000,
                   titre="Tiguan R-Line 2.0 TDI")
        output = predict_price_ranges([row, dict(row, marque="inconnue")])
        self.assertEqual(len(output),2)
        self.assertEqual(output[1]["confidence"],"faible")
        self.assertGreater(output[0]["calibration_size"],0)
        self.assertEqual(len(explain(row)),5)

    def test_api_confidence(self):
        from fastapi.testclient import TestClient
        from auto_market_ai.api.main import app
        from auto_market_ai.config import MODEL_VERSION
        if MODEL_VERSION != "v3":
            self.skipTest("Modèle V2 actif")
        client = TestClient(app)
        car = dict(marque="Audi", modele="A3", titre="S-line 2.0 TDI", annee=2020,
                   kilometrage=80000,carburant="Diesel",boite_vitesses="Automatique",prix=270000)
        estimate = client.post("/predict",json=car).json()
        details = client.post("/deal-analysis",json=car).json()
        self.assertIn(estimate["confidence"], ["faible","modérée","élevée"])
        self.assertEqual(estimate["predicted_price"],details["predicted_price"])
        self.assertEqual(estimate["support"],details["support"])
        self.assertLessEqual(estimate["estimated_low"],estimate["predicted_price"])
        self.assertGreaterEqual(estimate["estimated_high"],estimate["predicted_price"])
