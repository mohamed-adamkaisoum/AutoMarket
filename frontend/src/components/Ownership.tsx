import { useState } from "react";
import type { Benchmarks } from "../types";
import { formatMAD } from "../utils/format";

export function Ownership({refs={}, year, electric=false}:{refs?:Benchmarks; year?:number|null; electric?:boolean}) {
  const [km,setKm]=useState("15000");
  const [rate,setRate]=useState("");
  const [unit,setUnit]=useState("");
  const [service,setService]=useState("");
  const energy=Number(km)*Number(rate)*Number(unit)/100;
  const ready=[km,rate,unit].every(v=>Number(v)>0 && Number.isFinite(Number(v)));
  return <details className="ownership">
    <summary>Consommation, pannes et entretien</summary>
    {refs.litres ? <p><a href={refs.technical} target="_blank" rel="noreferrer">Fiche Wandaloo · {refs.version}</a> · {refs.litres} L/100 km en cycle mixte. Version à confirmer.
      <button type="button" onClick={()=>setRate(String(refs.litres))}>Utiliser ce repère</button></p> : <p>Consommation non documentée pour cette version.</p>}
    {refs.breakdowns != null ? <p><a href={refs.source} target="_blank" rel="noreferrer">ADAC · Allemagne</a> · {refs.breakdowns} pannes pour 1 000 véhicules en 2024 ({refs.series}, immatriculation {year}). Année modèle utilisée par approximation. Ce taux ne mesure pas l’état de cette voiture.</p> : <p>Pas de statistique de pannes pour ce modèle et cette année.</p>}
    {refs.service && <p><a href={refs.service_url} target="_blank" rel="noreferrer">Dacia Maroc</a> · Distribution Basic dès {formatMAD(refs.service)} TTC. Intervention ponctuelle, compatibilité à vérifier.</p>}
    <strong>Votre budget annuel</strong>
    <div className="cost-inputs">
      <label>Km par an<input type="number" min="1" value={km} onChange={e=>setKm(e.target.value)}/></label>
      <label>{electric?"kWh":"L"} / 100 km<input type="number" min="0" step="any" value={rate} onChange={e=>setRate(e.target.value)}/></label>
      <label>DH / {electric?"kWh":"litre"}<input type="number" min="0" step="any" value={unit} onChange={e=>setUnit(e.target.value)}/></label>
      <label>Entretien (DH/an)<input type="number" min="0" value={service} onChange={e=>setService(e.target.value)}/></label>
    </div>
    {ready && <p>Énergie · {formatMAD(energy)} par an</p>}
    {ready && service!=="" && Number(service)>=0 ? <strong>Énergie + entretien · {formatMAD(energy+Number(service))} / an</strong> : <small>Renseignez votre consommation, le tarif et un devis annuel. Hors assurance, taxes et réparations.</small>}
  </details>
}
