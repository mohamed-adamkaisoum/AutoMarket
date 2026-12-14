"""Build the current inventory from the most recent verification of each listing."""
from collections import defaultdict, Counter
from datetime import datetime, timezone, timedelta
import json
import os

import pandas as pd

from refresh_catalog import LIVE, DATA, observations
from avito_scraper import is_photo
from auto_market_ai.preprocessing.cleaning import clean_dataset

TTL = timedelta(hours=48)


def eligible(event, now):
    row = event["row"]
    return (event["status"] == "active" and
            now - datetime.fromisoformat(event["checked_at"]) <= TTL and
            row.get("photo_verified") and is_photo(row.get("image_url")) and row.get("prix") and
            row.get("marque") and row.get("modele"))


def build(events, previous, now):
    latest = {}
    prices = defaultdict(list)
    for ident, price, date in previous:
        prior = prices[int(ident)]
        if not prior or prior[-1]["price"] != float(price):
            prior.append(dict(price=float(price), at=date, source="archive"))
    for event in events:
        key = event["list_id"]
        latest[key] = event
        price = event["row"].get("prix")
        if event["status"] == "active" and price and float(price) > 0:
            if not prices[key] or prices[key][-1]["price"] != float(price):
                prices[key].append(dict(price=float(price), at=event["checked_at"], source="verification"))
    rows = [dict(e["row"], checked_at=e["checked_at"]) for e in latest.values() if eligible(e, now)]
    if not rows:
        return [], prices
    data = clean_dataset(pd.DataFrame(rows))
    data["list_id"] = data.list_id.astype(int)
    records = json.loads(data.to_json(orient="records", force_ascii=False))
    for row in records:
        row["price_history"] = prices[row["list_id"]]
    return records, prices


def publish():
    events = list(observations())
    if not events:
        raise RuntimeError("Aucune observation disponible")
    ids = {event["list_id"] for event in events}
    previous = []
    for path in (DATA / "processed/avito_voitures_v2.csv", DATA / "processed/recent.csv"):
        if path.exists():
            archive = pd.read_csv(path, usecols=["list_id", "prix", "date_publication"])
            previous.extend(archive[archive.list_id.isin(ids)][["list_id", "prix", "date_publication"]]
                            .drop_duplicates("list_id").itertuples(index=False, name=None))
    rows, prices = build(events, previous, datetime.now(timezone.utc))
    latest = {e["list_id"]: e for e in events}
    print(Counter(e["status"] for e in latest.values()), "publiées", len(rows),
          "prix modifiés", sum(len(v)>1 for v in prices.values()))
    history = DATA / "processed/price_history.json"
    history.write_text(json.dumps(prices, ensure_ascii=False), encoding="utf8")
    temp = LIVE.with_suffix(".tmp")
    temp.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf8")
    if os.getenv("DATABASE_URL"):
        import psycopg
        from psycopg.types.json import Jsonb
        with psycopg.connect(os.environ["DATABASE_URL"]) as db:
            db.execute("CREATE TABLE IF NOT EXISTS verified_cars (list_id bigint PRIMARY KEY, payload jsonb NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS car_checks (list_id bigint, checked_at timestamptz, status text, payload jsonb, PRIMARY KEY(list_id, checked_at))")
            db.execute("CREATE TABLE IF NOT EXISTS car_prices (list_id bigint PRIMARY KEY, history jsonb NOT NULL)")
            with db.cursor() as cur:
                cur.executemany("INSERT INTO car_checks VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                                [(e["list_id"], e["checked_at"], e["status"], Jsonb(e["row"])) for e in events])
                cur.executemany("INSERT INTO car_prices VALUES (%s,%s) ON CONFLICT (list_id) DO UPDATE SET history=excluded.history",
                                [(k, Jsonb(v)) for k,v in prices.items()])
                cur.execute("DELETE FROM verified_cars")
                cur.executemany("INSERT INTO verified_cars VALUES (%s,%s)", [(r["list_id"], Jsonb(r)) for r in rows])
    temp.replace(LIVE)
    return len(rows)
