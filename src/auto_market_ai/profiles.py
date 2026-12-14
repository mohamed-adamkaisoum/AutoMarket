"""Buyer preferences and documented benchmarks, independent of price prediction."""
from typing import Literal
import pandas as pd

Profile = Literal["all", "first", "family", "economy", "work", "city", "distance"]

# ADAC breakdowns in Germany in 2024 per 1,000 cars, registration years 2022 to 2015.
ADAC = "https://assets.adac.de/image/upload/v1744788916/ADAC-eV/KOR/Text/PDF/Pannenstatistik_2025_final_nrmvls.pdf"
RATES = {
    "hyundai_tucson": [5.9,7.9,5.9,5.3,7.4,11.1,15.6,18.2],
    "volkswagen_tiguan": [3.1,5.5,5.8,8.5,11,10.5,11,11.4],
    "volkswagen_golf": [2.6,5.4,4.5,5.2,6.6,7.6,9.8,10.5],
    "dacia_sandero": [5.1,6.3,4.6,4.8,6.8,10.1,14.8,14.1],
    "dacia_duster": [2.7,5.6,8.1,9.6,16.1,14.1,21.8,22.9],
    "peugeot_208": [1.8,3.3,6.1,5.3,8,11.6,19.4,20.4],
    "peugeot_2008": [3.5,4.2,6.8,7.2,8.6,15.1,17.7,13.4],
    "opel_corsa": [2.6,3.9,5.3,9,10.6,14.3,18.1,20.2],
    "renault_megane": [1.8,9.4,9.1,14.7,22.8,30.1,35,28.1],
    "renault_clio": [4.7,8.5,16.9,12.7,13.5,17.4,22.7,26],
}
# Matching a version by year, fuel, gearbox and fiscal power is only indicative.
FUEL = {
    "dacia_logan": (2022, 6, "manuelle", "1.5 dCi 95 Essentiel", 4.1, "1-5-dci-95-essentiel/15489"),
    "dacia_sandero": (2022, 6, "manuelle", "1.5 dCi 95 Streetway", 4.1, "1-5-dci-95-streetway-essentiel/15493"),
    "dacia_duster": (2022, 6, "automatique", "1.5 dCi 110 EDC Expression", 4.9, "1-5-dci-110-edc-expression/16343"),
    "renault_clio": (2021, 6, "manuelle", "1.5 dCi 115 Explore", 4.3, "1-5-dci-115-explore/13497"),
    "hyundai_tucson": (2022, 6, "automatique", "1.6 CRDi 136 DCT Ultimate", 4.8, "1-6-crdi-136-7dct-ultimate/15323"),
    "volkswagen_tiguan": (2021, 8, "automatique", "2.0 TDI 150 DSG Carat", 5.3, "2-0-tdi-150-dsg-carat/22328"),
}


def benchmarks(row):
    key = row["brand_model"].replace("mégane","megane")
    if key in ("volkswagen_golf 7","volkswagen_golf 8"):
        key = "volkswagen_golf"
    year = int(row["annee"])
    out = {}
    if key in RATES and 2015 <= year <= 2022:
        out.update(breakdowns=RATES[key][2022-year], source=ADAC,
                   series="Clio / Captur" if key=="renault_clio" else key.replace("_"," "))
    if key in FUEL and row["carburant"]=="diesel":
        start, cv, gearbox, version, rate, slug = FUEL[key]
        if start <= year <= min(start+1,2024) and row["boite_vitesses"]==gearbox and row.get("puissance_fiscale_num")==cv:
            path = key.replace("_","/")
            out.update(litres=rate, version=version,
                       technical=f"https://www.wandaloo.com/archive/{path}/fiche-technique/{slug}.html")
    if row["marque"]=="dacia" and row["carburant"]=="diesel":
        out.update(service=2190, service_url="https://www.dacia.ma/mon-entretien/distribution.html")
    return out


def personalize(frame, profile, age, usage):
    if profile == "all":
        return
    affordable = frame.prix.rank(ascending=False,pct=True)
    parking = frame[["equip_camera_recul","equip_radar_recul"]].max(axis=1)
    doors = frame.nombre_portes_num.apply(lambda v: .5 if pd.isna(v) else float(v>=5))
    compact = frame.modele.isin(["clio","208","corsa","500","polo","sandero","i10","i20","picanto","yaris","swift","micra","fiesta","aygo","c3","ka","twingo"]).astype(float)
    signal = {
        "achat accessible": affordable, "faible kilométrage": usage, "année récente": age,
        "aide au stationnement": parking, "5 portes": doors, "format citadin": compact,
        "climatisation": frame.equip_climatisation, "GPS": frame.equip_gps,
        "Bluetooth": frame.equip_bluetooth, "boîte automatique": frame.boite_vitesses.eq("automatique").astype(float),
        "ABS": frame.equip_abs, "airbags": frame.equip_airbags,
    }
    weights = {
        "first": {"achat accessible":4,"format citadin":2,"aide au stationnement":2,"ABS":1,"airbags":1},
        "family": {"5 portes":4,"airbags":2,"climatisation":2,"ABS":1,"aide au stationnement":1},
        "economy": {"achat accessible":6,"faible kilométrage":2,"année récente":2},
        "work": {"faible kilométrage":3,"année récente":2,"Bluetooth":2,"GPS":2,"climatisation":1},
        "city": {"format citadin":5,"aide au stationnement":3,"boîte automatique":2},
        "distance": {"faible kilométrage":3,"climatisation":2,"GPS":2,"ABS":2,"Bluetooth":1},
    }[profile]
    factors = pd.DataFrame({k: signal[k]*w for k,w in weights.items()})
    frame["similarity_score"] = .55*frame.similarity_score + .45*factors.sum(axis=1)/10
    if "5 portes" in factors:
        factors.loc[frame.nombre_portes_num.isna(), "5 portes"] = 0
    frame["profile_reason"] = factors.apply(lambda row: " · ".join(row[row>0].nlargest(2).index),axis=1)
