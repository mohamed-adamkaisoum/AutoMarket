import { Ownership } from "../components/Ownership";
import type { Benchmarks } from "../types";
import { Clipboard, Info, Loader2, Sparkles, Wand2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useLocation } from "react-router-dom";
import { getJson, postJson } from "../api/client";
import { DealBadge } from "../components/DealBadge";
import { ListingCard } from "../components/ListingCard";
import type { CarInput, DealAnalysis, Listing } from "../types";
import { dealLabel, formatMAD } from "../utils/format";

const initialCar: CarInput = {
  marque: "volkswagen",
  modele: "touareg",
  annee: 2021,
  kilometrage: 143600,
  carburant: "diesel",
  boite_vitesses: "automatique",
  puissance_fiscale: "12",
  etat: "bon",
  ville: "casablanca",
  premiere_main: "non",
  nombre_portes: 5,
  equipements: "ABS, Airbags, Climatisation, GPS, Cuir, Radar de recul",
  type_vendeur: "shop",
  prix: 529000,
};

const brands = [
  "volkswagen",
  "renault",
  "peugeot",
  "dacia",
  "hyundai",
  "toyota",
  "mercedes-benz",
  "mercedes",
  "bmw",
  "audi",
  "ford",
  "fiat",
  "citroen",
  "nissan",
  "kia",
  "seat",
  "skoda",
  "opel",
  "jeep",
  "range rover",
  "land rover",
];

const cities = [
  "casablanca",
  "rabat",
  "marrakech",
  "tanger",
  "fes",
  "meknes",
  "agadir",
  "kenitra",
  "temara",
  "sale",
  "oujda",
  "tetouan",
  "mohammedia",
  "el jadida",
];

const equipmentNeedles = [
  "ABS",
  "Airbags",
  "Climatisation",
  "GPS",
  "Cuir",
  "Radar de recul",
  "Camera de recul",
  "Bluetooth",
  "Jantes aluminium",
  "Toit ouvrant",
];

function normalizeText(value: string) {
  return value
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
}

function parseNumber(value: string) {
  const match = value.replace(/\u202f/g, " ").match(/\d[\d\s.,]*/);
  if (!match) return undefined;
  const cleaned = match[0].replace(/[^\d]/g, "");
  return cleaned ? Number(cleaned) : undefined;
}

function findNumber(text: string, pattern: RegExp) {
  const match = text.match(pattern);
  return match ? parseNumber(match[0]) : undefined;
}

function parseListingText(text: string): Partial<CarInput> {
  const normalized = normalizeText(text);
  const patch: Partial<CarInput> = {};

  const price =
    findNumber(normalized, /\d[\d\s.,]*(?:dh|dhs|mad|dirham|dirhams)/i) ??
    findNumber(normalized, /(?:prix|price)\D{0,12}\d[\d\s.,]*/i);
  if (price) patch.prix = price;

  const mileage = findNumber(normalized, /\d[\d\s.,]*(?:km|kilometres|kilometrage)/i);
  if (mileage) patch.kilometrage = mileage;

  const year = normalized.match(/\b(19[8-9]\d|20[0-3]\d)\b/);
  if (year) patch.annee = Number(year[0]);

  const fiscal = normalized.match(/(?:cv|chevaux|puissance fiscale)\D{0,12}(\d{1,2})/);
  if (fiscal) patch.puissance_fiscale = fiscal[1];

  if (normalized.includes("diesel")) patch.carburant = "diesel";
  else if (normalized.includes("essence")) patch.carburant = "essence";
  else if (normalized.includes("hybride")) patch.carburant = "hybride";
  else if (normalized.includes("electrique")) patch.carburant = "electrique";

  if (normalized.includes("automatique") || normalized.includes(" bva") || normalized.includes(" boite auto")) {
    patch.boite_vitesses = "automatique";
  } else if (normalized.includes("manuelle") || normalized.includes(" bvm")) {
    patch.boite_vitesses = "manuelle";
  }

  const city = cities.find((item) => normalized.includes(item));
  if (city) patch.ville = city;

  const brand = brands.find((item) => normalized.includes(item));
  if (brand) {
    patch.marque = brand === "mercedes" ? "mercedes-benz" : brand;
    const afterBrand = normalized.split(brand)[1]?.trim().split(/[\n,|/-]/)[0];
    const model = afterBrand?.match(/^[a-z0-9][a-z0-9\s-]{1,24}/)?.[0].trim();
    if (model && !["a vendre", "occasion", "diesel", "essence"].includes(model)) {
      patch.modele = model;
    }
  }

  if (normalized.includes("excellent")) patch.etat = "excellent";
  else if (normalized.includes("tres bon")) patch.etat = "tres bon";
  else if (normalized.includes("bon etat")) patch.etat = "bon";

  if (normalized.includes("premiere main") || normalized.includes("1ere main")) patch.premiere_main = "oui";
  else if (normalized.includes("deuxieme main") || normalized.includes("2eme main")) patch.premiere_main = "non";

  const doors = normalized.match(/(\d)\s*(?:portes|porte)/);
  if (doors) patch.nombre_portes = Number(doors[1]);

  const equipment = equipmentNeedles.filter((item) => normalized.includes(normalizeText(item)));
  if (equipment.length > 0) patch.equipements = equipment.join(", ");

  return patch;
}

