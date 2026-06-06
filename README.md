# FDAM ML Studio

> Internal ML platform for FDAM. Register CSV datasets, train candidate models, compare metrics, version best models, and serve predictions via CLI or API.

FDAM ML Studio is a general-purpose ML model builder for FDAM developers and data engineers. It supports classification, regression, and anomaly-detection tasks across LightGBM, XGBoost, CatBoost, scikit-learn, and other candidates. The platform tracks datasets, training jobs, model versions, and prediction logs end-to-end.

## Status

**Phase 6-I complete** — FDAM Spring 서비스 연동 설계 완료: `docs/fdam_spring_integration_plan.md`에 전체 API 계약, Spring DTO 8종, RestClient/WebClient 구현 예시, DB 설계, 화면 연동 후보, 보안 정책, PoC 로드맵 포함. **실제 Spring 코드 구현은 별도 프담 백엔드 프로젝트에서 진행.** Phase 6-H는 사입 의심 패턴 탐지 PoC (`procurement_risk_detector` 모델). See `docs/fdam_spring_integration_plan.md` for the full integration design.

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
| `ENABLE_API_AUTH` | `false` | When `true`, all API endpoints require `X-API-Key` header. |
| `FDAM_ML_API_KEY` | `dev-secret-key` | API key value for header-based authentication. |
| `CORS_ORIGINS` | `http://localhost:5173,http://localhost:3000` | Comma-separated allowed CORS origins for the FastAPI app. |
| `DEFAULT_RANDOM_STATE` | `42` | Default seed for splitters, samplers, and trainers. |
| `MAX_UPLOAD_SIZE_MB` | `100` | Maximum CSV upload size. |
| `DEFAULT_ENCODING` | `utf-8` | Primary CSV decoding. |
| `FALLBACK_ENCODING` | `cp949` | Fallback decoding for Korean-locale CSVs. |

## Usage

> All commands below assume the virtualenv is active (`source .venv/bin/activate`).

### Run the API server

```bash
# Recommended (canonical):
uvicorn src.api.main:app --reload

# Or via the root convenience launcher:
python api.py
```

Once running, browse:

- <http://localhost:8000/health> — liveness probe (no auth required)
- <http://localhost:8000/docs> — Swagger UI
- <http://localhost:8000/redoc> — ReDoc
- <http://localhost:8000/openapi.json> — OpenAPI spec

Set `ENABLE_API_AUTH=true` and `FDAM_ML_API_KEY=<secret>` in `.env` to require
`X-API-Key: <secret>` on all non-health endpoints.

### End-to-End API Workflow (Phase 2 완료 기준)

Phase 2 전체 API를 순서대로 호출하는 완전한 워크플로우입니다.
모든 curl 명령은 인증 없는 기본 환경(`ENABLE_API_AUTH=false`)에서 동작합니다.

```bash
# 서버 실행
uvicorn src.api.main:app --reload

# ── STEP 1. 데이터셋 업로드 ──────────────────────────────────────────────
curl -X POST http://localhost:8000/datasets/upload \
  -F "dataset_name=sales_classification" \
  -F "task=classification" \
  -F "target=sales_drop_next_month" \
  -F "file=@data/samples/sample_classification.csv"
# → 201: dataset_id (예: ds_20260604_0001)

# ── STEP 2. 데이터셋 조회 ─────────────────────────────────────────────────
curl http://localhost:8000/datasets
curl http://localhost:8000/datasets/ds_20260604_0001
curl "http://localhost:8000/datasets/ds_20260604_0001/preview?limit=5"

# ── STEP 3. 학습 Job 실행 (logistic_regression, production 승격) ──────────
curl -X POST http://localhost:8000/training/jobs \
  -H "Content-Type: application/json" \
  -d '{
    "dataset_id": "ds_20260604_0001",
    "model_name": "sales_drop_predictor",
    "task": "classification",
    "target": "sales_drop_next_month",
    "models": ["logistic_regression"],
    "promote": true
  }'
# → 201: job_id, status=success, result_model_name, result_version, metrics_summary

# ── STEP 4. Job 조회 ──────────────────────────────────────────────────────
curl http://localhost:8000/training/jobs
curl http://localhost:8000/training/jobs/tj_20260604_0001

# ── STEP 5. 모델 레지스트리 조회 ─────────────────────────────────────────
curl http://localhost:8000/models
curl http://localhost:8000/models/sales_drop_predictor
curl http://localhost:8000/models/sales_drop_predictor/v1

# ── STEP 6. 단건 예측 (production 자동 사용) ──────────────────────────────
curl -X POST http://localhost:8000/predict/sales_drop_predictor \
  -H "Content-Type: application/json" \
  -d '{
    "input_data": {
      "store_id": "S0001",
      "sales_30d": 54570756,
      "sales_60d": 67094071,
      "qscv_score": 82.35,
      "cs_count": 8,
      "delivery_ratio": 0.858,
      "region": "서울",
      "store_type": "직영"
    },
    "log": true,
    "caller": "workflow_demo"
  }'
# → 200: prediction, probability, request_id, latency_ms

# ── STEP 7. 배치 예측 + CSV 저장 ─────────────────────────────────────────
curl -X POST http://localhost:8000/predict/sales_drop_predictor/batch \
  -F "file=@data/samples/sample_classification.csv" \
  -F "save_output=true" \
  -F "log=true"
# → 200: n_rows=500, output_path, preview (5 rows)

# ── STEP 8. 예측 로그 확인 ───────────────────────────────────────────────
tail -n 3 metadata/prediction_logs.jsonl
# → {"request_id": "req_...", "model_name": "...", "input_hash": "...", ...}
```

### API Key 사용법

```bash
# .env 설정
echo "ENABLE_API_AUTH=true" >> .env
echo "FDAM_ML_API_KEY=my-secret-key" >> .env

# 인증 없이 호출 → 401
curl http://localhost:8000/datasets
# {"success": false, "message": "X-API-Key header required"}

# 인증 포함 호출 → 200
curl -H "X-API-Key: my-secret-key" http://localhost:8000/datasets

# /health는 항상 인증 없이 접근 가능
curl http://localhost:8000/health
```

### Swagger UI 사용 순서

1. 서버 실행: `uvicorn src.api.main:app --reload`
2. 브라우저에서 <http://localhost:8000/docs> 접속
3. API 그룹 확인: **Health** / **Datasets** / **Training Jobs** / **Models** / **Predictions**
4. 각 엔드포인트 "Try it out" → 파라미터 입력 → "Execute"
5. 인증 활성화 시: 상단 "Authorize" 버튼 → `X-API-Key` 입력

