# Auto Market AI · Maroc

Estimation de prix affichés et comparaison de voitures d’occasion à partir d’annonces Avito Maroc. Démo locale en français, avec React, TypeScript, FastAPI, PostgreSQL et XGBoost.

## Essayer la démo

Sur le poste configuré, lancer `./demo.ps1` depuis PowerShell si le serveur est arrêté. Ouvrir [la recherche](http://127.0.0.1:8765/recherche) ou [la documentation API](http://127.0.0.1:8765/api/docs).

1. Fixer un budget ou cocher « Publiées ces 7 derniers jours ».
2. Comparer deux annonces, puis ouvrir une analyse. Le formulaire manuel peut donner une estimation différente car le texte complet de la fiche contient des informations supplémentaires.
3. Ouvrir le marché pour comparer les marques par volume ou prix médian.

## Évaluation V3

Sur 21 607 annonces historiques, les 15 125 premières servent à l’entraînement initial. Les 2 160 suivantes servent à choisir les hyperparamètres et le modèle par MAE en DH. Après sélection, réentraînement sur ces 17 285 lignes, calibration sur les 1 081 suivantes puis mesure sur les 3 241 dernières. Le test de mai a guidé une révision après la première expérience. Les annonces de décembre constituent le contrôle indépendant.

Deux séries de six essais Optuna par famille, soit 36 essais au total. La seconde série inclut les pertes robustes et une médiane du modèle corrigée de l’âge. La correction exponentielle de coefficient 0,085 est une hypothèse de modélisation et non un taux de décote observé. Toutes les références sont calculées en cinq plis hors échantillon à l’entraînement. Les variables incluent la motorisation, la cylindrée, les chevaux et les finitions reconnues dans le titre. Les chevaux fiscaux restent distincts de la puissance moteur.

| MAE de sélection, série finale | DH |
|---|---:|
| XGBoost | 30 277 |
| CatBoost | 30 479 |
| LightGBM | 30 829 |

XGBoost généraliste est actif. Sur les marques premium, le spécialiste atteint 48 934 DH contre 47 920 DH pour le généraliste en validation. Les fourchettes sont calibrées séparément selon la marque premium ou standard et la présence d’au moins cinq références du même modèle et millésime. Les quantiles 10 et 90 des résidus relatifs déterminent les bornes. Les contributions SHAP décrivent le logarithme du prix.

| Mesure | Mai V2 | Mai V3 | Décembre V2 | Décembre V3 |
|---|---:|---:|---:|---:|
| MAE en DH | 36 947 | 34 018 | 31 154 | 27 376 |
| Erreur relative médiane | 8,28 % | 7,41 % | 8,95 % | 7,20 % |
| Estimations à ±10 % | 56,9 % | 62,6 % | 55,7 % | 61,1 % |
| R² | 0,750 | 0,749 | 0,883 | 0,909 |

Le contrôle de décembre porte sur 314 fiches du 6 au 14 décembre 2026 avec prix et photo, sans identifiant commun avec les archives. Gain moyen de 3 778 DH avec intervalle bootstrap apparié à 95 % de 281 à 7 645 DH. Les véhicules premium restent délicats (89 annonces, 49,4 % à ±10 % contre 52,8 % en V2). La fourchette V3 couvre 79,3 % des prix récents. Les niveaux de confiance sont indicatifs. En décembre, les taux observés à ±10 % sont de 51,5 %, 60 % et 75,3 % pour les niveaux faible, modéré et élevé. Une saisie manuelle incomplète peut dégrader la précision. Ces résultats concernent les prix affichés et non les transactions.

Voir [les essais](reports/v3_trials.json), [la validation historique](reports/price_model_v3_metrics.json) et [le contrôle récent](reports/v3_recent.json). Le modèle V2 reste disponible avec la variable AUTO_MARKET_VERSION=v2 avant démarrage.

## Classement

Le budget et les filtres sont stricts. La priorité prix pondère l’écart à l’estimation à 60 %, l’année à 20 % et le kilométrage à 20 %. Les autres modes donnent 65 % au critère choisi. Le signal de prix est atténué sous dix comparables du même modèle et millésime. Ce score heuristique dépend de la sélection. Il ne mesure pas une probabilité de faire une bonne affaire. Le nombre de comparables indique les autres annonces du même modèle et millésime dans les archives.

## Reproduction locale

Python 3.11 et Node 22. Les données et modèles sont locaux et exclus de Git. Conserver les exports bruts privés car ils contiennent des coordonnées.

```powershell
$env:PYTHONPATH="src"
python -m pip install -r requirements-demo.txt -r requirements.txt
python scripts/prepare_data.py
python scripts/train_price_model.py
python scripts/train_v3.py
python refresh_catalog.py --pages 4 --limit 120
python validate_recent.py
python -m unittest discover -s tests
Set-Location frontend
npm ci
npx tsc --noEmit
npm run build
Set-Location ..
python -m uvicorn auto_market_ai.demo:app --port 8765
```

## Catalogue de 10 000 annonces

Sur le poste Windows configuré, Codex lance `./start_inventory.ps1` à 18 h, heure de Casablanca. Le PC doit être éveillé, connecté et Codex disponible. Ce lanceur démarre un processus en arrière-plan. Le verrou empêche deux exécutions de inventory_job.py. Ne pas lancer refresh.ps1 manuellement pendant ce traitement.

Le job recontrôle les fiches existantes âgées d’au moins 16 h puis parcourt les résultats Avito avec prix et image. Il publie les relevés par lots et s’arrête lorsque le catalogue atteint la cible ou que les pages exploitables sont épuisées (plafond de 1 500 pages). Les fiches contrôlées récemment sont ignorées en cas de reprise. Un refus HTTP 403/429 suspend le traitement. Le stock peut rester inférieur à la cible.

Suivi dans `data/inventory_status.json` avec le nombre publié (active), le nombre contrôlé pendant ce lancement (checked), le lot en attente (pending) et la phase. Les horodatages sont en UTC. Les journaux se trouvent dans `data/job-*.log`. Seuls les liens des photos sont conservés.

## Actualiser les annonces manuellement

Sur ce poste, exécuter depuis le dossier du projet dans PowerShell

```powershell
./refresh.ps1 --pages 4 --limit 120
```

Le script relit les annonces suivies, parcourt les pages de résultats Avito, puis contrôle les fiches et leur première photo. La limite concerne les résultats de recherche avant dédoublonnage avec les fiches déjà suivies. Utiliser `--pages 0` pour contrôler uniquement les annonces suivies. Le délai entre fiches est de 1,5 seconde au minimum. Une réponse 403 ou 429 interrompt la collecte. Le traitement quotidien est configuré dans Codex sur le poste de démonstration.

Une annonce publiée doit avoir une fiche accessible avec le même identifiant, une première photo Avito accessible, une marque, un modèle, un prix, une année et un kilométrage exploitables. Une redirection vers le catalogue général ou une erreur 404/410 indique un retrait. Une autre erreur laisse le statut indéterminé. La recherche exclut ces deux situations et les contrôles vieux de plus de 48 heures. Un contrôle atteste que la page était accessible à cette date. Seul le vendeur peut confirmer la disponibilité du véhicule.

Les prix affichés sont en DH. Les dates d’archives désignent la date de publication connue, les relevés ultérieurs sont horodatés en UTC. Un changement enregistré ne donne ni le moment exact de la modification ni le prix de vente. Les contrôles successifs au même prix restent dans le journal sans dupliquer les paliers de prix.

| Données | Fichier local | PostgreSQL |
|---|---|---|
| Archives du modèle | data/processed/avito_voitures_v2.csv | auto_catalog avec le complément historique |
| Relevés successifs | data/observations.jsonl | car_checks |
| Évolutions des prix | data/processed/price_history.json | car_prices |
| Catalogue de recherche | data/processed/active.json | verified_cars |

Le serveur relit le catalogue après publication. Pour republier le journal sans nouvelle collecte, utiliser `./refresh.ps1 --publish-only`. Hors de ce poste, installer requests avec les dépendances de démonstration et utiliser `python refresh_catalog.py` avec DATABASE_URL définie pour PostgreSQL, ou sans cette variable pour les fichiers locaux. La préparation du jeu historique suppose le fichier data/avito_voitures_30000.csv. La commande scripts/import_catalog.py concerne uniquement les archives.

Pour Docker avec les artefacts locaux, utiliser `docker build -t auto-market .` puis `docker run --rm -p 127.0.0.1:8765:8765 auto-market` sur un port libre. Ce mode utilise le catalogue CSV.

## Profils et import Avito

La recherche et les recommandations acceptent le champ profile (all, first, family, economy, work, city ou distance). Les filtres restent obligatoires. Le profil contribue pour 45 % et le classement de base pour 55 %. Les poids et la liste indicative de citadines sont dans src/auto_market_ai/profiles.py. Les équipements correspondent aux déclarations des annonces. Le profil économique privilégie le prix d’achat, le kilométrage et l’année.

Les statistiques [ADAC 2025](https://assets.adac.de/image/upload/v1744788916/ADAC-eV/KOR/Text/PDF/Pannenstatistik_2025_final_nrmvls.pdf) portent sur les pannes en Allemagne en 2024, par année de première immatriculation de 2015 à 2022. Les années modèle sont des approximations. Six versions de référence renvoient aux fiches marocaines Wandaloo. La consommation mixte d’une version voisine reste à confirmer avant utilisation. Le [forfait distribution Dacia Maroc](https://www.dacia.ma/mon-entretien/distribution.html) est un minimum ponctuel. Le calculateur utilise le kilométrage, la consommation, le tarif de l’énergie et le budget annuel d’entretien saisis. Les repères incomplets restent hors classement.

POST /avito/analyze accepte un objet JSON contenant url. Le serveur contrôle le domaine, les redirections et l’identifiant. Il lit la fiche en direct, écarte les coordonnées du vendeur et renvoie les champs disponibles. Si le prix ou une donnée essentielle manque, le formulaire permet de la compléter. Les alternatives utilisent le même modèle puis, en son absence, le même carburant et la même boîte, avec un âge et un prix plafonnés.
