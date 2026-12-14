"""Import one public listing, never forward arbitrary URLs or seller contact fields."""
import re
from urllib.parse import urlsplit, unquote, urljoin, quote

import requests
from fastapi import HTTPException
from avito_scraper import create_session, extract_detail_ad, row_from_detail_ad, AvitoScraperError
from auto_market_ai.preprocessing.cleaning import parse_number, normalize_category, FUEL_MAP, TRANSMISSION_MAP
from auto_market_ai.profiles import benchmarks


def canonical(value):
    try:
        parsed = urlsplit(value.strip())
        path = unquote(parsed.path, errors="strict")
    except ValueError:
        raise HTTPException(422,"Lien Avito illisible.")
    match = re.fullmatch(r"/(?:(?:fr|ar)/[^/]+/(?:voitures_d_occasion|voitures|السيارات_المستعملة)/[^/]+_|vi/)([0-9]{5,12})\.htm",path)
    if (parsed.scheme != "https" or parsed.netloc.lower() not in ("avito.ma","www.avito.ma","m.avito.ma")
            or not match or "\\" in path or ".." in path or any(ord(c)<32 for c in path)):
        raise HTTPException(422,"Collez le lien HTTPS d’une annonce automobile Avito Maroc.")
    return int(match[1]), "https://www.avito.ma"+quote(path,safe="/_-.~")


def fetch_listing(value):
    key, url = canonical(value)
    try:
        with create_session() as session:
            for _ in range(3):
                r = session.get(url, allow_redirects=False,timeout=(4,10))
                if r.is_redirect:
                    target = urljoin(url,r.headers["Location"])
                    if "/fr/maroc/voitures_d_occasion-" in target:
                        raise HTTPException(410,"Annonce retirée ou indisponible sur Avito.")
                    other, url = canonical(target)
                    if key != other:
                        raise HTTPException(422,"La redirection ne correspond pas à l’annonce.")
                    continue
                if r.status_code in (404,410):
                    raise HTTPException(410,"Annonce retirée ou indisponible sur Avito.")
                r.raise_for_status()
                ad = extract_detail_ad(r.text)
                break
            else:
                raise HTTPException(422,"Lien redirigé trop de fois.")
    except (requests.RequestException, AvitoScraperError, ValueError):
        raise HTTPException(502,"Avito est inaccessible. Réessayez plus tard ou collez le texte de l’annonce.")
    if str(ad.get("listId")) != str(key):
        raise HTTPException(422,"Identifiant d’annonce différent de celui du lien.")
    row = row_from_detail_ad(ad,url)
    if not row["marque"] or not row["modele"]:
        raise HTTPException(422,"Marque ou modèle absent. Utilisez le formulaire manuel.")
    car = {k:row[k] for k in ("marque","modele","ville","etat","premiere_main","equipements",
                                "type_vendeur","puissance_fiscale")}
    car["titre"] = row["titre"][:500]
    for name in ("prix","annee","kilometrage","nombre_portes"):
        number = parse_number(row[name])
        car[name] = int(number) if number is not None else None
    car["carburant"] = normalize_category(row["carburant"],FUEL_MAP)
    car["boite_vitesses"] = normalize_category(row["boite_vitesses"],TRANSMISSION_MAP)
    missing = [k for k in ("prix","annee","kilometrage","carburant","boite_vitesses")
               if car[k] in (None, "", "unknown") or (k=="prix" and car[k]<=0)]
    refs = {}
    if car["annee"]:
        brand = normalize_category(car["marque"])
        refs = benchmarks({**car,"marque":brand,"brand_model":brand+"_"+normalize_category(car["modele"]),
                           "puissance_fiscale_num":parse_number(car["puissance_fiscale"])})
    return dict(car=car, list_id=key, url=url, image_url=row["image_url"], missing=missing, benchmarks=refs)
