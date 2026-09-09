# AI-Based Forest Fire & Smoke Detection

An end-to-end machine-learning system that predicts wildfire and smoke risk from
aerial-image-derived spatial features. It ships a trained Random Forest model, a
production-style **FastAPI** service, and a **React + Vite** dashboard for live
inference.

![CI](https://github.com/OWNER/AI-Forest-Fire-Smoke-Detection/actions/workflows/ci.yml/badge.svg)

## Results

| Metric              | Score |
| ------------------- | ----- |
| Accuracy            | 0.93  |
| Precision (fire)    | 0.94  |
| Recall (fire)       | 0.84  |
| F1 (fire)           | 0.89  |
| ROC-AUC (hold-out)  | 0.97  |
| ROC-AUC (5-fold CV) | 0.97  |

Full metrics and per-feature importances are written to
[`backend/metrics.json`](backend/metrics.json) by the training script.

<p align="center">
  <img src="images/confusion matrix.png" width="45%" alt="Confusion matrix" />
  <img src="images/roc_curve_visual.png" width="45%" alt="ROC curve" />
</p>

## Architecture

```
┌──────────────────────┐        HTTP/JSON        ┌──────────────────────┐
│  React + Vite         │  ───────────────────▶  │  FastAPI service      │
│  dashboard (frontend) │  ◀───────────────────  │  (backend)            │
└──────────────────────┘   predict / model-info  └──────────┬───────────┘
                                                             │ joblib
                                                  ┌──────────▼───────────┐
                                                  │ RandomForest .pkl     │
                                                  └──────────────────────┘
```

```
.
├── backend/            FastAPI app, model, training pipeline, tests
│   ├── app/            config · logging · schemas · ml service · main
│   ├── tests/          pytest API tests
│   ├── train.py        reproducible training → model.pkl + metrics.json
│   └── Dockerfile
├── frontend/dashboard/ React + Vite dashboard
├── dataset/            training data (CSV)
├── notebooks/          exploratory Colab notebook
├── docker-compose.yml  run the full stack
└── .github/workflows/  CI (lint · test · build)
```

## Quick start

### Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

API docs are served at http://localhost:8000/docs.

### Frontend

```bash
cd frontend/dashboard
npm install
cp .env.example .env    # set VITE_API_URL if the API isn't on localhost:8000
npm run dev
```

### Full stack with Docker

```bash
docker compose up --build
# dashboard → http://localhost:3000 , API → http://localhost:8000
```

## Model

The classifier is a `RandomForestClassifier` (100 trees, fixed seed) trained on
3,000 samples with a stratified 80/20 split. It consumes **10 normalized
(~0–1) spatial features** extracted from aerial imagery:

`mean_red`, `mean_green`, `mean_blue`, `red_blue_ratio`, `intensity_std`,
`edge_density`, `smoke_whiteness`, `haze_index`, `hot_pixel_fraction`,
`local_contrast`.

Retrain and regenerate the artifact + model card:

```bash
cd backend
python train.py
```

> The serialized model and the installed scikit-learn version must match. Both
> are pinned to `scikit-learn==1.8.0` in `requirements.txt`; retrain after any
> bump to avoid `InconsistentVersionWarning` and invalid predictions.

## API

| Method | Endpoint         | Description                                  |
| ------ | ---------------- | -------------------------------------------- |
| GET    | `/`              | Service metadata                             |
| GET    | `/health`        | Liveness + `model_loaded` flag               |
| POST   | `/predict`       | Single-sample prediction                     |
| POST   | `/predict-batch` | Batch prediction                             |
| GET    | `/model-info`    | Algorithm + real feature importances         |
| GET    | `/metrics`       | Prometheus metrics (scrape target)           |

```bash
curl -X POST http://localhost:8000/predict \
  -H "Content-Type: application/json" \
  -d '{"mean_red":0.73,"mean_green":0.49,"mean_blue":0.55,"red_blue_ratio":1.32,
       "intensity_std":0.26,"edge_density":0.33,"smoke_whiteness":0.71,
       "haze_index":0.63,"hot_pixel_fraction":0.36,"local_contrast":0.7}'
```

```json
{
  "fire_detected": true,
  "fire_probability": 0.87,
  "confidence": 0.87,
  "risk_level": "Critical",
  "message": "Potential fire/smoke region detected",
  "model_version": "1.0.0"
}
```

Feature values are validated against the training ranges; out-of-range input is
rejected with `422`.

## Production

The service is hardened for deployment:

- **Server** — Gunicorn with Uvicorn workers (`gunicorn app.main:app -c gunicorn.conf.py`), worker recycling, and graceful timeouts.
- **Security headers** on every response (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`) plus a per-request `X-Request-ID`.
- **Optional API-key auth** — set `API_KEY` and inference endpoints require a matching `X-API-Key` header (constant-time compared).
- **Rate limiting** — per-client budget on inference endpoints (`RATE_LIMIT`, default `60/minute`), returning `429` when exceeded.
- **Observability** — Prometheus metrics at `/metrics`, structured access logs (optionally JSON via `JSON_LOGS=true`), and a logged model SHA-256 on load.
- **Safe errors** — a global handler logs the traceback with the request id and returns a generic `500` (no internals leaked); `/docs` is disabled when `ENVIRONMENT=production`.

### Configuration

All settings are environment variables (see [`backend/.env.example`](backend/.env.example)):

| Variable          | Default             | Purpose                                   |
| ----------------- | ------------------- | ----------------------------------------- |
| `ENVIRONMENT`     | `development`       | `production` disables docs, hides errors  |
| `ALLOWED_ORIGINS` | localhost dev URLs  | CORS allowlist (comma-separated)          |
| `API_KEY`         | *(empty)*           | Enables `X-API-Key` auth when set         |
| `RATE_LIMIT`      | `60/minute`         | Inference rate limit (slowapi syntax)     |
| `LOG_LEVEL`       | `INFO`              | Log verbosity                             |
| `JSON_LOGS`       | `false`             | One-line JSON logs for aggregators        |
| `WEB_CONCURRENCY` | `min(cores, 4)`     | Gunicorn worker count                     |

### Deployment checklist

- [ ] Set `ENVIRONMENT=production`, a strong `API_KEY`, and real `ALLOWED_ORIGINS`.
- [ ] Terminate TLS at a reverse proxy / load balancer (add HSTS there).
- [ ] Scrape `/metrics`; alert on error rate, latency, and `429`s.
- [ ] Retrain via `train.py` on any `scikit-learn` bump and re-verify `metrics.json`.
- [ ] Note: the default rate-limit store is in-memory (per worker) — use a shared store (e.g. Redis) behind multiple replicas.

## Development

```bash
cd backend
pip install -r requirements-dev.txt
ruff check .     # lint
pytest           # tests
```

CI runs the same lint, tests, and a frontend build on every push and PR.

## Author

**Sri Sai Charan**