type DealRouteState = {
  listId?:number; profile?:string; benchmarks?:Benchmarks;
  autoAnalyze?: boolean;
  car?: Partial<CarInput>;
};

function Field({
  label,
  value,
  onChange,
  type = "text",
}: {
  label: string;
  value: string | number;
  type?: "text" | "number";
  onChange: (value: string) => void;
}) {
  return (
    <label className="field">
      <span>{label}</span>
      <input value={value} type={type} onChange={(e) => onChange(e.target.value)} />
    </label>
  );
}

function SelectField({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: string;
  options: { value: string; label: string }[];
  onChange: (value: string) => void;
}) {
  return (
    <label className="field">
      <span>{label}</span>
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  );
}

export function DealPage() {
  const location = useLocation();
  const routeState = location.state as DealRouteState | null;
  const autoAnalyzeDone = useRef(false);
  const [car, setCar] = useState<CarInput>(initialCar);
  const [linkedId,setLinkedId]=useState<number|undefined>(routeState?.listId);
  const [link,setLink]=useState("");
  const [source,setSource]=useState<{url:string;list_id:number;image_url:string;benchmarks:Benchmarks}|null>(null);
  const [pasteText, setPasteText] = useState("");
  const [importMessage, setImportMessage] = useState("");
  const [deal, setDeal] = useState<DealAnalysis | null>(null);
  const [recommendations, setRecommendations] = useState<Listing[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const update = (key: keyof CarInput, value: string) => {
    setDeal(null); setSource(null); setRecommendations([]);
    setCar((current) => ({
      ...current,
      [key]: ["annee", "kilometrage", "nombre_portes", "prix"].includes(key)
        ? Number(value)
        : value,
    }));
  };

  const fillFromText = () => {
    const patch = parseListingText(pasteText);
    const found = Object.keys(patch).length;
    if (found === 0) {
      setImportMessage("Aucun champ reconnu. Collez le titre, le prix, l'annee, le kilometrage et la ville.");
      return;
    }
    setDeal(null); setSource(null); setRecommendations([]);
    setCar((current) => ({ ...current, ...patch, titre: pasteText.slice(0,500) }));
    setImportMessage(`${found} champs remplis automatiquement. Verifiez puis lancez l'analyse.`);
  };

  const analyzeCar = async (targetCar: CarInput, listId?:number) => {
    setDeal(null);setRecommendations([]);
    setLoading(true);
    setError("");
    if (!listId && (!targetCar.annee || typeof targetCar.kilometrage!=="number" || ["", "unknown"].includes(targetCar.carburant) || ["", "unknown"].includes(targetCar.boite_vitesses))) {
      setError("Complétez l’année, le kilométrage, le carburant et la boîte de vitesses.");setLoading(false);return
    }
    if (!Number.isFinite(targetCar.prix) || targetCar.prix <= 0) {
      setError("Le prix affiché doit être positif.");
      setLoading(false);
      return;
    }
    try {
      const dealResult = listId ? await getJson<DealAnalysis>(`/listing/${listId}`) : await postJson<DealAnalysis>("/deal-analysis", targetCar);
      setDeal(dealResult);

      await alternatives(targetCar,listId ?? linkedId);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Erreur API.");
    } finally {
      setLoading(false);
    }
  };

  const alternatives = async (target:CarInput,id?:number) => {
    try {
      const response = await postJson<{results:Listing[]}>("/recommendations",{
        budget:target.prix, marque:target.marque, modele:target.modele,
        profile:routeState?.profile, top_n:7
      });
      const exact=response.results.filter(item=>item.list_id!==id);
      if(exact.length) {setRecommendations(exact.slice(0,6));return}
      const close=await postJson<{results:Listing[]}>("/recommendations",{
        budget:target.prix, carburant:target.carburant, boite_vitesses:target.boite_vitesses,
        annee_min:Math.max(1980,target.annee-3), profile:routeState?.profile, top_n:7
      });
      setRecommendations(close.results.filter(item=>item.list_id!==id).slice(0,6));
    } catch {setRecommendations([])}
  };

  const importLink = async () => {
    setLoading(true);setError("");setDeal(null);setSource(null);setRecommendations([]);setImportMessage("");
    try {
      const result=await postJson<{car:CarInput;missing:string[];list_id:number;analysis:DealAnalysis|null;
        image_url:string;url:string;benchmarks:Benchmarks}>("/avito/analyze",{url:link.trim()});
      const incoming=Object.fromEntries(Object.entries(result.car).map(([k,v])=>[k,v??""])) as CarInput;
      setCar(incoming);setLinkedId(result.list_id);setSource(result);setDeal(result.analysis);
      if(result.missing.length) setImportMessage("À compléter avant analyse · "+result.missing.join(", ").replaceAll("_"," "));
      else await alternatives(incoming,result.list_id);
    } catch(reason) {setError(reason instanceof Error?reason.message:"Impossible de lire l’annonce.")}
    finally {setLoading(false)}
  };
  const analyze = () => analyzeCar({...car,nombre_portes:car.nombre_portes||undefined} as CarInput,undefined);

  useEffect(() => {
    if (!routeState?.car || autoAnalyzeDone.current) return;
    autoAnalyzeDone.current = true;
    const incomingCar = { ...initialCar, ...routeState.car } as CarInput;
    setCar(incomingCar);
    setDeal(null);
    setRecommendations([]);
    if (routeState.autoAnalyze) {
      void analyzeCar(incomingCar,routeState.listId);
    }
  }, [routeState]);

  return (
    <div className="page">
      <header className="page-header">
        <div>
          <p className="eyebrow">Cote automobile</p>
          <h1>Estimer une voiture</h1>
          <p className="page-lead">
            Situez le prix demandé par rapport aux annonces du marché marocain.
          </p>
        </div>
        <button className="btn btn-ghost" type="button" onClick={() => {setCar(initialCar);setLinkedId(undefined);setLink("");setSource(null);setDeal(null);setRecommendations([]);setError("");setImportMessage("");setPasteText("")}}>
          Réinitialiser
        </button>
      </header>

      <section className="link-panel">
        <form onSubmit={e=>{e.preventDefault();void importLink()}}>
          <label htmlFor="avito-link">Analyser un lien Avito</label>
          <div><input id="avito-link" disabled={loading} value={link} onChange={e=>{setLink(e.target.value);setSource(null);setDeal(null);setError("");setRecommendations([]);setImportMessage("")}} placeholder="https://www.avito.ma/fr/…" required/>
          <button className="btn btn-primary" disabled={loading||!link.trim()}>{loading?"Analyse en cours…":"Analyser le lien"}</button></div>
        </form>
        {error && <p role="alert" className="error-text">{error}</p>}
        {source && <div className="imported">
          {source.image_url && <img src={source.image_url} alt="Voiture de l’annonce" referrerPolicy="no-referrer"/>}
          <div><a href={source.url} target="_blank" rel="noreferrer">{car.titre} ↗</a>
          <p>{[car.ville,car.annee,typeof car.kilometrage==="number"?car.kilometrage+" km":""].filter(Boolean).join(" · ")}</p>
          {deal && <strong>Prix affiché {formatMAD(car.prix)} · Estimation {formatMAD(deal.predicted_price)}</strong>}
          {importMessage && <strong>{importMessage}</strong>}</div>
        </div>}
      </section>
      <div className="deal-layout">
        <form className="card form-card" onSubmit={(e) => e.preventDefault()}>
          <div className="paste-panel">
            <div className="paste-panel-head">
              <div>
                <h2>Coller une annonce</h2>
                <p>Vous pouvez aussi coller la description pour préremplir les champs.</p>
              </div>
              <Clipboard size={20} />
            </div>
            <textarea
              className="paste-box"
              value={pasteText}
              onChange={(e) => setPasteText(e.target.value)}
              rows={3}
              placeholder="Ex: Volkswagen Touareg 2021 diesel automatique, 143 600 km, Casablanca, 529 000 DH, cuir, GPS..."
            />
            <div className="paste-actions">
              <button className="btn btn-secondary" type="button" onClick={fillFromText} disabled={!pasteText.trim()}>
                <Wand2 size={17} />
                Remplir les champs
              </button>
              <button
                className="btn btn-ghost"
                type="button"
                onClick={() => {
                  setPasteText("");
                  setImportMessage("");
                }}
              >
                Effacer
              </button>
            </div>
            {importMessage && <p className="import-message">{importMessage}</p>}
          </div>

          <h2>Caractéristiques du véhicule</h2>
          <div className="form-grid">
            <Field label="Marque" value={car.marque} onChange={(v) => update("marque", v)} />
            <Field label="Modèle" value={car.modele} onChange={(v) => update("modele", v)} />
            <Field label="Année" type="number" value={car.annee} onChange={(v) => update("annee", v)} />
            <Field label="Kilométrage" type="number" value={car.kilometrage} onChange={(v) => update("kilometrage", v)} />
            <SelectField
              label="Carburant"
              value={car.carburant}
              onChange={(v) => update("carburant", v)}
              options={[
                { value:"unknown", label:"À renseigner" },
                { value: "diesel", label: "Diesel" },
                { value: "essence", label: "Essence" },
                { value: "hybride", label: "Hybride" },
                { value: "electrique", label: "Électrique" },
              ]}
            />
            <SelectField
              label="Boîte"
              value={car.boite_vitesses}
              onChange={(v) => update("boite_vitesses", v)}
              options={[
                { value:"unknown", label:"À renseigner" },
                { value: "automatique", label: "Automatique" },
                { value: "manuelle", label: "Manuelle" },
              ]}
            />
            <Field label="Finition et moteur (ex. R-Line 2.0 TDI 150 ch)" value={car.titre ?? ""} onChange={(v) => update("titre", v.slice(0,500))} />
            <Field label="Ville" value={car.ville} onChange={(v) => update("ville", v)} />
            <Field label="État" value={car.etat} onChange={(v) => update("etat", v)} />
            <Field label="Prix affiché (DH)" type="number" value={car.prix} onChange={(v) => update("prix", v)} />
          </div>
          <label className="field full">
            <span>Équipements</span>
            <textarea value={car.equipements} onChange={(e) => update("equipements", e.target.value)} rows={3} />
          </label>
          <button className="btn btn-primary" type="button" onClick={analyze} disabled={loading}>
            {loading ? <Loader2 className="spin" size={18} /> : <Sparkles size={18} />}
            Estimer le prix
          </button>
          {error && (
            <p className="error-text">
              <Info size={16} /> {error}
            </p>
          )}
        </form>

        <section className="card result-card">
          <div className="result-card-head">
            <div>
              <p className="eyebrow">Estimation</p>
              <h2>Verdict</h2>
            </div>
            <DealBadge classification={deal?.classification} />
          </div>

          <div className="stat-row">
            <div className="stat-highlight">
              <span>Prix prédit</span>
              <strong>{deal ? formatMAD(deal.predicted_price) : "—"}</strong>
            </div>
            <div>
              <span>Verdict</span>
              <strong>{dealLabel(deal?.classification)}</strong>
            </div>
            <div>
              <span>Écart</span>
              <strong>{deal ? formatMAD(deal.difference) : "—"}</strong>
            </div>
          </div>
          {deal && <div className="drivers">
            {deal.confidence && <div className="confidence">
              <strong>Confiance {deal.confidence}</strong>
              <p>{deal.support} annonces du même modèle et millésime dans les données d’entraînement.</p>
              <small>Dans le groupe de calibration ({deal.calibration_size} annonces), {Math.round(100*(deal.group_accuracy ?? 0))} % des estimations étaient à ±10 % du prix affiché. Ce taux décrit le groupe, pas ce véhicule.</small>
            </div>}
            <h3>Fourchette indicative</h3>
            <strong>{formatMAD(deal.estimated_low)} – {formatMAD(deal.estimated_high)}</strong>
            <Ownership key={source?.list_id ?? "manual"} refs={source?.benchmarks ?? (linkedId && linkedId===routeState?.listId && car.marque===routeState.car?.marque && car.modele===routeState.car?.modele && car.annee===routeState.car?.annee && car.carburant===routeState.car?.carburant && car.boite_vitesses===routeState.car?.boite_vitesses?routeState.benchmarks:undefined)} year={car.annee} electric={car.carburant==="electrique"}/>
            <h3>Influences principales</h3>
            {deal.factors.map(([key,v])=><div className="factor" key={key}><span>{labels[key] ?? key.replaceAll("_"," ")}</span>
              <b>{v>0?"+":""}{v.toFixed(3)}</b></div>)}
            <small>Contributions SHAP au logarithme du prix, par rapport à la moyenne du modèle. Un signe positif augmente l’estimation.</small>
          </div>}
        </section>
      </div>

      {recommendations.length > 0 && (
        <section className="section-block">
          <h2>Alternatives similaires</h2>
          <div className="listing-grid">
            {recommendations.map((listing, index) => (
              <ListingCard key={`${listing.url}-${index}`} listing={listing} />
            ))}
          </div>
        </section>
      )}
    </div>
  );
}

const labels:Record<string,string>={age_adjusted_price:"Prix ajusté selon l’âge",model_support:"Nombre de références",engine_family:"Motorisation",engine_litres:"Cylindrée",horsepower:"Puissance moteur",trim_level:"Finition",brand_model_year_median_price:"Prix médian du modèle par année",brand_model_median_price:"Prix médian du modèle",city_brand_median_price:"Marque dans la ville",car_age:"Âge",km_per_year:"Km par an",annee:"Année",kilometrage:"Kilométrage",puissance_fiscale_num:"Puissance fiscale",brand_model:"Marque et modèle",premium_brand:"Marque premium",equipment_score:"Équipements"}
