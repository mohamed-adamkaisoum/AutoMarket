import { Activity, BarChart3, Car, Loader2, TrendingUp } from "lucide-react";
import { useEffect, useState } from "react";
import { getJson } from "../api/client";
import type { MarketSignals, ModelMetrics } from "../types";
import { formatKm, formatMAD } from "../utils/format";

const segmentLabels: Record<string, string> = {
  under_100k: "Moins de 100k DH",
  "100k_250k": "100k – 250k DH",
  "250k_500k": "250k – 500k DH",
  luxury_500k_plus: "Plus de 500k DH",
};

export function MarketPage() {
  const [mode,setMode] = useState<"count"|"median_price">("count");
  const [signals, setSignals] = useState<MarketSignals | null>(null);
  const [metrics, setMetrics] = useState<ModelMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([
      getJson<MarketSignals>("/market-signals"),
      getJson<ModelMetrics>("/model-metrics"),
    ])
      .then(([market, model]) => {
        setSignals(market);
        setMetrics(model);
      })
      .catch((reason) => {
        setError(reason instanceof Error ? reason.message : "Impossible de charger les données.");
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="page center">
        <Loader2 className="spin" size={32} />
        <p>Chargement des signaux marché…</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="page center">
        <p className="error-text">{error}</p>
        <p className="muted">Vérifiez que l&apos;API backend est démarrée.</p>
      </div>
    );
  }

  return (
    <div className="page">
      <header className="page-header">
        <div>
          <p className="eyebrow">Données & modèle</p>
          <h1>Le marché marocain</h1>
          <p className="page-lead">
            Prix affichés, marques représentées et précision des estimations.
          </p>
        </div>
      </header>

      {signals && (
        <>
          <div className="stat-cards">
            <article className="stat-card">
              <Car size={22} />
              <span>Annonces</span>
              <strong>{signals.total_listings.toLocaleString("fr-MA")}</strong>
            </article>
            <article className="stat-card">
              <TrendingUp size={22} />
              <span>Prix médian</span>
              <strong>{formatMAD(signals.median_price)}</strong>
            </article>
            <article className="stat-card">
              <BarChart3 size={22} />
              <span>Année médiane</span>
              <strong>{Math.round(signals.median_year)}</strong>
            </article>
            <article className="stat-card">
              <Activity size={22} />
              <span>Km médian</span>
              <strong>{formatKm(signals.median_mileage)}</strong>
            </article>
          </div>

          <div className="market-grid">
            <section className="card">
              <h2>Répartition du marché</h2>
              <ul className="market-list">
                <li>
                  <span>Boîte automatique</span>
                  <strong>{signals.automatic_share_pct}%</strong>
                </li>
                <li>
                  <span>Diesel</span>
                  <strong>{signals.diesel_share_pct}%</strong>
                </li>
              </ul>
            </section>

            <section className="card">
              <h2>Segments de prix</h2>
              <div className="segment-table">
                {Object.entries(signals.segments).map(([key, segment]) => (
                  <div key={key} className="segment-row">
                    <span>{segmentLabels[key] ?? key}</span>
                    <span>{segment.count.toLocaleString("fr-MA")} annonces</span>
                    <strong>{formatMAD(segment.median_price)}</strong>
                  </div>
                ))}
              </div>
            </section>
          </div>

          <section className="card section-block">
            <h2>Les dix marques les plus représentées</h2>
            <select aria-label="Indicateur" value={mode} onChange={e=>setMode(e.target.value as typeof mode)}><option value="count">Volume d’annonces</option><option value="median_price">Prix médian</option></select>
            <div className="brand-table">
              <div className="brand-table-head">
                <span>Marque</span>
                <span>Annonces</span>
                <span>Prix médian</span>
              </div>
              {[...signals.top_brands].sort((a,b)=>b[mode]-a[mode]).map((brand) => (
                <div key={brand.marque} className="brand-table-row" style={{background:"linear-gradient(90deg,#f6d7b7 "+100*brand[mode]/Math.max(...signals.top_brands.map(b=>b[mode]))+"%,transparent 0)"}}>
                  <span>{brand.marque}</span>
                  <span>{brand.count}</span>
                  <strong>{formatMAD(brand.median_price)}</strong>
                </div>
              ))}
            </div>
          </section>
        </>
      )}

      {metrics?.recent && <section className="card section-block">
        <p className="eyebrow">Validation indépendante</p>
        <h2>V2 et V3 sur {metrics.recent.v3.rows} annonces récentes</h2>
        <p>Du {metrics.recent.first.slice(0,10).split("-").reverse().join("/")} au {metrics.recent.last.slice(0,10).split("-").reverse().join("/")} · Prix affichés sur Avito</p>
        <div className="segment-table">
          <div className="segment-row"><strong>Indicateur</strong><strong>V2</strong><strong>V3</strong></div>
          <div className="segment-row"><span>Erreur moyenne</span><span>{formatMAD(metrics.recent.v2.mae)}</span><strong>{formatMAD(metrics.recent.v3.mae)}</strong></div>
          <div className="segment-row"><span>À ±10 %</span><span>{(metrics.recent.v2.within_10*100).toFixed(1)} %</span><strong>{(metrics.recent.v3.within_10*100).toFixed(1)} %</strong></div>
          {metrics.recent.premium && <div className="segment-row"><span>Premium à ±10 %</span><span>{(metrics.recent.premium.v2.within_10*100).toFixed(1)} %</span><strong>{(metrics.recent.premium.v3.within_10*100).toFixed(1)} %</strong></div>}
        </div>
        <p className="muted">Échantillon limité aux fiches vérifiées avec prix et photo. La précision varie selon le véhicule.</p>
      </section>}
      {metrics && (
        <section className="card section-block">
          <h2>Performance du modèle ({metrics.best_model})</h2>
          <p>Test chronologique sur {metrics.best_metrics.test_rows} annonces de mai 2026. Erreur relative médiane de {(metrics.best_metrics.median_ape*100).toFixed(1)} %. La fourchette couvre {(metrics.best_metrics.coverage*100).toFixed(1)} % des prix affichés.</p>
          <div className="stat-cards compact">
            <article className="stat-card">
              <span>MAE</span>
              <strong>{formatMAD(metrics.best_metrics.mae)}</strong>
            </article>
            <article className="stat-card">
              <span>RMSE</span>
              <strong>{formatMAD(metrics.best_metrics.rmse)}</strong>
            </article>
            <article className="stat-card">
              <span>R²</span>
              <strong>{metrics.best_metrics.r2.toFixed(3)}</strong>
            </article>
          </div>
          {metrics.best_metrics.segments && (
            <div className="segment-table">
              {Object.entries(metrics.best_metrics.segments).map(([key, segment]) => (
                <div key={key} className="segment-row">
                  <span>{segmentLabels[key] ?? key}</span>
                  <span>MAE {formatMAD(segment.mae)}</span>
                  <strong>R² {segment.r2.toFixed(2)}</strong>
                </div>
              ))}
            </div>
          )}
        </section>
      )}
    </div>
  );
}
