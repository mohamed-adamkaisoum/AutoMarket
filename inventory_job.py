"""Single Windows worker for the verified Avito inventory."""
from datetime import datetime, timedelta, timezone
import json
import os
import time
import traceback
import msvcrt

import requests

from refresh_catalog import DATA, LOG, LIVE, av, check, observations
from publish_catalog import publish, eligible

TARGET = 10000
STATE = DATA / "inventory_status.json"
LOCK = DATA / "inventory.lock"


def now():
    return datetime.now(timezone.utc)


def save(state, phase):
    state.update(phase=phase, updated=now().isoformat())
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2), encoding="utf8")
    tmp.replace(STATE)


def run(state):
    session = av.create_session()
    latest = {e["list_id"]: e for e in observations()}
    seen = {key for key,e in latest.items()
            if now()-datetime.fromisoformat(e["checked_at"]) < timedelta(hours=16)}
    existing = json.loads(LIVE.read_text(encoding="utf8")) if LIVE.exists() else []
    due = sorted((r for r in existing if r["list_id"] not in seen), key=lambda r:r["checked_at"])
    state.update(active=publish() if latest else 0, due=len(due))
    pending = errors = potential = 0

    def flush():
        nonlocal pending, potential
        if pending:
            state["active"] = publish()
            state["pending"] = 0
            pending = potential = 0
            save(state, "published")

    def visit(key, url, phase):
        nonlocal pending, errors, potential
        if key in seen:
            return
        seen.add(key)
        try:
            status, row = check(session, key, url)
        except (requests.RequestException, av.AvitoScraperError, ValueError, TypeError):
            status, row = "unknown", {}
        event = dict(list_id=key, status=status, checked_at=now().isoformat(), row=row)
        with LOG.open("a", encoding="utf8") as stream:
            stream.write(json.dumps(event, ensure_ascii=False) + "\n")
        pending += 1
        errors = errors + 1 if status == "unknown" else 0
        potential += int(bool(eligible(event, now())))
        state["checked"] += 1
        state[status + "_checks"] += 1
        state["pending"] = pending
        save(state, phase)
        if errors >= 10:
            raise RuntimeError("10 fiches indéterminées consécutives")
        batch = 25 if state["checked"] <= 25 else (200 if state["active"] < 1000 else 600)
        if pending >= batch or (phase == "discovery" and potential + state["active"] >= TARGET):
            flush()
        time.sleep(1.5)

    try:
        for row in due:
            visit(row["list_id"], row["url"], "recheck")
        flush()
        stale = 0
        for page in range(1, 1501):
            if state["active"] >= TARGET:
                break
            state["page"] = page
            save(state, "discovery")
            response = session.get(av.build_listing_url(page), timeout=20)
            response.raise_for_status()
            candidates = av.extract_listing_ads(response.text)
            time.sleep(1.5)
            before = state["checked"]
            for ad in candidates:
                if not ad.get("listId") or not ad.get("href"):
                    continue
                key = int(ad["listId"])
                if not av.is_photo(av.extract_image_url(ad)) or not av.normalize_price(ad.get("price"))[0]:
                    continue
                visit(key, ad["href"], "discovery")
                if state["active"] >= TARGET:
                    break
            stale = stale + 1 if state["checked"] == before else 0
            if not candidates or (stale >= 6 and page >= state["resume_page"]):
                break
    finally:
        flush()
    save(state, "complete" if state["active"] >= TARGET else "partial")


if __name__ == "__main__":
    with LOCK.open("a+b") as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            print("Collecte déjà en cours")
            raise SystemExit(0)
        prior = json.loads(STATE.read_text()) if STATE.exists() else {}
        state = dict(pid=os.getpid(), started=now().isoformat(), target=TARGET, checked=0,
                     active_checks=0, expired_checks=0, unknown_checks=0,
                     resume_page=max(prior.get("page", 0), 6), page=0)
        save(state, "starting")
        try:
            run(state)
        except Exception as exc:
            state["error"] = type(exc).__name__ + " " + str(exc)[:150]
            save(state, "failed")
            traceback.print_exc()
            raise SystemExit(1)
