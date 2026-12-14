"""Resolve only public Avito listing photos. Cache URLs, never image bytes."""
import re
import threading
import time
from urllib.parse import urlsplit

import requests

from avito_scraper import create_session, extract_detail_ad, extract_image_url, is_photo, AvitoScraperError
from auto_market_ai.config import DATA_DIR

_lock = threading.Lock()
_session = create_session()
_next_request = 0.
_pause_until = 0.


def resolve_photo(list_id, url, known=None):
    global _next_request, _pause_until
    if is_photo(known):
        return known
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.netloc != "www.avito.ma" or
            not re.fullmatch(r"/fr/[^/]+/voitures_d_occasion/[^/]+_" + str(list_id) + r"[.]htm", parsed.path)):
        return ""
    cache = DATA_DIR / "photos" / f"{list_id}.txt"
    if cache.exists():
        value = cache.read_text().strip()
        if is_photo(value) and time.time() - cache.stat().st_mtime < 7 * 86400:
            return value
        if not value and time.time() - cache.stat().st_mtime < 86400:
            return ""
    with _lock:
        if time.monotonic() < _pause_until:
            return ""
        time.sleep(max(0, _next_request - time.monotonic()))
        _next_request = time.monotonic() + 1.5
        try:
            response = _session.get(url, timeout=(3, 6), allow_redirects=False)
            if response.status_code in (403, 429):
                _pause_until = time.monotonic() + 600
                return ""
            if response.status_code in (404, 410) or (
                response.is_redirect and response.headers.get("Location", "").startswith(
                    "https://www.avito.ma/fr/maroc/voitures_d_occasion-"
                )
            ):
                photo = ""
            elif response.status_code == 200:
                ad = extract_detail_ad(response.text)
                photo = extract_image_url(ad) if str(ad.get("listId")) == str(list_id) else ""
            else:
                return ""
        except (requests.RequestException, AvitoScraperError, ValueError):
            return ""
        cache.parent.mkdir(exist_ok=True, parents=True)
        cache.write_text(photo)
        return photo