### Dataset API (Phase 2-B-1)

All dataset endpoints live under `/datasets` and require `X-API-Key` when
`ENABLE_API_AUTH=true`.

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/datasets/upload` | Upload a CSV file, validate, and register |
| `GET` | `/datasets` | List all registered datasets |
| `GET` | `/datasets/{dataset_id}` | Fetch full details of one dataset |
| `GET` | `/datasets/{dataset_id}/preview?limit=10` | Return the first N rows (max 100) |

**Upload a dataset:**

```bash
curl -X POST http://localhost:8000/datasets/upload \
  -F "dataset_name=sample_classification" \
  -F "task=classification" \
  -F "target=sales_drop_next_month" \
  -F "file=@data/samples/sample_classification.csv"
```

Response (`201 Created`):

```json
{
  "success": true,
  "message": "Dataset registered.",
  "data": {
    "dataset_id": "ds_20260603_0001",
    "dataset_name": "sample_classification",
    "source_type": "csv",
    "row_count": 500,
    "column_count": 10,
    "schema_json": { "store_id": "object", "...": "..." },
    "created_at": "2026-06-03T19:17:35+09:00"
  }
}
```

**Upload status codes:**

| Code | Condition |
|---|---|
| `201` | Upload succeeded (or content-identical dedup hit) |
| `401` | `ENABLE_API_AUTH=true` and `X-API-Key` missing / wrong |
| `413` | File exceeds `MAX_UPLOAD_SIZE_MB` limit |
| `415` | File extension is not `.csv` |
| `422` | Validation failed (invalid task, missing target, parse/encoding error) |
| `404` | Dataset ID not found, or source file deleted from disk |

### Training Job API (Phase 2-B-2)

All training job endpoints live under `/training/jobs` and require `X-API-Key` when
`ENABLE_API_AUTH=true`.

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/training/jobs` | Create and synchronously run a training job |
| `GET` | `/training/jobs` | List all training jobs (newest first) |
| `GET` | `/training/jobs/{job_id}` | Get full detail of one job |

**Create a training job:**

```bash
# First, upload the dataset (see Dataset API above)
curl -X POST http://localhost:8000/training/jobs \
  -H "Content-Type: application/json" \
  -d '{
    "dataset_id": "ds_20260603_0001",
    "model_name": "sales_drop_predictor",
    "task": "classification",
    "target": "sales_drop_next_month",
    "models": ["logistic_regression", "random_forest", "lightgbm"],
    "promote": true
  }'
```

Response (`201 Created`):

```json
{
  "success": true,
  "message": "Training job completed.",
  "data": {
    "job_id": "tj_20260603_0001",
    "dataset_id": "ds_20260603_0001",
    "model_name": "sales_drop_predictor",
    "task": "classification",
    "status": "success",
    "result_model_name": "sales_drop_predictor",
    "result_version": "v1",
    "metrics_summary": {
      "primary_metric": "f1",
      "primary_value": 0.8523,
      "all_metrics": { "accuracy": 0.87, "f1": 0.8523, "roc_auc": 0.91 },
      "promoted": true
    }
  }
}
```

**Training job status codes:**

| Code | Condition |
|---|---|
| `201` | Job created and pipeline finished (check `data.status` for success/failed) |
| `401` | `ENABLE_API_AUTH=true` and `X-API-Key` missing / wrong |
| `404` | `dataset_id` not found in the Dataset Registry |
| `422` | Validation failed (missing `target` for classification/regression, invalid `task`, unknown `models`) |

**Get job detail:**

```bash
curl http://localhost:8000/training/jobs/tj_20260603_0001
```

**List all jobs:**

```bash
curl http://localhost:8000/training/jobs
```

### Model Registry API (Phase 2-B-3)

All model endpoints live under `/models` and require `X-API-Key` when `ENABLE_API_AUTH=true`.

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/models` | List all models, grouped by model_name (summary) |
| `GET` | `/models/{model_name}` | List all versions of one model |
| `GET` | `/models/{model_name}/{version}` | Full detail of one model version |
| `POST` | `/models/{model_name}/{version}/promote` | Promote to production |
| `POST` | `/models/{model_name}/{version}/archive` | Archive (blocked if production) |

```bash
# List all models (grouped summary)
curl http://localhost:8000/models

# All versions of a model
curl http://localhost:8000/models/sales_drop_predictor

# Full detail (metrics + feature_schema)
curl http://localhost:8000/models/sales_drop_predictor/v1

# Promote to production (auto-demotes current production to staging)
curl -X POST http://localhost:8000/models/sales_drop_predictor/v2/promote

# Archive a staging/experiment version
curl -X POST http://localhost:8000/models/sales_drop_predictor/v1/archive
# → 400 if production: "Cannot archive a production model. Promote another version first."
```

**Model Registry status codes:**

| Code | Condition |
|---|---|
| `200` | Request succeeded |
| `400` | Attempted to archive a production model |
| `401` | `ENABLE_API_AUTH=true` and `X-API-Key` missing / wrong |
| `404` | `model_name` or `(model_name, version)` not found |

### Prediction API (Phase 2-B-4)

All prediction endpoints live under `/predict` and require `X-API-Key` when `ENABLE_API_AUTH=true`.

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/predict/{model_name}` | Single-record JSON inference |
| `POST` | `/predict/{model_name}/batch` | Batch CSV inference (multipart upload) |

**Single-record prediction:**

```bash
curl -X POST http://localhost:8000/predict/sales_drop_predictor \
  -H "Content-Type: application/json" \
  -d '{
    "input_data": {
      "store_id": "S0001",
      "sales_30d": 54570756,
      "sales_60d": 67094071,
      "qscv_score": 82.35,
      "cs_count": 8,
      "delivery_ratio": 0.858,
      "region": "서울",
      "store_type": "직영"
    },
    "log": true,
    "caller": "api_test"
  }'
```

Response (`200 OK`):

```json
{
  "success": true,
  "message": "Prediction complete.",
  "data": {
    "model_name": "sales_drop_predictor",
    "version": "v1",
    "task": "classification",
    "prediction": 0,
    "prediction_label": "0",
    "probability": 0.37,
    "score": null,
    "threshold": null,
    "latency_ms": 248.25,
    "request_id": "req_20260604_085402_000001",
    "warnings": []
  }
}
```

**With version + threshold override:**

```bash
curl -X POST http://localhost:8000/predict/sales_drop_predictor \
  -H "Content-Type: application/json" \
  -d '{"input_data": {...}, "version": "v1", "threshold": 0.3}'
```

**Batch prediction (CSV upload):**

