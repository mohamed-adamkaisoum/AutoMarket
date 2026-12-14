import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from fastapi import HTTPException
from auto_market_ai.api.main import app
from auto_market_ai.avito_link import canonical, fetch_listing
from auto_market_ai.profiles import benchmarks

client=TestClient(app)
URL="https://www.avito.ma/fr/rabat/voitures_d_occasion/Clio_12345678.htm"


class Buyers(unittest.TestCase):
    def test_profiles(self):
        for profile in ("first","family","work","economy","city","distance"):
            res=client.post("/search",json={"profile":profile,"budget":200000})
            self.assertEqual(res.status_code,200)
            for row in res.json()["results"]:
                self.assertLessEqual(row["prix"],200000)
                self.assertTrue(0<=row["similarity_score"]<=1)
                self.assertIn("benchmarks",row)
        self.assertEqual(client.post("/search",json={"profile":"bad","budget":200000}).status_code,422)

    def test_url(self):
        self.assertEqual(canonical(URL+"?utm=abc"),(12345678,URL))
        for url in ("https://localhost/vi/12345678.htm","https://avito.ma.example.org/vi/12345678.htm",
                    "https://www.avito.ma/fr/maroc/", "https://user@avito.ma/vi/12345678.htm"):
            with self.assertRaises(HTTPException):
                canonical(url)

    @patch("auto_market_ai.avito_link.create_session")
    def test_removed(self,session):
        resp=session.return_value.__enter__.return_value.get.return_value
        resp.is_redirect=False
        resp.status_code=410
        self.assertEqual(client.post("/avito/analyze",json={"url":URL}).status_code,410)

    @patch("auto_market_ai.avito_link.create_session")
    def test_redirect(self,session):
        resp=session.return_value.__enter__.return_value.get.return_value
        resp.is_redirect=True
        resp.headers={"Location":"https://example.com/vi/12345678.htm"}
        self.assertEqual(client.post("/avito/analyze",json={"url":URL}).status_code,422)

    @patch("auto_market_ai.avito_link.fetch_listing")
    def test_missing(self,fetch):
        fetch.return_value={"car":{"prix":None},"missing":["prix"]}
        self.assertIsNone(client.post("/avito/analyze",json={"url":URL}).json()["analysis"])

    def test_benchmarks(self):
        row=dict(marque="dacia",brand_model="dacia_sandero",annee=2022,carburant="diesel",
                 boite_vitesses="manuelle",puissance_fiscale_num=6)
        self.assertEqual(benchmarks(row)["litres"],4.1)
        self.assertNotIn("litres",benchmarks(dict(row,carburant="essence")))
        self.assertNotIn("breakdowns",benchmarks(dict(row,annee=2025)))
