import { Ownership } from "./Ownership";
import { useState } from "react";
import { API_BASE } from "../api/client";
import { ImageOff, ExternalLink, Fuel, Gauge, MapPin, GaugeCircle } from "lucide-react";

import type { Listing } from "../types";
import { capitalize, formatKm, formatMAD } from "../utils/format";

function ListingPhoto({listing, title}: {listing: Listing; title:string}) {
  const [failed, setFailed] = useState(false);
  const direct = listing.image_url?.match(/^https:\/\/content\.avito\.ma\/classifieds\/images\/\d+(?:\?t=\w+)?$/);
  const src = direct?.[0] ?? (listing.list_id ? `${API_BASE}/listing/${listing.list_id}/photo` : null);
  if (!src || failed) return <div className="photo-missing"><ImageOff size={16}/> Photo indisponible</div>;
  return (
    <div className="listing-photo">
      <img src={src} alt={`Photo de l’annonce — ${title}`} loading="lazy" decoding="async"
        referrerPolicy="no-referrer" onError={()=>setFailed(true)} />
    </div>
  );
}

export function ListingCard({
  listing,
  onAnalyze,
}: {
  listing: Listing;
  onAnalyze?: (listing: Listing) => void;
}) {

  const title =
    listing.titre ??
    ([capitalize(listing.marque), capitalize(listing.modele)].filter(Boolean).join(" ") ||
      "Voiture d'occasion");
  return (
    <article className="listing-card">
      <ListingPhoto key={listing.list_id} listing={listing} title={title}/>
      <div className="stamp">
        <span>{capitalize(listing.marque)} · {listing.modele}</span>
        <time dateTime={listing.checked_at}>Vérifiée le {new Date(listing.checked_at).toLocaleString("fr-FR",{day:"2-digit",month:"2-digit",hour:"2-digit",minute:"2-digit",timeZone:"Africa/Casablanca"})}</time>
      </div>
      <div className="listing-card-body">
        <div className="listing-card-top">
          <h3 title={title}>{title}</h3>
          {listing.similarity_score != null && (
            <span className="match-badge">
              {Math.round(Number(listing.similarity_score) * 100)} / 100
            </span>
          )}
        </div>
        <div className="amounts"><p className="listing-price">{formatMAD(Number(listing.prix))}</p>
        <span className={listing.reason==="Sous la référence"?"advantage":"reference"}>{listing.reason}</span></div>
        <small>Estimation {formatMAD(listing.estimate)} · {listing.comparables} comparables historiques</small>
        {listing.confidence && <small>Confiance {listing.confidence}</small>}
        {listing.price_history?.length > 1 && <details className="price-history">
          <summary>Évolution du prix · {formatMAD(listing.price_history[0].price)} → {formatMAD(listing.prix)}</summary>
          {listing.price_history.map((point,i)=><div key={i}>{point.source==="archive" ? "Archive" : "Relevé"} du {point.at.slice(0,10).split("-").reverse().join("/")} · {formatMAD(point.price)}</div>)}
        </details>}
        <ul className="listing-meta">
          <li>
            <Gauge size={14} /> {listing.annee} · {formatKm(Number(listing.kilometrage))}
          </li>
          <li>
            <Fuel size={14} /> {capitalize(listing.carburant)} · {capitalize(listing.boite_vitesses)}
          </li>
          <li>
            <MapPin size={14} /> {capitalize(listing.ville)}
          </li>
        </ul>
        {listing.profile_reason && <p className="why">Pour votre profil · {listing.profile_reason}</p>}
        <Ownership refs={listing.benchmarks} year={listing.annee} electric={listing.carburant==="electrique"}/>
        <div className="listing-actions">
          {onAnalyze && (
            <button className="listing-action-button" type="button" onClick={() => onAnalyze(listing)}>
              <GaugeCircle size={14} />
              Analyser
            </button>
          )}
          {listing.url && (
            <a className="listing-link" href={String(listing.url)} target="_blank" rel="noreferrer">
              Avito <ExternalLink size={14} />
            </a>
          )}
        </div>
      </div>
    </article>
  );
}