```bash
curl -X POST http://localhost:8000/predict/sales_drop_predictor/batch \
  -F "file=@data/samples/sample_classification.csv" \
  -F "save_output=true" \
  -F "log=true"
```

Response includes `n_rows`, `output_path` (when `save_output=true`), and `preview` (first 5 rows).

**Prediction API status codes:**

| Code | Condition |
|---|---|
| `200` | Prediction successful |
| `400` | Model error (unexpected inference failure) |
| `401` | `ENABLE_API_AUTH=true` and `X-API-Key` missing / wrong |
| `404` | `model_name` not found, no production version, artifact files missing |
| `415` | Batch upload is not a `.csv` file |
| `422` | Required features missing from `input_data` |

**Prediction logging:**

When `log=true` (default), each single-record prediction is appended to `metadata/prediction_logs.jsonl`:

```json
{"request_id": "req_20260604_085402_000001", "model_name": "sales_drop_predictor", "version": "v1", "input_hash": "cc9df2e71eb45ca7", "prediction": 0, "probability": 0.37, "score": null, "predicted_at": "2026-06-04T08:54:02+09:00", "caller": "api_test", "latency_ms": 248.25}
```

**Swagger UI:**

Navigate to <http://localhost:8000/docs> to test interactively:
- `POST /predict/{model_name}` — use the "Try it out" button, paste JSON input
- `POST /predict/{model_name}/batch` — use the "Try it out" button, upload a CSV file

### Run tests

```bash
pytest -v
# 203+ tests pass (Phase 1-A through Phase 4-A)
```

---

## Database (Phase 4-A)

Phase 4-A는 JSON 기반 메타데이터 저장소를 그대로 유지하면서 PostgreSQL 마이그레이션을 위한 **기반 인프라**만 추가합니다.

### 현재 기본값: JSON 백엔드

아무것도 변경하지 않아도 기존과 동일하게 동작합니다.

```bash
# 기본값 — JSON 파일 기반 (Phase 1~3 동일 동작)
STORAGE_BACKEND=json
```

### Alembic 마이그레이션 (SQLite 로컬 개발)

PostgreSQL 없이 로컬 SQLite 파일로 스키마를 확인할 수 있습니다.

```bash
# 로컬 SQLite 파일에 테이블 생성
alembic upgrade head

# 현재 리비전 확인
alembic current

# 롤백
alembic downgrade -1

# SQL 스크립트 생성 (리뷰용)
alembic upgrade head --sql
```

### Alembic 마이그레이션 (PostgreSQL)

```bash
# .env 파일에 설정
DATABASE_URL=postgresql+asyncpg://fdam:password@localhost:5432/fdam_ml

# 마이그레이션 실행
alembic upgrade head
```

### 환경변수 요약

| 변수 | 기본값 | 설명 |
|------|--------|------|
| `STORAGE_BACKEND` | `json` | `json` = JSON 파일(기본), `postgres` = PostgreSQL |
| `DATABASE_URL` | `sqlite+aiosqlite:///./fdam_ml_dev.db` | SQLAlchemy async DB URL |
| `SYNC_DATABASE_URL` | `sqlite:///./fdam_ml_dev.db` | SQLAlchemy sync DB URL (Repository layer) |
| `TEST_DATABASE_URL` | `sqlite+aiosqlite:///:memory:` | 테스트용 in-memory SQLite |

### JSON → PostgreSQL 데이터 이전 (Phase 4-F)

기존 JSON 파일 데이터를 PostgreSQL로 이전합니다.

```bash
# 1. 스키마 생성
SYNC_DATABASE_URL=postgresql+psycopg2://fdam:pw@localhost:5432/fdam_ml \
alembic upgrade head

# 2. Dry Run (건수 확인)
SYNC_DATABASE_URL=postgresql+psycopg2://fdam:pw@localhost:5432/fdam_ml \
python scripts/migrate_json_to_postgres.py --dry-run

# 3. 전체 마이그레이션 + 검증
SYNC_DATABASE_URL=postgresql+psycopg2://fdam:pw@localhost:5432/fdam_ml \
python scripts/migrate_json_to_postgres.py --verify

# 4. STORAGE_BACKEND 전환
STORAGE_BACKEND=postgres SYNC_DATABASE_URL=... uvicorn src.api.main:app --reload
```

### PostgreSQL → JSON Export (롤백)

```bash
# 즉시 롤백: 환경변수만 변경
STORAGE_BACKEND=json uvicorn src.api.main:app --reload

# 데이터 덤프 (DB → JSON)
SYNC_DATABASE_URL=postgresql+psycopg2://fdam:pw@localhost:5432/fdam_ml \
python scripts/export_postgres_to_json.py --output-dir outputs/exports/rollback
```

> **중요**: `STORAGE_BACKEND=json`이 기본값이므로 `DATABASE_URL`을 설정하지 않아도 기존 CLI, FastAPI, React, Docker Compose 모두 그대로 동작합니다.

### DB 모듈 구조

```
src/db/
├── __init__.py          # 공개 API 재내보내기
├── base.py              # DeclarativeBase, TimestampMixin, pk_bigint
├── session.py           # create_async_engine, AsyncSessionLocal, get_db_session
└── models/
    ├── __init__.py
    ├── dataset.py        # DatasetORM     → datasets 테이블
    ├── training_job.py   # TrainingJobORM → training_jobs 테이블
    ├── model_version.py  # ModelVersionORM → model_versions 테이블
    └── prediction_log.py # PredictionLogORM → prediction_logs 테이블
```

---

## Frontend (Phase 3-A)

React 18 + TypeScript + Vite 기반 관리 UI.

### 사전 요구사항
- Node.js ≥ 20
- npm ≥ 9

### 설치 및 실행

```bash
# 1. 의존성 설치
cd frontend
npm install

# 2. 개발 서버 실행 (http://localhost:5173)
npm run dev

# 3. 프로덕션 빌드
npm run build

# 4. 빌드 결과 미리보기
npm run preview
```

### 환경 변수 (frontend/.env.local)

```bash
VITE_API_BASE_URL=http://localhost:8000   # FastAPI 서버 URL
VITE_API_KEY=                             # X-API-Key (ENABLE_API_AUTH=true 시 설정)
```

### Docker Compose 실행 (권장 — Phase 5-A)

가장 빠른 시연 방법입니다. Docker가 설치되어 있으면 단 한 줄로 전체 스택을 실행할 수 있습니다.

**사전 요구사항:** Docker Desktop (macOS/Windows) 또는 Colima + Docker CLI (macOS)

