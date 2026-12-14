export type CarInput = {
  titre?:string;
  marque: string;
  modele: string;
  annee: number;
  kilometrage: number;
  carburant: string;
  boite_vitesses: string;
  puissance_fiscale: string;
  etat: string;
  ville: string;
  premiere_main: string;
  nombre_portes: number;
  equipements: string;
  type_vendeur: string;
  prix: number;
};

export type Prediction = {
  estimated_low: number;
  predicted_price: number;
  estimated_high: number;
};

export type DealAnalysis = {
  confidence?:string; support?:number; calibration_size?:number; group_accuracy?:number;
  factors:[string,number][]; estimated_low:number; estimated_high:number;
  classification: "good_deal" | "fair_price" | "overpriced";
  predicted_price: number;
  listed_price: number;
  difference: number;
  percentage_difference: number;
};

export type Benchmarks = {
  litres?:number; version?:string; technical?:string;
  breakdowns?:number; series?:string; source?:string;
  service?:number; service_url?:string;
};
export type Listing = {
  benchmarks?:Benchmarks; profile_reason?:string;
  confidence?:string; checked_at:string; price_history:{price:number;at:string;source:string}[];
  list_id:number; estimate:number; reason:string; comparables:number; date_publication:string;
  id?: string | number | null;
  titre?: string | null;
  marque?: string | null;
  modele?: string | null;
  annee?: number | null;
  kilometrage?: number | null;
  prix?: number | null;
  carburant?: string | null;
  boite_vitesses?: string | null;
  puissance_fiscale?: string | number | null;
  ville?: string | null;
  etat?: string | null;
  premiere_main?: string | null;
  nombre_portes?: number | null;
  equipements?: string | null;
  type_vendeur?: string | null;
  image_url?: string | null;
  url?: string | null;
  similarity_score?: number | null;
};

export type SearchFilters = {
  profile?:string; priority?:string; recent?:boolean;
  budget: number;
  marque?: string;
  modele?: string;
  carburant?: string;
  boite_vitesses?: string;
  ville?: string;
  annee_min?: number;
  kilometrage_max?: number;
  top_n?: number;
};

export type Facets = {
  brands: { value: string; count: number }[];
  cities: { value: string; count: number }[];
  fuels: string[];
  transmissions: string[];
  price: { min: number; max: number; median: number };
  total_listings: number;
};

export type MarketSignals = {
  total_listings: number;
  median_price: number;
  median_year: number;
  median_mileage: number;
  automatic_share_pct: number;
  diesel_share_pct: number;
  segments: Record<
    string,
    { count: number; median_price: number; median_year: number; median_km: number }
  >;
  top_brands: { marque: string; count: number; median_price: number }[];
};

type Evaluation = {rows:number; mae:number; median_ape:number; within_10:number};
export type ModelMetrics = {
  recent?:{first:string;last:string;v2:Evaluation;v3:Evaluation;coverage:number;premium:{v2:Evaluation;v3:Evaluation}};
  best_model: string;
  best_metrics: {
    median_ape:number; coverage:number; test_rows:number; within_10:number;
    mae: number;
    rmse: number;
    r2: number;
    segments?: Record<string, { mae: number; r2: number; rows: number }>;
  };
};
