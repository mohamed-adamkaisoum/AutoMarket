FROM node:22-slim AS ui
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ .
RUN npm run build
FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements-demo.txt .
RUN pip install --no-cache-dir -r requirements-demo.txt
COPY src src
COPY avito_scraper.py .
COPY --from=ui /ui/dist frontend/dist
COPY models/price_model_v3.joblib models/
COPY reports/price_model_v3_metrics.json reports/v3_recent.json reports/
COPY data/processed/active.json data/processed/avito_voitures_v2.csv data/processed/
ENV PYTHONPATH=src
CMD ["python","-m","uvicorn","auto_market_ai.demo:app","--host","0.0.0.0","--port","8765"]