```bash
# 1. 이미지 빌드 + 전체 실행 (백그라운드)
make up
# 또는
docker compose up -d

# 접속 주소:
#   Backend API : http://localhost:8000
#   Swagger UI  : http://localhost:8000/docs
#   Frontend    : http://localhost:5173

# 2. 로그 확인
make logs
# 또는
docker compose logs -f

# 3. 종료
make down
```

**유용한 Makefile 타겟:**
```bash
make build    # 이미지 재빌드
make status   # 컨테이너 상태 확인
make clean    # 컨테이너 + 이미지 정리
make test     # 로컬 pytest + ruff + 프론트 빌드 검증
```

**Docker 시연 순서:**
```bash
# 1. 전체 실행
make up

# 2. 서버 연결 확인
curl http://localhost:8000/health

# 3. 브라우저에서 http://localhost:5173 접속
#    → 대시보드 → 서버 상태 "정상" 확인

# 4. /settings 화면에서 API 연결 테스트 (선택 사항)

# 5. /datasets → CSV 업로드

# 6. /training → 학습 Job 생성

# 7. /models → Production 승격

# 8. /predictions → 예측 테스트
```

**API Key 사용 시 Docker Compose 설정:**
```bash
# .env 파일 생성 (gitignored)
cp .env.example .env

# .env에서 인증 활성화
ENABLE_API_AUTH=true
FDAM_ML_API_KEY=my-secret-key

# 재시작
docker compose down && docker compose up -d

# 브라우저 http://localhost:5173/settings 에서
# API Key 입력 → 저장 → 연결 테스트
```

**원격 배포 시 (다른 서버):**
```bash
# VITE_API_BASE_URL을 실제 API 도메인으로 설정 후 이미지 재빌드
VITE_API_BASE_URL=https://api.yourdomain.com docker compose up --build -d
```

---

### 로컬 개발 실행 순서

```bash
# 터미널 1 — FastAPI 백엔드
uvicorn src.api.main:app --reload

# 터미널 2 — React 프론트엔드
cd frontend && npm run dev
```

그런 다음 <http://localhost:5173> 접속 → 대시보드에서 서버 상태 확인.

### 전체 시연 순서 (Phase 3-F 기준)

1. 백엔드 + 프론트엔드 동시 실행 (위 참조)
2. <http://localhost:5173> 접속 → **대시보드** 확인
   - 서버 상태, 데이터셋 수, 학습 Job 수, 모델 수 표시
   - "추천 사용 순서" 카드에서 각 기능 바로가기
3. (API 인증 사용 시) `/settings` → API Key 입력 → 저장 → 연결 테스트
4. `/datasets` → CSV 업로드 → 데이터셋 등록
5. `/training` → 데이터셋 선택 → 학습 Job 생성 → 결과 확인
6. `/models` → 학습된 모델 버전 확인 → Production 승격
7. `/predictions` → 모델 선택 → 단건 JSON 예측 or 배치 CSV 예측

### Settings 화면 사용법 (Phase 3-F)

1. <http://localhost:5173/settings> 접속
2. **API Base URL** — FastAPI 서버 주소 입력 (기본: `http://localhost:8000`)
3. **API Key** — 백엔드에서 `ENABLE_API_AUTH=true`로 설정한 경우에만 필요
4. **🔗 연결 테스트** 버튼으로 서버 연결 확인
5. **저장** 버튼 → localStorage에 저장, 이후 모든 API 호출에 자동 적용
6. 새로고침 후에도 설정이 유지됨

**API Key 설정 방법:**
```bash
# 1. 백엔드 .env 설정
ENABLE_API_AUTH=true
FDAM_ML_API_KEY=my-secret-key

# 2. 서버 재시작
uvicorn src.api.main:app --reload

# 3. 브라우저 Settings 화면에서 API Key 입력 후 저장
# http://localhost:5173/settings
```

### Dashboard 화면 (Phase 3-F)

- **서버 상태**: FastAPI 연결 여부 실시간 표시 (30초 간격 자동 갱신)
- **통계 카드**: 데이터셋 수 · 학습 Job 수 · 전체 모델 수 · Production 모델 수
- **추천 사용 순서**: 4단계 워크플로 가이드 (각 단계에서 해당 화면으로 이동)
- **최근 학습 Job**: 가장 최근 5개 Job (상태 badge 포함, 클릭 시 학습 화면으로 이동)
- **최근 모델**: 가장 최신 5개 모델 (Production 버전 표시, 클릭 시 모델 화면으로 이동)

### Dataset 화면 사용법

1. <http://localhost:5173/datasets> 접속
2. **"＋ 새 데이터셋 업로드"** 버튼 클릭 → 업로드 모달 열림
3. CSV 파일을 **드래그 & 드롭** 하거나 클릭해서 선택
4. **데이터셋 이름**, **작업 유형** (분류/회귀/이상 감지), **타겟 컬럼** 입력
5. **업로드** 버튼 클릭 → 성공 시 모달 닫힘 + 목록 자동 갱신
6. 데이터셋 카드 클릭 → **상세 정보 모달** 열림
   - **기본 정보 탭**: dataset_id, 행/열 수, 컬럼 구조 (이름/유형/결측률)
   - **미리보기 탭**: 상위 10/30/50 행 테이블 (가로 스크롤 지원)

**CSV 업로드 테스트 방법:**
```bash
# 샘플 파일로 테스트
# 1. 서버 실행 후 브라우저에서 http://localhost:5173/datasets 접속
# 2. 업로드 버튼 → data/samples/sample_classification.csv 선택
# 3. 이름: sample_clf, 작업: 분류, 타겟: sales_drop_next_month
```

### Training 화면 사용법 (Phase 3-C)

전체 흐름: **데이터셋 업로드 → 학습 Job 생성 → 결과 확인**

1. 먼저 `/datasets` 화면에서 CSV를 업로드하고 데이터셋을 등록합니다.
2. <http://localhost:5173/training> 접속
3. **"새 학습 Job 생성"** 카드에서 옵션을 설정합니다:
   - **데이터셋**: 등록된 데이터셋 목록에서 선택
   - **모델 이름**: 예) `sales_drop_predictor`
   - **작업 유형**: 분류 / 회귀 / 이상 감지 중 선택
   - **타겟 컬럼**: 분류·회귀는 필수 (예: `sales_drop_next_month`), 이상 감지는 선택 사항
   - **모델 선택**: `auto`(기본) 또는 특정 모델 직접 선택
   - **평가 지표**: 기본값 사용 또는 직접 선택 (분류: f1/recall/precision/accuracy, 회귀: rmse/mae/r2)
   - **결정 임계값**: 분류 전용, 0~1 범위 (기본: 0.5)
   - **Promote 토글**: 학습 완료 후 production 버전으로 즉시 승격 여부
