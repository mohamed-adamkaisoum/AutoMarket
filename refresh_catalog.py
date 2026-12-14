"""Collect verified public listings, then publish an independent search snapshot."""
import argparse
import csv
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
import requests
import avito_scraper as av

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
LOG = DATA / "observations.jsonl"
LIVE = DATA / "processed" / "active.json"


def observations():
    if LOG.exists():
        with LOG.open(encoding="utf8") as stream:
            for line in stream:
                yield json.loads(line)


def check(session, key, url):
    if not re.fullmatch(r"https://www[.]avito[.]ma/fr/[^/]+/voitures_d_occasion/[^/]+_" + str(key) + r"[.]htm", url):
        return "unknown", {}
    response = session.get(url, allow_redirects=False, timeout=12)
    if response.status_code in (403, 429):
        raise RuntimeError(f"Avito HTTP {response.status_code}, collecte suspendue")
    if response.status_code in (404, 410) or (
        response.is_redirect and response.headers.get("Location", "").startswith(
            "https://www.avito.ma/fr/maroc/voitures_d_occasion-")):
        return "expired", {}
    if response.status_code != 200:
        return "unknown", {}
    ad = av.extract_detail_ad(response.text)
    if str(ad.get("listId")) != str(key):
        return "unknown", {}
    row = av.row_from_detail_ad(ad, url)
    row["url"] = url
    for field in ("telephone", "vendeur", "description"):
        row.pop(field, None)
    if row["prix"] and av.is_photo(row["image_url"]):
        try:
            image = session.head(row["image_url"], timeout=8, allow_redirects=False)
            if image.status_code in (403, 429):
                raise RuntimeError(f"Photo HTTP {image.status_code}, collecte suspendue")
            row["photo_verified"] = (image.status_code == 200 and
                                     image.headers.get("Content-Type", "").startswith("image/"))
        except requests.RequestException:
            if image.status_code in (403, 429):
                raise RuntimeError(f"Photo HTTP {image.status_code}, collecte suspendue")
            row["photo_verified"] = False
    return "active", row


def collect(pages, limit, archive):
    session = av.create_session()
    candidates = {}
    if LIVE.exists():
        for row in json.loads(LIVE.read_text(encoding="utf8")):
            candidates[int(row["list_id"])] = row["url"]
    pending = {e["list_id"]:e for e in observations()}
    for key, event in pending.items():
        row = event["row"]
        if row.get("prix") and row.get("image_url") and row.get("marque"):
            candidates[key] = row["url"]
    if archive:
        with (DATA / "processed/avito_voitures_v2.csv").open(encoding="utf-8-sig") as stream:
            for row in list(csv.DictReader(stream))[:archive]:
                candidates[int(row["list_id"])] = row["url"]
    fresh = {}
    for page in range(1, pages + 1):
        response = session.get(av.build_listing_url(page), timeout=15)
        response.raise_for_status()
        for ad in av.extract_listing_ads(response.text):
            if ad.get("listId") and ad.get("href"):
                fresh[int(ad["listId"])] = ad["href"]
        time.sleep(1.5)
    candidates.update(list(fresh.items())[:limit])
    print("Fiches à contrôler", len(candidates), flush=True)
    with LOG.open("a", encoding="utf8") as stream:
        for index, (key, url) in enumerate(candidates.items(), 1):
            try:
                status, row = check(session, key, url)
            except (requests.RequestException, av.AvitoScraperError, ValueError, TypeError):
                status, row = "unknown", {}
            event = dict(list_id=key, status=status, checked_at=datetime.now(timezone.utc).isoformat(), row=row)
            stream.write(json.dumps(event, ensure_ascii=False) + "\n")
            stream.flush()
            if index % 10 == 0:
                print(index, flush=True)
            time.sleep(1.5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pages", type=int, default=4)
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--archive", type=int, default=0)
    parser.add_argument("--collect-only", action="store_true")
    parser.add_argument("--publish-only", action="store_true")
    args = parser.parse_args()
    if min(args.pages, args.limit, args.archive) < 0:
        parser.error("Les nombres de pages et de fiches doivent être positifs ou nuls.")
    DATA.mkdir(exist_ok=True)
    LIVE.parent.mkdir(exist_ok=True)
    if not args.publish_only:
        collect(args.pages, args.limit, args.archive)
    if not args.collect_only:
        from publish_catalog import publish
        publish()
