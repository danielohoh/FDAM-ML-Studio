# FDAM ML Studio

> Internal ML platform for FDAM. Register CSV datasets, train candidate models, compare metrics, version best models, and serve predictions via CLI or API.

FDAM ML Studio is a general-purpose ML model builder for FDAM developers and data engineers. It supports classification, regression, and anomaly-detection tasks across LightGBM, XGBoost, CatBoost, scikit-learn, and other candidates. The platform tracks datasets, training jobs, model versions, and prediction logs end-to-end.

## Status

**Phase 1-A complete** — project scaffolding, configuration layer, and constants in place. Core MVP-1 features (training, evaluation, prediction) land in the next phase. See `docs/spec.md` for the full roadmap.

## Prerequisites

- **Python 3.11 or newer** (3.10 and below are not supported)
- [`uv`](https://github.com/astral-sh/uv) (recommended) or standard `venv` + `pip`
- **macOS only**: `brew install libomp` (required by LightGBM)
- Git (for cloning and version control)

## Installation

### Recommended: uv-based workflow

```bash
# 1. Install uv if not already present
curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"

# 2. (macOS only) Install libomp for LightGBM
brew install libomp

# 3. Create a Python 3.11 virtualenv at the repo root
uv venv --python 3.11
source .venv/bin/activate

# 4. Install runtime + dev dependencies
uv pip install -r requirements.txt
uv pip install -e ".[dev]"
```

### Alternative: stdlib venv + pip

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
pip install -e ".[dev]"
```

## Environment configuration

```bash
cp .env.example .env
# Edit .env to override any values you need (e.g., FDAM_ML_API_KEY in production).
```

| Variable | Default | Purpose |
|---|---|---|
| `APP_ENV` | `local` | Deployment environment label (`local`, `dev`, `staging`, `production`). |
| `APP_NAME` | `FDAM ML Studio` | Human-readable application name. |
| `DATA_DIR` | `./data` | Input CSV storage root. |
| `MODEL_DIR` | `./models` | Trained model artifact root. |
| `METADATA_DIR` | `./metadata` | JSON registries (datasets, jobs, model versions, predictions). |
| `OUTPUT_DIR` | `./outputs` | Per-run reports and prediction CSVs. |
| `ENABLE_API_AUTH` | `false` | When `true`, all API endpoints require `X-API-Key` header (MVP-2). |
| `FDAM_ML_API_KEY` | `dev-secret-key` | API key value for header-based authentication. |
| `DEFAULT_RANDOM_STATE` | `42` | Default seed for splitters, samplers, and trainers. |
| `MAX_UPLOAD_SIZE_MB` | `100` | Maximum CSV upload size. |
| `DEFAULT_ENCODING` | `utf-8` | Primary CSV decoding. |
| `FALLBACK_ENCODING` | `cp949` | Fallback decoding for Korean-locale CSVs. |

## Usage

> All commands below assume the virtualenv is active (`source .venv/bin/activate`).

### Run tests

```bash
pytest -v
```

Phase 1-A ships with `tests/test_config.py` verifying that `Settings` loads correctly and `SUPPORTED_TASKS` is wired through.

### Quick smoke check (works today)

```bash
python -c "from src.config.settings import get_settings; s = get_settings(); print(s.APP_NAME)"
# → FDAM ML Studio

python -c "from src.config.constants import SUPPORTED_TASKS; print(SUPPORTED_TASKS)"
# → ['classification', 'regression', 'anomaly']
```

### Phase 1-D: Train and evaluate multiple models (works today)

#### Classification — compare models, pick best by F1

```python
from src.datasets.loader import load_csv
from src.datasets.profiler import profile_dataset
from src.preprocessing.cleaner import clean_dataframe
from src.preprocessing.encoder import encode_categoricals
from src.preprocessing.splitter import split_dataset
from src.preprocessing.leakage_checker import check_leakage
from src.models.selector import select_models
from src.models.trainer import train_all
from src.evaluation.evaluator import evaluate_model, select_best_model
from src.evaluation.feature_importance import get_feature_importance

# 1. Load & preprocess
df = load_csv("data/samples/sample_classification.csv")
profile = profile_dataset(df)
clean = clean_dataframe(df, profile, target="sales_drop_next_month")
leakage = check_leakage(list(clean.df.columns), "sales_drop_next_month")
enc = encode_categoricals(clean.df, clean.categorical_cols)
split = split_dataset(enc.df, clean.target_series, "classification")

# 2. Train all candidate models
model_keys = select_models("classification", models=["logistic_regression", "random_forest", "lightgbm"])
results = train_all("classification", model_keys, split.X_train, split.y_train)

# 3. Evaluate & compare
metrics_list = [
    evaluate_model(r.model, split.X_test, split.y_test, "classification", r.model_key)
    for r in results if r.success
]
for m in metrics_list:
    print(f"{m.model_key:25s}  f1={m.metrics['f1']:.4f}  roc_auc={m.metrics.get('roc_auc', 'N/A')}")

# 4. Pick best model
best = select_best_model(metrics_list, "classification", "f1")
print(f"\nBest model: {best.model_key}  f1={best.primary_value:.4f}")

# 5. Feature importance
best_trained = next(r for r in results if r.model_key == best.model_key)
feature_names = list(enc.df.columns)
importance = get_feature_importance(best_trained.model, feature_names)
if importance:
    for row in importance[:5]:
        print(f"  rank {row.rank}: {row.feature}  ({row.importance:.4f})")
```

#### Regression — train and evaluate

```python
df = load_csv("data/samples/sample_regression.csv")
profile = profile_dataset(df)
clean = clean_dataframe(df, profile, target="next_month_sales")
enc = encode_categoricals(clean.df, clean.categorical_cols)
split = split_dataset(enc.df, clean.target_series, "regression")

model_keys = select_models("regression", models=["random_forest", "lightgbm"])
results = train_all("regression", model_keys, split.X_train, split.y_train)

metrics_list = [
    evaluate_model(r.model, split.X_test, split.y_test, "regression", r.model_key)
    for r in results if r.success
]
best = select_best_model(metrics_list, "regression", "rmse")
for m in metrics_list:
    print(f"{m.model_key:20s}  rmse={m.metrics['rmse']:,.0f}  r2={m.metrics['r2']:.4f}")
print(f"\nBest model (lowest RMSE): {best.model_key}")
```

#### Anomaly detection — inspect score distribution

```python
df = load_csv("data/samples/sample_anomaly.csv")
profile = profile_dataset(df)
clean = clean_dataframe(df, profile, target=None)
enc = encode_categoricals(clean.df, clean.categorical_cols)
split = split_dataset(enc.df, None, "anomaly")

model_keys = select_models("anomaly", models=["isolation_forest", "local_outlier_factor"])
results = train_all("anomaly", model_keys, split.X_train)

for r in results:
    if r.success:
        m = evaluate_model(r.model, split.X_train, None, "anomaly", r.model_key)
        print(f"{r.model_key:25s}  anomaly_ratio={m.metrics['anomaly_ratio']:.2%}")
        print(f"  score_summary: {m.metrics['score_summary']}")
# Note: anomaly best model is NOT auto-selected — human review required.
```

### Train a model (MVP-1 — not yet implemented)

```bash
python train.py \
  --dataset data/samples/sample_classification.csv \
  --dataset-name sample_classification \
  --target target \
  --task classification \
  --models lightgbm,xgboost,random_forest,catboost \
  --model-name sample_predictor \
  --primary-metric f1 \
  --threshold 0.5
```

### Run prediction (MVP-1 — not yet implemented)

```bash
python predict.py \
  --model-name sample_predictor \
  --version v1 \
  --input data/samples/predict_sample.csv \
  --output outputs/predictions/result.csv
```

### Start the API server (MVP-2 — not yet implemented)

```bash
uvicorn src.api.app:app --host 0.0.0.0 --port 8000 --reload
```

## Project structure

```
fdam-ml-studio/
├── pyproject.toml             # project metadata, deps, ruff + pytest config
├── requirements.txt           # ~= compatible-release dep pins
├── .env.example               # env var template (copy to .env)
├── train.py                   # MVP-1 CLI entrypoint (placeholder)
├── predict.py                 # MVP-1 CLI entrypoint (placeholder)
├── api.py                     # MVP-2 API entrypoint (placeholder)
├── Dockerfile                 # MVP-5 container image (placeholder)
├── docker-compose.yml         # MVP-5 local orchestration (placeholder)
├── data/
│   ├── raw/                   # uploaded CSVs (gitignored)
│   ├── processed/             # preprocessed artifacts (gitignored)
│   └── samples/               # dummy sample CSVs for testing (tracked)
├── models/                    # versioned model artifacts {name}/{version}/ (gitignored)
├── metadata/
│   ├── datasets.json          # Dataset Registry
│   ├── training_jobs.json     # Training Job log
│   ├── model_registry.json    # Model Registry
│   └── prediction_logs.jsonl  # Prediction log stream
├── outputs/
│   ├── reports/               # per-run reports (gitignored)
│   └── predictions/           # batch prediction CSVs (gitignored)
├── templates/
│   └── use_case_presets.yaml  # MVP-3 preset templates (placeholder)
├── src/
│   ├── config/
│   │   ├── settings.py        # pydantic-settings Settings + get_settings()
│   │   └── constants.py       # task types, model keys, statuses, metrics
│   ├── datasets/              # loader / profiler / validator / registry (MVP-1)
│   ├── preprocessing/         # cleaner / encoder / splitter / leakage (MVP-1)
│   ├── models/                # factory / selector / trainer (MVP-1)
│   ├── evaluation/            # evaluator / metrics / feature importance (MVP-1)
│   ├── registry/              # model registry + versioning (MVP-1)
│   ├── jobs/                  # training job + job store (MVP-1)
│   ├── serving/               # predictor / batch predictor (MVP-1)
│   ├── api/                   # FastAPI app + routes (MVP-2)
│   └── utils/                 # file / json / logging helpers
├── tests/
│   ├── __init__.py
│   └── test_config.py         # Phase 1-A smoke tests
└── docs/
    └── spec.md                # full specification (source of truth)
```

## Roadmap

| Phase | Scope |
|---|---|
| **Phase 1-A** ✅ | Scaffolding, config layer, constants, smoke tests |
| MVP-1 | CLI training + prediction pipeline (classification / regression / anomaly) |
| MVP-2 | FastAPI routes for datasets, training jobs, model registry, prediction |
| MVP-3 | React management UI (Toss-style) |
| MVP-4 | DB ingestion (PostgreSQL via SQLAlchemy metadata) |
| MVP-5 | Docker Compose deployment + production hardening |
| MVP-6 | FDAM service integration + AI dashboard |

Refer to `docs/spec.md` for the authoritative specification.