4. **▶ 학습 시작** 클릭 → 서버에서 동기적으로 학습 실행 (수십 초 소요)
5. 학습 완료 시 **결과 카드** 표시:
   - 모델 이름 + 버전 (예: `sales_drop_predictor v1`)
   - 🚀 production 승격 여부
   - F1/Accuracy/Precision/Recall (분류) 또는 RMSE/MAE/R² (회귀) 등 성능 지표
6. **최근 학습 Job** 목록에서 과거 Job 이력 확인
7. Job 행 클릭 → **상세 모달** 열림 (타겟 컬럼, 선택 모델, 전체 지표, 오류 메시지)

**promote 옵션 설명:**
- `promote ON`: 학습이 성공하면 해당 모델을 즉시 production 버전으로 지정합니다.
  예측 API(`POST /predict/{model_name}`)에서 버전 지정 없이 바로 사용 가능합니다.
- `promote OFF`: 학습된 모델은 `experiment` 상태로 저장됩니다.
  나중에 모델 레지스트리에서 수동으로 승격할 수 있습니다.

**End-to-End 예시 (분류):**
```bash
# 1. 데이터셋 업로드
curl -X POST http://localhost:8000/datasets/upload \
  -F "dataset_name=sample_clf" \
  -F "task=classification" \
  -F "target=sales_drop_next_month" \
  -F "file=@data/samples/sample_classification.csv"
# → dataset_id: ds_YYYYMMDD_0001

# 2. UI에서 학습 실행
#    http://localhost:5173/training 접속
#    데이터셋 선택, 모델 이름 입력, promote ON → 학습 시작

# 3. 결과 확인
curl http://localhost:8000/training/jobs  # 목록
curl http://localhost:8000/training/jobs/tj_YYYYMMDD_0001  # 상세
```

### Prediction Test 화면 사용법 (Phase 3-E)

#### 단건 예측 테스트

1. <http://localhost:5173/predictions> 접속
2. **모델 선택** 드롭다운에서 모델 이름 선택 (★ 표시 = production 버전 있음)
3. **버전** 드롭다운: "production 자동 사용" 유지 또는 특정 버전 선택
4. **🔮 단건 예측** 탭 선택
5. **입력 데이터 (JSON)** textarea에 특성 JSON 입력
   - **예시 JSON** 버튼 클릭 → 모델 특성 목록 기반 자동 완성
6. (분류 모델) **Threshold** 입력 — 비워두면 모델 저장값 사용
7. **▶ 예측 실행** 클릭
8. 결과 카드 표시:
   - 예측값 (분류: 0/1, 회귀: float, 이상 감지: -1/1)
   - 양성 확률 (분류), 이상 점수 (이상 감지)
   - Latency, Request ID, 경고 메시지
   - **원본 JSON 응답 보기** 아코디언

**단건 예측 테스트 방법:**
```bash
# 서버 실행 후 데이터셋 업로드 → 학습 → UI에서 예측
# 또는 curl로 직접 테스트:
curl -X POST http://localhost:8000/predict/sales_drop_predictor \
  -H "Content-Type: application/json" \
  -d '{"input_data": {"store_id": "S0001", "sales_30d": 54570756, "qscv_score": 82.35}}'
```

#### 배치 예측 테스트

1. <http://localhost:5173/predictions> 접속
2. 모델/버전 선택 (단건과 동일)
3. **📊 배치 예측** 탭 선택
4. CSV 파일을 **드래그 & 드롭** 하거나 클릭해서 선택
   - 모델이 기대하는 특성 컬럼이 포함된 .csv 파일 필요
5. (선택) Threshold, 결과 CSV 저장 토글, 로그 토글 설정
6. **▶ 배치 예측 실행** 클릭
7. 결과 표시:
   - 처리된 행 수
   - 결과 CSV 저장 경로 (저장한 경우) + 복사 버튼
   - 결과 미리보기 테이블 (상위 5행, 예측 컬럼 하이라이트)

**배치 예측 테스트 방법:**
```bash
# 샘플 CSV로 배치 예측 테스트:
curl -X POST http://localhost:8000/predict/sales_drop_predictor/batch \
  -F "file=@data/samples/sample_classification.csv" \
  -F "save_output=true" \
  -F "log=true"
# → n_rows, output_path, preview(5행)
```

**에러 처리:**
- 모델 미선택 → 예측 버튼 비활성화
- JSON 파싱 실패 → "JSON 형식이 올바르지 않습니다." 메시지
- 필수 특성 누락 422 → "유효성 오류: Missing required features: [...]" 표시
- 모델 없음 404 → "리소스를 찾을 수 없습니다." 표시
- CSV가 아닌 파일 → ".csv 파일만 업로드 가능합니다." 표시

### Model Registry 화면 사용법 (Phase 3-D)

1. <http://localhost:5173/models> 접속
2. **상단 요약 카드**: 전체 모델 수 / Production 수 / 아카이브 수 확인
3. **모델 카드 그리드**: 등록된 모델이 카드 형식으로 표시됩니다.
   - 녹색 점(●)이 있는 카드는 production 버전이 있는 모델
   - 카드에는 최신 버전 상태, 알고리즘, 주요 지표가 표시됩니다.
4. **모델 카드 클릭** → **버전 목록 모달** 열림
   - 모든 버전을 최신순으로 표시 (version, 상태 badge, 알고리즘, 지표, 생성 일시)
   - **🚀 승격** 버튼: production이 아닌 버전에 표시 — 클릭 시 production으로 승격
   - **📦 보관** 버튼: 아카이브되지 않은 버전에 표시 — 클릭 시 archived로 변경
   - production 모델을 보관하려 하면 경고 메시지 표시
5. **버전 행 클릭** → **상세 정보 모달** 열림
   - 기본 정보 (모델명, 버전, task, 알고리즘, 생성 일시, 모델 경로)
   - 성능 지표 grid (★ = 최고 모델 선택 기준 지표)
   - 특성 정보 (수치형/범주형/제외 컬럼 목록, 전체 특성 수)
   - 상세 모달에서도 직접 승격/보관 가능

**promote 정책:**
- 한 `model_name`당 production 버전은 1개만 유지됩니다.
- 새 버전을 production으로 승격하면 기존 production은 자동으로 `staging`으로 변경됩니다.
- 예측 API(`POST /predict/{model_name}`)는 production 버전을 기본으로 사용합니다.

**archive 정책:**
- production 상태의 버전은 바로 보관할 수 없습니다.
- 먼저 다른 버전을 production으로 승격한 뒤 archive를 시도하세요.
- archived 버전도 promote를 통해 production으로 다시 지정할 수 있습니다.

**status 생명주기:** `experiment` → `staging` → `production` ↔ `archived`

### 프론트엔드 디렉토리 구조

```
frontend/src/
├── app/
│   ├── providers/QueryProvider.tsx   # TanStack Query 설정
│   └── router.tsx                    # React Router 라우팅
├── entities/
│   ├── dataset/
│   │   ├── api/datasetApi.ts         # Dataset API 호출 함수
│   │   └── model/types.ts            # Dataset 도메인 타입
│   ├── training/
│   │   ├── api/trainingApi.ts        # Training Job API 호출 함수
│   │   └── model/types.ts            # Training Job 도메인 타입
│   ├── model/
│   │   ├── api/modelApi.ts           # Model Registry API 호출 함수
│   │   └── model/types.ts            # Model 도메인 타입
│   └── prediction/
│       ├── api/predictionApi.ts      # Prediction API 호출 함수 (single + batch)
│       └── model/types.ts            # Prediction 도메인 타입
├── features/
│   ├── datasets/
│   │   ├── hooks/useDatasets.ts      # Dataset 커스텀 훅
│   │   └── ui/                       # Dataset 전용 컴포넌트
│   ├── training/
│   │   ├── hooks/useTraining.ts      # Training Job 커스텀 훅
│   │   └── ui/
│   │       ├── TrainingJobForm.tsx   # 학습 Job 생성 폼 + 결과 카드
│   │       ├── TrainingJobList.tsx   # 학습 Job 목록 테이블
│   │       └── TrainingJobDetailModal.tsx  # 상세 결과 모달
│   ├── models/
│   │   ├── hooks/useModels.ts        # Model Registry 커스텀 훅
│   │   └── ui/
│   │       ├── ModelCard.tsx         # 모델 요약 카드
│   │       ├── ModelVersionsModal.tsx  # 버전 목록 + promote/archive 버튼
│   │       └── ModelDetailModal.tsx  # 전체 상세 + 작업 버튼
│   └── predictions/
│       ├── hooks/usePredictions.ts   # Prediction 커스텀 훅 (usePredictSingle, usePredictBatch)
│       └── ui/
│           ├── ModelVersionSelector.tsx  # 모델/버전 공통 선택 컴포넌트
│           ├── SinglePredictForm.tsx     # 단건 예측 폼 + 결과 카드
│           └── BatchPredictForm.tsx      # 배치 예측 폼 + 결과 테이블
├── pages/
│   ├── dashboard/DashboardPage.tsx   # 메인 대시보드
│   ├── datasets/DatasetsPage.tsx     # 데이터셋 관리 (Phase 3-B)
│   ├── training/TrainingPage.tsx     # 학습 Job 관리 (Phase 3-C ✅)
│   ├── models/ModelsPage.tsx         # 모델 레지스트리 (Phase 3-D ✅)
│   ├── predictions/PredictionsPage.tsx  # 예측 테스트 (Phase 3-E ✅)
│   └── settings/SettingsPage.tsx     # 설정
├── widgets/
│   ├── sidebar/Sidebar.tsx           # 사이드바 내비게이션
│   └── layout/DashboardLayout.tsx    # 공통 레이아웃
└── shared/
    ├── api/
    │   ├── client.ts                 # Axios 인스턴스 + ApiResponse<T>
    │   └── health.ts                 # GET /health 호출
    ├── ui/
    │   ├── Card/                     # 카드 컴포넌트
    │   ├── Badge/                    # StatusBadge
    │   └── States/                   # Spinner, ErrorState, EmptyState
    └── styles/
        ├── tokens.css                # Toss 스타일 CSS 변수
        └── global.css                # 전역 스타일
```

### 라우팅

| 경로 | 페이지 | 상태 |
|---|---|---|
| `/` | → `/dashboard` 리다이렉트 | ✅ |
| `/dashboard` | 대시보드 (서버 상태 + 4 카드) | ✅ |
| `/datasets` | 데이터셋 관리 (목록, 업로드, 상세, 미리보기) | ✅ |
| `/training` | 학습 Job 관리 (생성 폼, 목록, 상세 결과) | ✅ Phase 3-C |
| `/models` | 모델 레지스트리 (버전 목록, promote, archive) | ✅ Phase 3-D |
| `/predictions` | 예측 테스트 (단건 JSON, 배치 CSV, 결과 표시) | ✅ Phase 3-E |
| `/settings` | 설정 (API URL, API Key, 연결 테스트) | ✅ Phase 3-F |
| `/feature-templates` | 변수 템플릿 관리 (템플릿 CRUD, 변수 항목, 컬럼 매핑, 자동 매핑) | ✅ Phase 6-F |

### Spring 서비스 연동 (Phase 6-I)

FDAM ML Studio를 프담 Spring 서비스에서 호출하는 연동 설계가 완료되었습니다.
설계 문서: [`docs/fdam_spring_integration_plan.md`](docs/fdam_spring_integration_plan.md)

**핵심 연동 API:**

| API | 용도 |
|-----|------|
| `GET /health` | 서버 상태 확인 (인증 불필요) |
| `POST /predict/{model_name}` | 단건 JSON 예측 |
| `POST /predict/{model_name}/batch` | 배치 CSV 예측 |
| `GET /models` | 모델 목록 조회 |
| `GET /feature-templates/{id}` | 컬럼 매핑 참조 |

**첫 PoC 권장 순서:**
1. **매출 하락 예측** (`sales_drop_predictor`) — 데이터 가용성 높음, 표현 직관적
2. **사입 의심 패턴 탐지** (`procurement_risk_detector`) — 본사 물류 DB 연결 후 착수

> ⚠️ **사입 관련 표현 주의**: "사입 확정", "사입 적발" 사용 금지. "본사 물류 구매 점검 필요", "사입 의심 패턴" 표현 사용.

**Spring 의존성 추가:**
```gradle
dependencies {
    // RestClient: Spring Boot 3.2+ 내장 (별도 불필요)
    implementation 'org.springframework.retry:spring-retry'
    implementation 'org.springframework.boot:spring-boot-starter-aop'
    implementation 'org.apache.httpcomponents.client5:httpclient5'
}
```

**실제 Spring 구현은 별도 프담 백엔드 프로젝트에서 진행.**

---

### 사입 의심 패턴 탐지 PoC 사용법 (Phase 6-H)

```bash
# 1. 서버 실행
uvicorn src.api.main:app --reload

# 2. Feature Template + 픽스처 설정
python scripts/setup_poc_fixtures.py

# 3. 샘플 데이터 업로드 (React UI 또는 curl)
curl -X POST http://localhost:8000/datasets/upload \
  -F "file=@data/samples/sample_procurement_risk.csv" \
  -F "dataset_name=procurement_risk_sample" \
  -F "task=classification" \
  -F "target=procurement_risk_label" \
  -F "template_id=procurement_risk_template"

# 4. 학습 실행
curl -X POST http://localhost:8000/training/jobs \
  -H "Content-Type: application/json" \
  -d '{
    "dataset_id": "ds_YYYYMMDD_NNNN",
    "model_name": "procurement_risk_detector",
    "task": "classification",
    "target": "procurement_risk_label",
    "promote": true,
    "template_id": "procurement_risk_template"
  }'

# 5. 단건 예측
curl -X POST http://localhost:8000/predict/procurement_risk_detector \
  -H "Content-Type: application/json" \
  -d '{"input_data": {"pos_sales_amount": 80000000, "logistics_purchase_amount": 12000000, ...}}'
# prediction=0: 정상 구매 패턴
# prediction=1: 본사 물류 구매 점검 필요 (사입 의심 신호)
```

> **주의**: 예측값 1은 "사입 확정"이 아닙니다. "본사 물류 구매 점검 필요" 신호입니다.
> 상세 가이드는 `docs/procurement_risk_poc.md`를 참조하세요.

### CLI overview

```bash
python -m src.cli.main --help
```

```
Commands:
  train          Train candidate models on a CSV dataset.
  predict        Run single-record inference against a registered model.
  predict-batch  Run batch inference from a CSV file.
  list-models    List all registered models.
  list-versions  List versions for a specific model.
  show-model     Show full details of a model version.
  promote-model  Promote a model version to production.
  archive-model  Archive a model version.
```

---

### Train a model

#### Classification (auto model selection, promote to production)

```bash
python -m src.cli.main train \
  --dataset data/samples/sample_classification.csv \
  --dataset-name sample_classification \
  --target sales_drop_next_month \
  --task classification \
  --models auto \
  --model-name sales_drop_predictor \
  --promote
```

**Output (classification metrics):**
```
Loaded 'sample_classification.csv': 500 rows × 10 columns.
Dataset registered: ds_20260603_0001
Training 5 candidate model(s): ['logistic_regression', 'random_forest', ...]
  [logistic_regression] ✓ 0.12s
  [random_forest]       ✓ 0.45s
  ...
Best model: lightgbm  (f1=0.8523)
  f1        : 0.8523
  precision : 0.8612
  recall    : 0.8441
  roc_auc   : 0.9112
✅ Model saved: sales_drop_predictor v1
🚀 Promoted to production: sales_drop_predictor v1
```

#### Regression

```bash
python -m src.cli.main train \
  --dataset data/samples/sample_regression.csv \
  --dataset-name sample_regression \
  --target next_month_sales \
  --task regression \
  --models random_forest,lightgbm \
  --model-name sales_forecaster \
  --primary-metric rmse
```

**Output (regression metrics):**
```
Best model: lightgbm  (rmse=1234567.0000)
  rmse      : 1,234,567.0000
  mae       : 890,123.0000
  r2        : 0.8712
✅ Model saved: sales_forecaster v1
```

#### Anomaly detection

```bash
python -m src.cli.main train \
  --dataset data/samples/sample_anomaly.csv \
  --dataset-name sample_anomaly \
  --task anomaly \
  --models isolation_forest,local_outlier_factor \
  --model-name anomaly_detector
```

**Output (anomaly metrics):**
```
Best model: isolation_forest  (anomaly_ratio=0.0500)
  anomaly_ratio : 0.0500  (5.00%)
  anomaly_count : 25
✅ Model saved: anomaly_detector v1
```

#### Legacy compatibility wrappers

```bash
# Equivalent to `python -m src.cli.main train ...`
python train.py --dataset ... --task classification ...

# Equivalent to `python -m src.cli.main predict ...`
python predict.py --model-name ... --input-json '...'
```

---

### Single-record prediction

```bash
# Using inline JSON string
python -m src.cli.main predict \
  --model-name sales_drop_predictor \
  --input-json '{"qscv_score": 80, "sales_growth_rate": -0.12, ...}'

# Using a JSON file
python -m src.cli.main predict \
  --model-name sales_drop_predictor \
  --input-json-file data/samples/input.json

# Specify version and override threshold
python -m src.cli.main predict \
  --model-name sales_drop_predictor \
  --version v2 \
  --threshold 0.3 \
  --no-log \
  --input-json '{"qscv_score": 72, ...}'
```

**Output:**
```json
{
  "model_name": "sales_drop_predictor",
  "version": "v1",
  "prediction": 1,
  "prediction_label": "1",
  "probability": 0.8234,
  "score": null,
  "latency_ms": 23.4
}
```

---

### Batch prediction

```bash
# Run batch inference (no CSV save)
python -m src.cli.main predict-batch \
  --model-name sales_drop_predictor \
  --input-csv data/samples/sample_classification.csv

# Save result CSV to outputs/predictions/
python -m src.cli.main predict-batch \
  --model-name sales_drop_predictor \
  --input-csv data/samples/sample_classification.csv \
  --save-output

# Specify exact output path
python -m src.cli.main predict-batch \
  --model-name sales_drop_predictor \
  --input-csv data/samples/sample_classification.csv \
  --output-csv outputs/predictions/result.csv
```

**Output:**
```
✅ Batch prediction complete.
   Rows predicted : 500
   Model          : sales_drop_predictor v1
   Output saved   : outputs/predictions/sales_drop_predictor_v1_20260603_160500.csv
```

Result CSV columns appended: `prediction`, `prediction_label`, `prediction_probability`, `prediction_score`, `model_name`, `model_version`, `predicted_at`.

---

### Model lifecycle

#### List all models

```bash
python -m src.cli.main list-models
```

```
model_name                version  task             algorithm                  status       primary_metric   primary_value  created_at
────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
sales_drop_predictor      v1       classification   lightgbm                   production   f1                      0.8523  2026-06-03T16:00:00+09:00
sales_forecaster          v1       regression       lightgbm                   experiment   rmse              1234567.0000  2026-06-03T16:05:00+09:00
```

#### List versions of a specific model

```bash
python -m src.cli.main list-versions sales_drop_predictor
```

#### Show model details

```bash
python -m src.cli.main show-model sales_drop_predictor v1
```

#### Promote a version to production

```bash
python -m src.cli.main promote-model sales_drop_predictor v2
# → ✅ Promoted 'sales_drop_predictor' v2 to production.
```

#### Archive a version

```bash
python -m src.cli.main archive-model sales_drop_predictor v1
# → 📦 Archived 'sales_drop_predictor' v1.
```

---

## Project structure

```
fdam-ml-studio/
├── pyproject.toml             # project metadata, deps, ruff + pytest config
├── requirements.txt           # ~= compatible-release dep pins
├── .env.example               # env var template (copy to .env)
├── train.py                   # compat wrapper → python -m src.cli.main train
├── predict.py                 # compat wrapper → python -m src.cli.main predict
├── api.py                     # FastAPI server launcher (uvicorn convenience wrapper)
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
│   └── prediction_logs.jsonl  # Prediction log stream (append-only JSONL)
├── outputs/
│   ├── reports/               # per-run reports (gitignored)
│   └── predictions/           # batch prediction CSVs (gitignored)
├── templates/
│   └── use_case_presets.yaml  # MVP-3 preset templates (placeholder)
├── src/
│   ├── config/
│   │   ├── settings.py        # pydantic-settings Settings + get_settings()
│   │   └── constants.py       # task types, model keys, statuses, metrics
│   ├── datasets/              # loader / profiler / validator / registry
│   ├── preprocessing/         # cleaner / encoder / splitter / leakage
│   ├── models/                # factory / selector / trainer
│   ├── evaluation/            # evaluator / metrics / feature importance
│   ├── registry/              # model registry + versioning + model saver
│   ├── serving/               # predictor / batch predictor / prediction logger
│   ├── cli/                   # Typer CLI (main.py, train_cmd, predict_cmd, model_cmd)
│   ├── api/                   # FastAPI app + routes (Phase 2)
│   └── utils/                 # file / json / logging helpers
├── tests/
│   ├── test_config.py         # Phase 1-A: config + constants
│   ├── test_datasets.py       # Phase 1-B: loader / profiler / registry
│   ├── test_preprocessing.py  # Phase 1-C: cleaner / encoder / splitter / leakage
│   ├── test_models.py         # Phase 1-D: factory / selector / trainer / evaluator
│   ├── test_registry.py       # Phase 1-E: model saver + registry CRUD
│   ├── test_serving.py        # Phase 1-F: predictor / batch / logger
│   ├── test_cli.py            # Phase 1-G: CLI train / predict / model lifecycle
│   ├── test_api_health.py    # Phase 2-A: FastAPI health endpoint + auth
│   ├── test_api_datasets.py  # Phase 2-B-1: Dataset API upload/list/detail/preview
│   ├── test_api_training.py  # Phase 2-B-2: Training Job API create/list/detail
│   ├── test_api_models.py    # Phase 2-B-3: Model Registry API list/versions/detail/promote/archive
│   └── test_api_predictions.py # Phase 2-B-4: Prediction API single-record + batch CSV
└── docs/
    └── spec.md                # full specification (source of truth)
```

## Roadmap

| Phase | Scope |
|---|---|
| **Phase 1-A** ✅ | Scaffolding, config layer, constants, smoke tests |
| **Phase 1-B** ✅ | Dataset loader, profiler, registry |
| **Phase 1-C** ✅ | Preprocessing: cleaner, encoder, splitter, leakage checker |
| **Phase 1-D** ✅ | Model factory, selector, trainer, evaluator |
| **Phase 1-E** ✅ | Model saver + Model Registry CRUD |
| **Phase 1-F** ✅ | Serving: Predictor, Batch Predictor, Prediction Logger |
| **Phase 1-G** ✅ | Typer CLI: train / predict / predict-batch / model lifecycle |
| **Phase 2-A** ✅ | FastAPI app factory, `GET /health`, CORS, optional `X-API-Key` auth |
| **Phase 2-B-1** ✅ | Dataset API: upload / list / detail / preview |
| **Phase 2-B-2** ✅ | Training Job API: create / list / detail |
| **Phase 2-B-3** ✅ | Model Registry API: list / versions / detail / promote / archive |
| **Phase 2-B-4** ✅ | Prediction API: single-record JSON + batch CSV inference |
| **Phase 3-A** ✅ | React frontend scaffold: Vite + TS, design system, routing, dashboard |
| **Phase 3-B** ✅ | Dataset Management UI: list, upload, detail (schema), preview |
| **Phase 3-C** ✅ | Training Job UI: job 생성 폼, 목록, 상세 결과 확인 |
| **Phase 3-D** ✅ | Model Registry UI: 모델 카드, 버전 목록, 상세 모달, promote/archive |
| **Phase 3-E** ✅ | Prediction UI: 단건 JSON 예측, 배치 CSV 예측, 결과 표시 |
| **Phase 3-F** ✅ | 통합 검증: Dashboard 고도화, Settings 화면, localStorage API 설정 |
| **Phase 4** | DB ingestion (PostgreSQL via SQLAlchemy metadata) |
| **Phase 4-A** ✅ | DB infra: SQLAlchemy ORM models, Alembic migrations, async session (JSON default) |
| **Phase 5-A** ✅ | Docker Compose MVP: backend + frontend + healthchecks + Makefile |
| **Phase 5-B** ✅ | Docker Compose 고도화: nginx reverse proxy, PostgreSQL compose profile, production hardening |
| **Phase 6-A** ✅ | Workspace / Company / Brand / Feature Template 설계 문서 보완 (코드 변경 없음) |
| **Phase 6-B** ✅ | DB 테이블 확장: 신규 8테이블 + 기존 4테이블 nullable 컬럼 추가 (Alembic 마이그레이션) |
| **Phase 6-C** ✅ | Workspace / Company / Brand / ModelType API (CRUD) — 17 endpoints, 556 tests pass |
| **Phase 6-D** ✅ | Feature Template API (CRUD + 항목/컬럼 매핑 관리 + auto-map) — 14 endpoints, 607 tests pass |
| **Phase 6-E** ✅ | React Workspace / Company / Brand UI — WorkspaceSwitcher + 2 pages (/workspace, /companies) |
| **Phase 6-F** ✅ | React Feature Template UI — /feature-templates, Feature Items CRUD, Column Mappings CRUD, Auto-map |
| **Phase 6-G** ✅ | Workspace/Company/Brand/Template 컨텍스트를 Dataset/Training/Model에 선택적 연결 (기존 API 완전 호환) |
| **Phase 6-H** ✅ | 사입 의심 패턴 탐지 PoC — 샘플 데이터, Feature Template, 픽스처 스크립트, PoC 문서 |
| **Phase 6-I** ✅ | FDAM Spring 서비스 연동 설계 완료 — API 계약, DTO 8종, Spring Client 코드 예시, DB 설계, 보안 정책 (구현은 별도 프담 백엔드 프로젝트) |

Refer to `docs/spec.md` for the authoritative specification.
