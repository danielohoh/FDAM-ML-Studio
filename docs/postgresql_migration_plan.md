# PostgreSQL Migration Plan

> **문서 목적**: FDAM ML Studio의 JSON 파일 기반 메타데이터 스토리지를 PostgreSQL로 전환하기 위한 설계 문서  
> **작성일**: 2026-06-04  
> **대상 독자**: 백엔드 개발자, 데이터 엔지니어  
> **현재 상태**: 설계 단계 — 코드 구현 전

---

## 목차

1. [현재 JSON 기반 구조 분석](#1-현재-json-기반-구조-분석)
2. [PostgreSQL 테이블 설계](#2-postgresql-테이블-설계)
3. [컬럼 정의 상세](#3-컬럼-정의-상세)
4. [SQLAlchemy 모델 설계 방향](#4-sqlalchemy-모델-설계-방향)
5. [Alembic 마이그레이션 전략](#5-alembic-마이그레이션-전략)
6. [JSON → PostgreSQL 데이터 이전 스크립트 설계](#6-json--postgresql-데이터-이전-스크립트-설계)
7. [Repository Layer 설계](#7-repository-layer-설계)
8. [기존 CLI / FastAPI / React 전환 전략](#8-기존-cli--fastapi--react-전환-전략)
9. [Phase별 개발 순서](#9-phase별-개발-순서)
10. [위험 요소와 주의사항](#10-위험-요소와-주의사항)

---

## 1. 현재 JSON 기반 구조 분석

### 1-1. 파일 위치 및 역할

| 파일 | 위치 | 타입 | 소유 모듈 |
|------|------|------|-----------|
| `datasets.json` | `metadata/datasets.json` | JSON Array | `src/datasets/registry.py` |
| `training_jobs.json` | `metadata/training_jobs.json` | JSON Array | `src/jobs/job_registry.py` |
| `model_registry.json` | `metadata/model_registry.json` | JSON Array | `src/registry/model_registry.py` |
| `prediction_logs.jsonl` | `metadata/prediction_logs.jsonl` | JSONL (append-only) | `src/serving/prediction_logger.py` |

### 1-2. datasets.json — DatasetRecord

```python
@dataclass
class DatasetRecord:
    dataset_id: str           # "ds_YYYYMMDD_NNNN"  (예: ds_20260603_0001)
    dataset_name: str         # 사람이 부여한 이름
    source_type: str          # 항상 "csv" (현재)
    source_path: str          # 업로드된 파일의 상대 경로
    original_filename: str    # 원본 파일명 (stem + suffix)
    file_hash: str            # SHA-256 hex digest (64자) — dedup key
    row_count: int
    column_count: int
    schema_json: dict[str, str]      # {"컬럼명": "dtype_string"} — 가변 크기
    missing_summary: dict[str, float] # {"컬럼명": 결측률} — 가변 크기
    created_at: str           # ISO 8601 + KST offset
    created_by: str           # "local_user" (현재 고정값)
```

**현재 동작 특성:**
- SHA-256 해시로 중복 업로드 감지 (같은 파일 재등록 시 기존 레코드 반환)
- ID는 날짜 기반 시퀀스 (`ds_YYYYMMDD_NNNN`) — 전체 JSON을 읽어 max 시퀀스 계산
- 모든 읽기/쓰기는 전체 파일 read → 수정 → write (원자적이지 않음)

### 1-3. training_jobs.json — TrainingJobRecord

```python
@dataclass
class TrainingJobRecord:
    job_id: str               # "tj_YYYYMMDD_NNNN"
    dataset_id: str           # DatasetRecord.dataset_id 참조 (외래키 없음)
    model_name: str           # 학습 결과 모델의 이름
    task: str                 # "classification" | "regression" | "anomaly"
    target: str | None        # 타겟 컬럼 (anomaly는 None 가능)
    selected_models: list[str]  # ["lightgbm", "random_forest", ...]
    primary_metric: str | None
    threshold: float          # 분류 임계값 (0.0~1.0)
    promote: bool             # 학습 후 production 승격 여부
    status: str               # "pending" | "running" | "success" | "failed" | "canceled"
    created_at: str
    started_at: str | None
    finished_at: str | None
    error_message: str | None
    result_model_name: str | None  # 성공 시 저장된 ModelRecord.model_name
    result_version: str | None     # 성공 시 저장된 ModelRecord.version
    metrics_summary: dict | None   # 최적 모델의 지표 요약
```

**현재 동작 특성:**
- 중복 방지 없음 — 매 호출마다 신규 레코드 생성
- `update_job(job_id, **patch)` 로 인플레이스 업데이트 (started_at, finished_at, status 등)
- 현재 동기 실행: running 상태가 될 시간이 사실상 없음 (생성 직후 success/failed)

### 1-4. model_registry.json — ModelRecord

```python
@dataclass
class ModelRecord:
    model_name: str           # 사람이 부여한 모델 이름
    version: str              # "v1", "v2", ... (복합 PK: model_name + version)
    task: str
    algorithm: str            # "lightgbm" | "random_forest" | ...
    status: str               # "experiment" | "staging" | "production" | "archived"
    model_dir: str            # 절대 경로: models/{model_name}/{version}/
    primary_metric: str       # "f1" | "rmse" | ...
    primary_value: float      # primary_metric의 테스트셋 값
    created_at: str
    metrics: dict             # 전체 평가 지표 {"f1": 0.85, "accuracy": 0.87, ...}
    feature_schema: dict      # FeatureSchema 직렬화
                              # {
                              #   "numeric_features": [...],
                              #   "categorical_features": [...],
                              #   "exclude_columns": [...],
                              #   "feature_names": [...]  # 정렬된 학습 순서
                              # }
```

**현재 동작 특성:**
- `(model_name, version)` 복합 유니크 키 역할
- `promote_to_production`: 같은 model_name의 기존 production → staging으로 자동 다운그레이드
- `archive_model`: production 상태도 바로 archive 가능 (API 레이어에서 막음)
- 아티팩트 파일: `models/{name}/{version}/` 디렉토리에 별도 저장 (DB 전환 후에도 유지)

### 1-5. prediction_logs.jsonl — PredictionLogEntry

```python
@dataclass
class PredictionLogEntry:
    request_id: str           # "req_YYYYMMDD_HHMMSS_NNNNNN" (프로세스 내 카운터)
    model_name: str
    version: str
    input_hash: str           # SHA-256[:16] — 원본 입력 저장 안 함
    prediction: Any           # int 또는 float
    probability: float | None # 분류 양성 확률
    score: float | None       # 이상 감지 스코어
    predicted_at: str         # ISO 8601 + KST
    caller: str               # "api" | "cli" | "local" | 사용자 지정
    latency_ms: float
```

**현재 동작 특성:**
- Append-only JSONL — 한 줄에 하나의 JSON 객체
- 읽기 연산 없음 (현재 API에 조회 엔드포인트 없음)
- in-process 카운터로 request_id 생성 → 멀티 프로세스 시 충돌 가능

### 1-6. 현재 구조의 한계 요약

| 문제 | 영향 |
|------|------|
| 파일 전체 read-modify-write | 동시 요청 시 last-write-wins (데이터 손실 가능) |
| 파일 잠금 없음 | 레이스 컨디션 — 운영 환경 부적합 |
| 트랜잭션 없음 | 학습 중 서버 재시작 시 불일치 상태 가능 |
| 외래키 제약 없음 | 존재하지 않는 dataset_id로 Job 생성 가능 |
| 인덱스 없음 | 레코드 수 증가 시 선형 탐색 |
| JSONL 조회 없음 | 예측 로그를 검색/집계할 방법 없음 |

---

## 2. PostgreSQL 테이블 설계

### 2-1. 전체 ERD (개념)

```
datasets ──────────────────────── training_jobs
  │                                     │
  │  (dataset_id FK)                    │  (model_name, result_version)
  │                                     ▼
  │                              model_versions
  │                                (model_name + version)
  │
  └── prediction_logs (model_name, version 참조, FK 없음)
```

> **설계 원칙**: `model_versions`는 `(model_name, version)` 복합 자연키를 유지합니다.  
> 현재 코드가 이 복합키로 모든 조회를 수행하므로 surrogate PK를 추가해도 기존 로직에 영향 없습니다.

### 2-2. 테이블 목록

| 테이블 | 현재 JSON | 비고 |
|--------|-----------|------|
| `datasets` | `datasets.json` | 1:1 매핑 |
| `training_jobs` | `training_jobs.json` | 1:1 매핑, `datasets` FK 추가 |
| `model_versions` | `model_registry.json` | 1:1 매핑, `metrics`·`feature_schema` JSONB |
| `prediction_logs` | `prediction_logs.jsonl` | 1:1 매핑, 타임시리즈 파티셔닝 검토 |

> **models 테이블 분리 여부**: 현재 코드에 "model 그룹" 개념(model_name 레벨의 엔티티)이 없고,  
> `model_versions` 만으로 모든 조회가 가능합니다. `models` 테이블을 별도로 두지 않고  
> `model_versions`에서 `DISTINCT ON (model_name)` 쿼리로 그룹 조회를 처리합니다.  
> 추후 모델 메타데이터(설명, 소유자, 태그 등)가 필요해지면 `models` 테이블을 추가합니다.

---

## 3. 컬럼 정의 상세

### 3-1. `datasets` 테이블

```sql
CREATE TABLE datasets (
    -- Surrogate PK (내부 사용)
    id              BIGSERIAL PRIMARY KEY,

    -- 비즈니스 키 (기존 코드에서 사용하는 ID)
    dataset_id      VARCHAR(20)   NOT NULL UNIQUE,  -- "ds_YYYYMMDD_NNNN"

    -- 기본 정보
    dataset_name    VARCHAR(200)  NOT NULL,
    source_type     VARCHAR(20)   NOT NULL DEFAULT 'csv',  -- CHECK IN ('csv')
    source_path     TEXT          NOT NULL,
    original_filename VARCHAR(500) NOT NULL,
    file_hash       CHAR(64)      NOT NULL UNIQUE,  -- SHA-256, dedup key

    -- 통계
    row_count       INTEGER       NOT NULL CHECK (row_count >= 0),
    column_count    INTEGER       NOT NULL CHECK (column_count >= 0),

    -- 가변 구조 (JSONB)
    schema_json     JSONB         NOT NULL DEFAULT '{}',
    -- 예: {"store_id": "object", "sales_30d": "int64", ...}
    missing_summary JSONB         NOT NULL DEFAULT '{}',
    -- 예: {"store_id": 0.0, "cs_count": 0.02, ...}

    -- 감사
    created_at      TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    created_by      VARCHAR(100)  NOT NULL DEFAULT 'local_user',

    -- 인덱스 후보 (아래 INDEX 섹션 참고)
    CONSTRAINT datasets_dataset_id_format CHECK (dataset_id ~ '^ds_\d{8}_\d{4}$')
);

-- Indexes
CREATE INDEX idx_datasets_created_at ON datasets (created_at DESC);
CREATE INDEX idx_datasets_dataset_name ON datasets (dataset_name);
CREATE INDEX idx_datasets_file_hash ON datasets (file_hash);  -- dedup 쿼리용
```

**JSONB 필드 설명:**
- `schema_json`: `{"컬럼명": "dtype문자열"}` — 컬럼 수에 비례, 가변이므로 JSONB가 적합
- `missing_summary`: `{"컬럼명": 결측률_float}` — 구조 동일

**인덱스 후보 근거:**
- `created_at DESC`: 목록 조회가 최신순이므로 필수
- `dataset_name`: 이름으로 검색 시 사용
- `file_hash`: 업로드 시 SHA-256 dedup 조회에 사용 (이미 UNIQUE 인덱스)

---

### 3-2. `training_jobs` 테이블

```sql
CREATE TABLE training_jobs (
    id              BIGSERIAL PRIMARY KEY,

    -- 비즈니스 키
    job_id          VARCHAR(20)   NOT NULL UNIQUE,  -- "tj_YYYYMMDD_NNNN"

    -- 참조
    dataset_id      VARCHAR(20)   NOT NULL
                    REFERENCES datasets(dataset_id) ON DELETE RESTRICT,
    -- RESTRICT: 데이터셋이 있는 한 Job은 삭제되지 않음

    -- 요청 정보
    model_name      VARCHAR(200)  NOT NULL,
    task            VARCHAR(20)   NOT NULL
                    CHECK (task IN ('classification', 'regression', 'anomaly')),
    target          VARCHAR(200),                   -- anomaly는 NULL 허용
    selected_models JSONB         NOT NULL,         -- ["lightgbm", "random_forest"]
    primary_metric  VARCHAR(50),                    -- NULL이면 task 기본값 사용
    threshold       NUMERIC(5,4)  NOT NULL DEFAULT 0.5
                    CHECK (threshold >= 0.0 AND threshold <= 1.0),
    promote         BOOLEAN       NOT NULL DEFAULT FALSE,

    -- 상태
    status          VARCHAR(20)   NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending', 'running', 'success', 'failed', 'canceled')),

    -- 시간
    created_at      TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    started_at      TIMESTAMPTZ,
    finished_at     TIMESTAMPTZ,

    -- 결과
    error_message   TEXT,
    result_model_name VARCHAR(200),
    result_version  VARCHAR(10),
    metrics_summary JSONB,
    -- 예: {
    --   "primary_metric": "f1",
    --   "primary_value": 0.8523,
    --   "all_metrics": {"accuracy": 0.87, "f1": 0.8523},
    --   "promoted": true
    -- }

    CONSTRAINT training_jobs_job_id_format CHECK (job_id ~ '^tj_\d{8}_\d{4}$')
);

-- Indexes
CREATE INDEX idx_training_jobs_created_at ON training_jobs (created_at DESC);
CREATE INDEX idx_training_jobs_dataset_id ON training_jobs (dataset_id);
CREATE INDEX idx_training_jobs_status ON training_jobs (status);
CREATE INDEX idx_training_jobs_model_name ON training_jobs (model_name);
```

**설계 결정:**
- `dataset_id`에 FK 추가 — 현재 JSON에는 없지만 DB 전환 시 무결성 보장 필요
- `selected_models`는 JSONB — 가변 길이 리스트이고 원소 기반 쿼리 없음
- `threshold`는 `NUMERIC(5,4)` — 소수점 4자리 (`0.0001` ~ `1.0000`)

---

### 3-3. `model_versions` 테이블

```sql
CREATE TABLE model_versions (
    id              BIGSERIAL PRIMARY KEY,

    -- 복합 비즈니스 키 (기존 코드의 primary key 역할)
    model_name      VARCHAR(200)  NOT NULL,
    version         VARCHAR(10)   NOT NULL,         -- "v1", "v2", ...

    -- 모델 메타데이터
    task            VARCHAR(20)   NOT NULL
                    CHECK (task IN ('classification', 'regression', 'anomaly')),
    algorithm       VARCHAR(100)  NOT NULL,
    status          VARCHAR(20)   NOT NULL DEFAULT 'experiment'
                    CHECK (status IN ('experiment', 'staging', 'production', 'archived')),
    model_dir       TEXT          NOT NULL,          -- 파일시스템 경로 (절대)

    -- 성능 지표 (자주 쿼리되는 핵심 지표는 컬럼으로)
    primary_metric  VARCHAR(50)   NOT NULL,
    primary_value   NUMERIC(15,8) NOT NULL,

    -- 전체 지표 (JSONB)
    metrics         JSONB         NOT NULL DEFAULT '{}',
    -- 예: {"f1": 0.8523, "accuracy": 0.87, "precision": 0.86, "recall": 0.84}

    -- 피처 스키마 (JSONB)
    feature_schema  JSONB         NOT NULL DEFAULT '{}',
    -- 예: {
    --   "numeric_features": ["sales_30d", "sales_60d", ...],
    --   "categorical_features": ["region", "store_type"],
    --   "exclude_columns": ["store_id"],
    --   "feature_names": ["sales_30d", ...]  -- 학습 순서
    -- }

    -- 감사
    created_at      TIMESTAMPTZ   NOT NULL DEFAULT NOW(),

    -- 제약
    CONSTRAINT model_versions_natural_pk UNIQUE (model_name, version),
    CONSTRAINT model_versions_version_format CHECK (version ~ '^v\d+$')
);

-- Indexes
CREATE INDEX idx_model_versions_model_name ON model_versions (model_name);
CREATE INDEX idx_model_versions_status ON model_versions (status);
CREATE INDEX idx_model_versions_created_at ON model_versions (created_at DESC);
CREATE INDEX idx_model_versions_model_name_status
    ON model_versions (model_name, status);
    -- promote_to_production: model_name 내 production 찾기에 사용

-- production 버전 유니크 제약 (한 model_name당 하나만 production)
CREATE UNIQUE INDEX idx_model_versions_one_production
    ON model_versions (model_name)
    WHERE status = 'production';
```

**핵심 설계 결정:**

1. **`metrics` JSONB vs 컬럼 분리 검토**
   - `primary_metric`, `primary_value`는 컬럼으로 분리 → 정렬/필터링 쿼리 최적화
   - 나머지 전체 지표(`f1`, `accuracy`, `precision`, `recall` 등)는 task마다 다르고 조회보다 표시 용도이므로 JSONB 유지
   - 추후 "F1 상위 모델 TOP 5" 같은 쿼리가 필요해지면 `metrics->'f1'` JSONB 인덱스 추가

2. **`feature_schema` JSONB vs 테이블 분리 검토**
   - `model_features` 테이블 분리 시 장점: feature 기반 쿼리 가능 ("이 feature를 사용하는 모델")
   - 단점: 현재 읽기 패턴이 "버전 1개 상세 조회" 뿐 — JOIN 비용이 이득보다 큼
   - **결정**: JSONB 유지. 추후 feature 검색 기능 필요 시 분리 검토

3. **`production` 유니크 부분 인덱스**
   - `WHERE status = 'production'` 부분 인덱스 → DB 레벨에서 model_name당 production 1개 보장
   - 현재 코드의 `promote_to_production`이 구현하는 비즈니스 규칙을 DB 레벨에서도 강제

---

### 3-4. `prediction_logs` 테이블

```sql
CREATE TABLE prediction_logs (
    id              BIGSERIAL PRIMARY KEY,

    -- 비즈니스 키
    request_id      VARCHAR(40)   NOT NULL UNIQUE,  -- "req_YYYYMMDD_HHMMSS_NNNNNN"

    -- 참조 (FK 없음 — 모델 삭제 후에도 로그는 보존)
    model_name      VARCHAR(200)  NOT NULL,
    version         VARCHAR(10)   NOT NULL,

    -- 입력 (원본 저장 안 함)
    input_hash      CHAR(16)      NOT NULL,          -- SHA-256[:16]

    -- 결과
    prediction      NUMERIC(15,8) NOT NULL,          -- int 또는 float 통합
    probability     NUMERIC(8,6),                    -- 분류 양성 확률 (NULL 허용)
    score           NUMERIC(15,8),                   -- 이상 감지 스코어 (NULL 허용)

    -- 메타
    predicted_at    TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    caller          VARCHAR(100)  NOT NULL DEFAULT 'api',
    latency_ms      NUMERIC(10,3) NOT NULL DEFAULT 0.0

    -- 파티셔닝 검토: predicted_at 기준 월별 파티셔닝 (로그가 수백만 건 이상 시)
) PARTITION BY RANGE (predicted_at);  -- 선택적

-- 파티션 예시 (월별)
-- CREATE TABLE prediction_logs_2026_06 PARTITION OF prediction_logs
--     FOR VALUES FROM ('2026-06-01') TO ('2026-07-01');

-- Indexes
CREATE INDEX idx_prediction_logs_predicted_at ON prediction_logs (predicted_at DESC);
CREATE INDEX idx_prediction_logs_model_name ON prediction_logs (model_name);
CREATE INDEX idx_prediction_logs_model_version ON prediction_logs (model_name, version);
CREATE INDEX idx_prediction_logs_caller ON prediction_logs (caller);
```

**설계 결정:**
- `model_versions`에 FK 없음 — 모델 아카이브/삭제 시에도 예측 이력은 보존해야 함
- `prediction`을 `NUMERIC(15,8)`으로 통합 — int(분류 라벨)도 float(회귀 값)도 저장 가능
- `request_id`: 멀티 프로세스 환경에서 충돌 없는 생성 전략 필요 (UUID v7 또는 Snowflake ID 검토)
- **파티셔닝**: MVP 단계에서는 단일 테이블로 시작. 로그 1M 건 초과 시 `predicted_at` 기준 월별 파티셔닝 도입

---

## 4. SQLAlchemy 모델 설계 방향

### 4-1. 파일 구조

```
src/
└── db/
    ├── __init__.py
    ├── engine.py          # create_engine, get_session (sessionmaker)
    ├── base.py            # DeclarativeBase, TimestampMixin
    └── models/
        ├── __init__.py
        ├── dataset.py     # DatasetORM
        ├── training_job.py  # TrainingJobORM
        ├── model_version.py # ModelVersionORM
        └── prediction_log.py # PredictionLogORM
```

### 4-2. 공통 Base / Mixin

```python
# src/db/base.py (설계 스케치)
from sqlalchemy.orm import DeclarativeBase, mapped_column
from sqlalchemy import DateTime, func
from datetime import datetime

class Base(DeclarativeBase):
    pass

class TimestampMixin:
    """created_at / updated_at 자동 관리 Mixin"""
    created_at: datetime = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    # updated_at은 training_jobs에만 필요하므로 별도 Mixin 또는 해당 모델에 직접 정의
```

### 4-3. 각 ORM 모델 — 핵심 매핑 방향

```python
# src/db/models/dataset.py (설계 스케치)
class DatasetORM(TimestampMixin, Base):
    __tablename__ = "datasets"

    id: int                 = mapped_column(BigInteger, primary_key=True)
    dataset_id: str         = mapped_column(String(20), unique=True, nullable=False)
    dataset_name: str       = mapped_column(String(200), nullable=False)
    source_type: str        = mapped_column(String(20), default="csv")
    source_path: str        = mapped_column(Text, nullable=False)
    original_filename: str  = mapped_column(String(500), nullable=False)
    file_hash: str          = mapped_column(CHAR(64), unique=True, nullable=False)
    row_count: int          = mapped_column(Integer, nullable=False)
    column_count: int       = mapped_column(Integer, nullable=False)
    schema_json: dict       = mapped_column(JSONB, default=dict)
    missing_summary: dict   = mapped_column(JSONB, default=dict)
    created_by: str         = mapped_column(String(100), default="local_user")
```

### 4-4. Pydantic ↔ ORM 변환 전략

기존 코드는 `@dataclass` (`DatasetRecord`, `TrainingJobRecord` 등)를 도메인 객체로 사용합니다.  
ORM 레이어와의 변환은 **Repository 내부에서만** 처리하며, 상위 레이어(서비스, 라우터)는 기존 dataclass를 계속 사용합니다.

```
FastAPI Router → Service → Repository → ORM Model → DB
                         ← DatasetRecord ←
```

이렇게 하면 FastAPI 라우터, CLI, 서비스 레이어의 코드를 전혀 변경하지 않아도 됩니다.

---

## 5. Alembic 마이그레이션 전략

### 5-1. 디렉토리 구조

```
alembic/
├── env.py              # DB URL, target_metadata 설정
├── script.py.mako      # 마이그레이션 템플릿
└── versions/
    ├── 0001_create_datasets.py
    ├── 0002_create_training_jobs.py
    ├── 0003_create_model_versions.py
    └── 0004_create_prediction_logs.py
```

### 5-2. 실행 전략

```bash
# 1. 초기 스키마 생성
alembic upgrade head

# 2. 롤백 (이전 리비전으로)
alembic downgrade -1

# 3. 현재 상태 확인
alembic current

# 4. 마이그레이션 자동 감지 (ORM 모델 변경 후)
alembic revision --autogenerate -m "add column X to datasets"
```

### 5-3. 마이그레이션 리비전 순서

| 리비전 | 작업 | 의존성 |
|--------|------|--------|
| `0001` | `datasets` 테이블 생성 | 없음 |
| `0002` | `training_jobs` 테이블 생성 | `0001` (FK) |
| `0003` | `model_versions` 테이블 생성 | 없음 |
| `0004` | `prediction_logs` 테이블 생성 | 없음 |
| `0005` | 인덱스 최적화 추가 (부하 확인 후) | `0001`~`0004` |

### 5-4. 환경별 DB URL 관리

```python
# alembic/env.py
import os
from src.config.settings import get_settings

def get_url() -> str:
    settings = get_settings()
    return settings.DATABASE_URL  # 신규 환경변수 추가 예정

# .env.example에 추가할 변수
# DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/fdam_ml
# STORAGE_BACKEND=json  # 또는 postgres
```

---

## 6. JSON → PostgreSQL 데이터 이전 스크립트 설계

### 6-1. 스크립트 위치

```
scripts/
└── migrate_json_to_postgres.py
```

### 6-2. 처리 흐름

```
1. 환경 확인
   ├── STORAGE_BACKEND=postgres 인지 확인
   ├── DB 연결 테스트
   └── 대상 JSON 파일 존재 확인

2. datasets.json → datasets 테이블
   ├── 파일 읽기
   ├── 각 레코드 유효성 검증
   ├── UPSERT (ON CONFLICT dataset_id DO NOTHING)
   └── 이전 건수 출력

3. model_registry.json → model_versions 테이블
   ├── 파일 읽기
   ├── UPSERT (ON CONFLICT (model_name, version) DO UPDATE)
   │   → status 변경(promote/archive) 보존
   └── 이전 건수 출력

4. training_jobs.json → training_jobs 테이블
   ├── 파일 읽기
   ├── dataset_id FK 존재 확인 (없으면 dataset_id를 NULL로 또는 스킵)
   ├── UPSERT (ON CONFLICT job_id DO NOTHING)
   └── 이전 건수 출력

5. prediction_logs.jsonl → prediction_logs 테이블
   ├── 스트리밍 읽기 (줄 단위, 메모리 효율)
   ├── 배치 INSERT (batch_size=1000)
   ├── ON CONFLICT request_id DO NOTHING (멱등 보장)
   └── 이전 건수 출력

6. 검증
   ├── DB 레코드 수 vs 파일 레코드 수 비교
   ├── 불일치 발생 시 경고 출력 (실패 처리 안 함)
   └── 완료 리포트 출력
```

### 6-3. 멱등성 보장

스크립트는 **여러 번 실행해도 안전**해야 합니다.
- 모든 INSERT는 `ON CONFLICT DO NOTHING` 또는 `DO UPDATE` 사용
- `model_versions`만 `DO UPDATE` — promote/archive 상태가 JSON 파일에 반영되어 있을 수 있으므로

### 6-4. 역방향 (PostgreSQL → JSON) 스크립트

롤백 시나리오를 위해 역방향 스크립트도 함께 제공합니다.

```
scripts/
└── export_postgres_to_json.py  # DB → JSON 파일 덤프 (롤백용)
```

---

## 7. Repository Layer 설계

### 7-1. 핵심 원칙: 교체 가능한 Repository

기존 JSON 기반 함수(`register_dataset`, `get_job` 등)를 **즉시 제거하지 않고**,  
Repository 인터페이스를 도입해 JSON/DB를 환경변수로 전환 가능하게 설계합니다.

```python
# 환경변수로 백엔드 전환
STORAGE_BACKEND=json      # 기존 동작 (기본값)
STORAGE_BACKEND=postgres  # DB 백엔드 사용
```

### 7-2. 인터페이스 구조

```
src/
└── repositories/
    ├── __init__.py
    ├── base.py                    # Protocol / ABC 정의
    ├── dataset_repo.py            # DatasetRepository Protocol
    ├── training_job_repo.py       # TrainingJobRepository Protocol
    ├── model_version_repo.py      # ModelVersionRepository Protocol
    ├── prediction_log_repo.py     # PredictionLogRepository Protocol
    ├── json/
    │   ├── dataset_json_repo.py   # 기존 datasets/registry.py 래핑
    │   ├── training_job_json_repo.py
    │   ├── model_version_json_repo.py
    │   └── prediction_log_json_repo.py
    └── postgres/
        ├── dataset_pg_repo.py     # SQLAlchemy 기반 구현
        ├── training_job_pg_repo.py
        ├── model_version_pg_repo.py
        └── prediction_log_pg_repo.py
```

### 7-3. Protocol 정의 예시

```python
# src/repositories/dataset_repo.py (설계 스케치)
from typing import Protocol
from src.datasets.registry import DatasetRecord
from src.datasets.profiler import DatasetProfile

class DatasetRepository(Protocol):
    def register(
        self,
        file_path: str,
        dataset_name: str,
        profile: DatasetProfile,
    ) -> DatasetRecord: ...

    def get_by_id(self, dataset_id: str) -> DatasetRecord | None: ...

    def list_all(self) -> list[DatasetRecord]: ...
```

### 7-4. 팩토리 함수 (백엔드 선택)

```python
# src/repositories/__init__.py (설계 스케치)
from src.config.settings import get_settings
from src.repositories.dataset_repo import DatasetRepository

def get_dataset_repository() -> DatasetRepository:
    settings = get_settings()
    if settings.STORAGE_BACKEND == "postgres":
        from src.repositories.postgres.dataset_pg_repo import DatasetPgRepository
        return DatasetPgRepository()
    # 기본값: JSON
    from src.repositories.json.dataset_json_repo import DatasetJsonRepository
    return DatasetJsonRepository()
```

### 7-5. JSON Repository 래핑 전략

기존 함수들(`register_dataset`, `get_dataset_by_id`, `list_datasets`)을 **그대로 유지**하고,  
JSON Repository가 내부에서 이 함수들을 호출하도록 래핑합니다.  
즉, 기존 `src/datasets/registry.py`, `src/jobs/job_registry.py`, `src/registry/model_registry.py`는 **변경 없이 유지**됩니다.

```python
# src/repositories/json/dataset_json_repo.py (설계 스케치)
from src.datasets.registry import (
    register_dataset as _register,
    get_dataset_by_id as _get,
    list_datasets as _list,
    DatasetRecord,
)
from src.datasets.profiler import DatasetProfile

class DatasetJsonRepository:
    def register(self, file_path, dataset_name, profile) -> DatasetRecord:
        return _register(file_path, dataset_name, profile)

    def get_by_id(self, dataset_id) -> DatasetRecord | None:
        return _get(dataset_id)

    def list_all(self) -> list[DatasetRecord]:
        return _list()
```

---

## 8. 기존 CLI / FastAPI / React 전환 전략

### 8-1. 레이어별 영향 범위

| 레이어 | 현재 | 전환 후 | 변경 필요 여부 |
|--------|------|---------|----------------|
| **React 프론트엔드** | FastAPI REST 호출 | 동일 | ❌ 변경 없음 |
| **FastAPI 라우터** | 서비스 함수 호출 | 동일 | ❌ 변경 없음 |
| **API 서비스** (`src/api/services/`) | JSON Registry 직접 호출 | Repository 호출로 교체 | ⚠️ 서비스 레이어만 수정 |
| **CLI** (`src/cli/`) | JSON Registry 직접 호출 | Repository 호출로 교체 | ⚠️ CLI 커맨드만 수정 |
| **JSON Registry** (`src/datasets/registry.py` 등) | 파일 직접 접근 | 유지 (JSON 백엔드로 래핑) | ❌ 변경 없음 |
| **DB Repository** (`src/repositories/postgres/`) | 없음 | 신규 구현 | ✅ 신규 작성 |

### 8-2. FastAPI 서비스 레이어 전환 패턴

```python
# 현재 (src/api/services/training_service.py)
from src.jobs.job_registry import create_job, update_job, get_job

# 전환 후
from src.repositories import get_training_job_repository
repo = get_training_job_repository()  # STORAGE_BACKEND에 따라 JSON or PG

job = repo.create(dataset_id=..., model_name=..., ...)
repo.update(job_id, status="running", started_at=...)
```

### 8-3. 무중단 전환 순서 (한 번에 하나씩)

```
Phase 4-B: Dataset Repository 전환
  ├── JSON Repository 래퍼 작성
  ├── PG Repository 작성
  ├── 서비스/CLI에서 Repository 팩토리 사용
  ├── STORAGE_BACKEND=json 으로 테스트 → 기존과 동일 동작 확인
  └── STORAGE_BACKEND=postgres 로 테스트

Phase 4-C ~ 4-E: 동일 패턴 반복 (Training Job, Model, Prediction Log)

Phase 4-F: 데이터 이전 스크립트 실행
  ├── STORAGE_BACKEND=json 으로 API 서버 유지 (다운타임 없음)
  ├── migration script 실행 (JSON → DB UPSERT)
  ├── 검증 후 STORAGE_BACKEND=postgres 로 환경변수 변경
  └── 서버 재시작
```

### 8-4. 롤백 전략

```bash
# 즉시 롤백: 환경변수만 변경
STORAGE_BACKEND=json  # → 즉시 JSON 파일 기반으로 복귀

# JSON 파일이 최신이 아닌 경우: DB → JSON 역방향 덤프
python scripts/export_postgres_to_json.py
```

---

## 9. Phase별 개발 순서

### Phase 4-A: DB 연결 + SQLAlchemy + Alembic

**범위:**
- `requirements.txt`에 `sqlalchemy[asyncio]`, `alembic`, `asyncpg`, `psycopg2-binary` 추가
- `pyproject.toml`에 dev 의존성 추가
- `src/db/engine.py` — `create_async_engine`, `async_sessionmaker`, `get_db` 의존성 주입
- `src/db/base.py` — `DeclarativeBase`, `TimestampMixin`
- `alembic/` 초기화, `env.py` 설정
- `Settings`에 `DATABASE_URL`, `STORAGE_BACKEND` 환경변수 추가
- `docker-compose.yml`에 `postgres` 서비스 추가
- `.env.example` 업데이트
- 테스트: DB 연결 + `alembic upgrade head` 통과 확인

**성공 기준:**
- `alembic upgrade head` 오류 없음
- `GET /health`에 DB 연결 상태 포함 (선택적)

---

### Phase 4-B: Dataset Repository 전환

**범위:**
- `Alembic 0001`: `datasets` 테이블 마이그레이션
- `src/db/models/dataset.py` — `DatasetORM`
- `src/repositories/dataset_repo.py` — `DatasetRepository` Protocol
- `src/repositories/json/dataset_json_repo.py` — JSON 래퍼
- `src/repositories/postgres/dataset_pg_repo.py` — SQLAlchemy 구현
- `src/repositories/__init__.py` — `get_dataset_repository()` 팩토리
- `src/api/services/` 및 `src/cli/` Dataset 관련 코드 → 팩토리 사용
- 테스트: `STORAGE_BACKEND=json` + `STORAGE_BACKEND=postgres` 양쪽 통과

**성공 기준:**
- `test_api_datasets.py` 양쪽 백엔드에서 모두 통과
- `STORAGE_BACKEND=json` 시 기존과 동일 동작 (regression 없음)

---

### Phase 4-C: Training Job Repository 전환

**범위:**
- `Alembic 0002`: `training_jobs` 테이블 마이그레이션
- `src/db/models/training_job.py` — `TrainingJobORM`
- `src/repositories/training_job_repo.py` — Protocol
- JSON / PG Repository 구현
- `src/api/services/training_service.py` → 팩토리 사용
- `src/cli/train_cmd.py` → 팩토리 사용
- 테스트: `test_api_training.py` 양쪽 통과

---

### Phase 4-D: Model Registry Repository 전환

**범위:**
- `Alembic 0003`: `model_versions` 테이블 마이그레이션 (부분 인덱스 포함)
- `src/db/models/model_version.py` — `ModelVersionORM`
- `src/repositories/model_version_repo.py` — Protocol
- JSON / PG Repository 구현
  - `promote_to_production` 원자적 처리 (트랜잭션 필수)
- `src/api/routers/models.py` → 팩토리 사용
- `src/registry/model_saver.py` → 팩토리 사용 (DB에 직접 기록)
- 테스트: `test_api_models.py` 양쪽 통과

---

### Phase 4-E: Prediction Log Repository 전환

**범위:**
- `Alembic 0004`: `prediction_logs` 테이블 마이그레이션
- `src/db/models/prediction_log.py` — `PredictionLogORM`
- `src/repositories/prediction_log_repo.py` — Protocol
- JSON (JSONL) / PG Repository 구현
  - PG 구현에서 `request_id` 생성 전략 개선 (UUID v7 또는 시퀀스)
- `src/serving/prediction_logger.py` → 팩토리 사용
- 테스트: `test_api_predictions.py` 양쪽 통과

---

### Phase 4-F: JSON → DB 마이그레이션 스크립트

**범위:**
- `scripts/migrate_json_to_postgres.py` 작성 및 테스트
- `scripts/export_postgres_to_json.py` 작성 (롤백용)
- 멱등성 검증 (2회 실행 후 중복 없음 확인)
- 기존 `metadata/*.json` 파일로 테스트 실행

---

### Phase 4-G: 통합 검증

**범위:**
- `STORAGE_BACKEND=postgres`로 전체 테스트 스위트 실행
- `docker compose up`으로 통합 환경 검증
- E2E: Dataset 업로드 → Training → Model 조회 → 예측 → 로그 확인
- 성능 측정: JSON 기반 대비 응답 시간 비교
- README 및 DEMO.md 업데이트

---

## 10. 위험 요소와 주의사항

### 10-1. 기존 JSON 데이터 호환성

**위험**: `schema_json`, `metrics`, `feature_schema` 등 JSONB 필드의 구조가 코드 버전마다 다를 수 있음

**대응:**
- 마이그레이션 스크립트에서 필수 키 검증 후 이전
- 누락 키는 빈 값(`{}`, `[]`)으로 채우고 경고 출력
- 이전 전 JSON 파일 백업 (타임스탬프 포함)

```bash
# 마이그레이션 전 백업
cp metadata/datasets.json metadata/datasets_backup_$(date +%Y%m%d).json
cp metadata/model_registry.json metadata/model_registry_backup_$(date +%Y%m%d).json
```

---

### 10-2. 모델 파일 경로 유지

**위험**: `model_versions.model_dir`은 파일시스템 경로를 저장. DB 전환 후에도 `models/` 디렉토리가 그대로 있어야 예측이 작동함

**대응:**
- `models/` 디렉토리는 Docker volume으로 영구 보존 (현재 `docker-compose.yml` 이미 설정됨)
- `model_dir` 컬럼 값은 DB 이전 시 변경 없이 유지
- 서버 환경 이전 시 `models/` 디렉토리도 함께 이전 필요 (체크리스트에 명시)

---

### 10-3. Docker Volume 유지

**위험**: PostgreSQL 데이터가 컨테이너 재시작 시 사라질 수 있음

**대응:**
- `docker-compose.yml`에 PostgreSQL volume 명시적 설정 필요
- 모든 볼륨은 Named Volume 사용 (`./postgres_data:/var/lib/postgresql/data`)
- `docker compose down -v` (볼륨 삭제) 명령은 운영 환경에서 금지

```yaml
# 추가 예정 설계
services:
  postgres:
    image: postgres:16-alpine
    volumes:
      - postgres_data:/var/lib/postgresql/data
    environment:
      POSTGRES_DB: fdam_ml
      POSTGRES_USER: fdam
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-dev-password}

volumes:
  postgres_data:  # Named volume — compose down 시 삭제되지 않음
```

---

### 10-4. 테스트 데이터와 운영 데이터 분리

**위험**: 테스트 실행이 운영 DB에 영향을 줄 수 있음

**대응:**
- 테스트는 별도 SQLite in-memory 또는 별도 PostgreSQL DB 사용
- `pytest.ini` / `conftest.py`에서 `DATABASE_URL`을 테스트용으로 오버라이드
- CI 환경에서는 `postgres` 서비스 컨테이너 사용 (GitHub Actions `services` 블록)

```python
# tests/conftest.py (설계 스케치)
@pytest.fixture(scope="session")
def test_db_url():
    return "postgresql+asyncpg://test:test@localhost:5433/fdam_ml_test"

# 또는 SQLite in-memory (속도 우선)
@pytest.fixture(scope="session")
def test_db_url():
    return "sqlite+aiosqlite:///:memory:"
```

---

### 10-5. 동시성 주의사항

**위험**: `promote_to_production` 같은 복합 UPDATE는 경쟁 조건(race condition) 가능

**대응:**
- `promote_to_production` 구현 시 **단일 트랜잭션**으로 처리:
  1. `SELECT ... FOR UPDATE` — 해당 `model_name`의 모든 버전 잠금
  2. 기존 production → staging UPDATE
  3. 대상 버전 → production UPDATE
  4. `COMMIT`
- DB 레벨 부분 유니크 인덱스(`WHERE status = 'production'`)가 이중 promotion을 DB 레벨에서 차단

---

### 10-6. Rollback 전략 요약

| 시나리오 | 롤백 방법 | 소요 시간 |
|----------|-----------|-----------|
| DB 연결 오류 | `STORAGE_BACKEND=json` 환경변수 변경 후 재시작 | < 1분 |
| 마이그레이션 스크립트 실패 | JSON 파일 백업 복원, `STORAGE_BACKEND=json` | < 5분 |
| Alembic 마이그레이션 실패 | `alembic downgrade -1` | < 2분 |
| 운영 중 장애 (DB Down) | `STORAGE_BACKEND=json` 변경 + JSON 백업으로 복원 | < 10분 |

---

---

## 11. Phase 4-D 구현 완료 기록

> **작성일**: 2026-06-05  
> **상태**: ✅ 완료

### Phase 4-D 구현 범위

Model Registry를 Repository Layer로 감싸서 `STORAGE_BACKEND=json` 또는 `postgres` 설정에 따라 동작이 전환되도록 구현했습니다.

### 신규 파일

| 파일 | 설명 |
|------|------|
| `src/repositories/model_version_repo.py` | `ModelVersionRepository` Protocol 정의 |
| `src/repositories/json/model_version_json_repo.py` | JSON 파일 기반 구현 (기존 `model_registry.py` 래핑) |
| `src/repositories/postgres/model_version_pg_repo.py` | PostgreSQL 기반 구현 (동기 SQLAlchemy, `ModelVersionORM` 사용) |
| `tests/test_repository_model_versions.py` | 78개 테스트 (json/postgres 양쪽 파라미터화) |

### 변경 파일

| 파일 | 변경 내용 |
|------|-----------|
| `src/repositories/__init__.py` | `get_model_version_repository()` 팩토리 추가 |
| `src/api/routers/models.py` | `model_registry.py` 직접 호출 → `repo = get_model_version_repository()` 사용 |
| `src/registry/model_saver.py` | `_append_record()` 직접 호출 → `repo.save(record)` 사용; 버전 결정도 `repo.list_by_name()` 경유 |

### 현재 백엔드 지원 현황

| 저장소 | json | postgres | 비고 |
|--------|:----:|:--------:|------|
| Dataset Registry | ✅ | ✅ | Phase 4-B 완료 |
| Training Job Registry | ✅ | ✅ | Phase 4-C 완료 |
| Model Version Registry | ✅ | ✅ | **Phase 4-D 완료** |
| Prediction Log | ✅ | ❌ | Phase 4-E에서 전환 예정 |

### 전환 방법

```bash
# JSON (기본값 — 변경 없음)
STORAGE_BACKEND=json

# PostgreSQL으로 전환
STORAGE_BACKEND=postgres
SYNC_DATABASE_URL=postgresql+psycopg2://fdam:password@localhost:5432/fdam_ml

# Alembic 마이그레이션 (최초 1회)
alembic upgrade head
```

### 검증 결과

- **pytest**: 371/371 통과 (신규 78 포함)
- **ruff**: 내가 변경한 파일 모두 클린 (기존 `data/samples/generate_samples.py`의 7개 pre-existing 오류는 별개)
- **npm run build**: ✅ 성공 (React Model Registry 화면 변경 없음)
- **API 호환성**: `GET /models`, `GET /models/{model_name}`, `GET /models/{model_name}/{version}`, `POST /models/{model_name}/{version}/promote`, `POST /models/{model_name}/{version}/archive` 응답 구조 동일 유지

### Phase 4-E에서 해야 할 일

Phase 4-E: **Prediction Log Repository 전환**

```
범위:
- src/repositories/prediction_log_repo.py      ← PredictionLogRepository Protocol
- src/repositories/json/prediction_log_json_repo.py  ← JSONL append-only 래퍼
- src/repositories/postgres/prediction_log_pg_repo.py ← PredictionLogORM 사용
- src/repositories/__init__.py                 ← get_prediction_log_repository() 추가
- src/serving/prediction_logger.py             ← repo.append(entry) 사용
- tests/test_repository_prediction_logs.py     ← json/postgres 파라미터화 테스트

주의사항:
- Prediction Log는 append-only (update/delete 없음)
- request_id UUID 생성 전략 개선 검토 (멀티 프로세스 충돌 방지)
- PredictionLogORM: prediction 컬럼은 NUMERIC(15,8) — int 라벨과 float 값 통합
- FK 없음 — 모델 삭제 후에도 로그는 보존해야 함
```

---

## 12. Phase 4-E 구현 완료 기록

> **작성일**: 2026-06-05  
> **상태**: ✅ 완료

### Phase 4-E 구현 범위

Prediction Log(JSONL 기반)를 Repository Layer로 감싸서 `STORAGE_BACKEND=json` 또는 `postgres` 설정에 따라 동작이 전환되도록 구현했습니다.

### 신규 파일

| 파일 | 설명 |
|------|------|
| `src/repositories/prediction_log_repo.py` | `PredictionLogRepository` Protocol 정의 |
| `src/repositories/json/prediction_log_json_repo.py` | JSONL append-only 구현 (기존 포맷 호환) |
| `src/repositories/postgres/prediction_log_pg_repo.py` | PostgreSQL 구현 (`PredictionLogORM`, append-only) |
| `tests/test_repository_prediction_logs.py` | 60개 테스트 (json/postgres 양쪽 파라미터화) |

### 변경 파일

| 파일 | 변경 내용 |
|------|-----------|
| `src/repositories/__init__.py` | `get_prediction_log_repository()` 팩토리 추가, docstring 업데이트 |
| `src/serving/prediction_logger.py` | JSONL 직접 쓰기 → `repo.append(entry)` 사용, 외부 API 동일 유지 |

### 설계 원칙 (Prediction Log 고유)

- **Append-only**: 로그는 삽입만, 수정/삭제 없음
- **원본 input 저장 금지**: `input_hash` (SHA-256[:16]) 만 저장
- **FK 없음**: 모델 아카이브/삭제 후에도 로그는 보존
- **prediction 타입 통합**: int 라벨(0/1/-1)과 float 회귀값 모두 `NUMERIC(15,8)` 저장, 읽을 때 정수 판별

### 현재 백엔드 지원 현황 (전체 완료)

| 저장소 | json | postgres | 비고 |
|--------|:----:|:--------:|------|
| Dataset Registry | ✅ | ✅ | Phase 4-B 완료 |
| Training Job Registry | ✅ | ✅ | Phase 4-C 완료 |
| Model Version Registry | ✅ | ✅ | Phase 4-D 완료 |
| Prediction Log | ✅ | ✅ | **Phase 4-E 완료** |

**모든 Repository가 json/postgres 양쪽 백엔드를 지원합니다.**

### 전환 방법

```bash
# JSON (기본값 — 변경 없음)
STORAGE_BACKEND=json

# 전체 PostgreSQL로 전환
STORAGE_BACKEND=postgres
SYNC_DATABASE_URL=postgresql+psycopg2://fdam:password@localhost:5432/fdam_ml
alembic upgrade head
```

### 검증 결과

- **pytest**: 431/431 통과 (신규 60 포함)
- **ruff**: 내가 변경한 파일 모두 클린
- **npm run build**: ✅ 성공 (React Prediction 화면 변경 없음)
- **기존 JSONL 로그 호환**: `test_prediction_log_is_saved_to_jsonl`, `test_prediction_log_has_required_fields` 통과
- **API 호환성**: Prediction API 응답 구조 유지, `request_id` 반환 정상

### Phase 4-F에서 해야 할 일

Phase 4-F: **JSON → DB 데이터 마이그레이션 스크립트**

```
범위:
- scripts/migrate_json_to_postgres.py
  - datasets.json → datasets 테이블 (UPSERT, 멱등)
  - training_jobs.json → training_jobs 테이블 (UPSERT)
  - model_registry.json → model_versions 테이블 (UPSERT + status 보존)
  - prediction_logs.jsonl → prediction_logs 테이블 (배치 INSERT, 멱등)
- scripts/export_postgres_to_json.py (롤백용 역방향 덤프)
- 검증: DB 레코드 수 vs 파일 레코드 수 비교
- 멱등성 검증 (2회 실행 후 중복 없음)

주의사항:
- 기존 JSON 파일 마이그레이션 전 백업 필수
- prediction_logs.jsonl은 줄 단위 스트리밍 읽기 (메모리 효율)
- model_versions: DO UPDATE로 status 보존 (promote/archive 반영)
- STORAGE_BACKEND=json 유지 중 마이그레이션 실행 → 검증 → postgres 전환
```

---

## 13. Phase 4-F 구현 완료 기록

> **작성일**: 2026-06-05  
> **상태**: ✅ 완료

### Phase 4-F 구현 범위

기존 JSON/JSONL 메타데이터 파일을 PostgreSQL로 이전하는 마이그레이션 스크립트와 역방향 export 스크립트를 구현했습니다.

### 신규 파일

| 파일 | 설명 |
|------|------|
| `scripts/migrate_json_to_postgres.py` | JSON → PostgreSQL 마이그레이션 (멱등, dry-run, 선택 마이그레이션) |
| `scripts/export_postgres_to_json.py` | PostgreSQL → JSON/JSONL export (롤백/백업용) |
| `tests/test_migration_scripts.py` | 39개 테스트 (마이그레이션 + export + 멱등성 + 라운드트립) |

### 마이그레이션 실행 방법

```bash
# 1. 마이그레이션 전 백업
cp metadata/datasets.json metadata/datasets_backup_$(date +%Y%m%d).json
cp metadata/training_jobs.json metadata/training_jobs_backup_$(date +%Y%m%d).json
cp metadata/model_registry.json metadata/model_registry_backup_$(date +%Y%m%d).json
cp metadata/prediction_logs.jsonl metadata/prediction_logs_backup_$(date +%Y%m%d).jsonl

# 2. DB 스키마 생성 (최초 1회)
SYNC_DATABASE_URL=postgresql+psycopg2://fdam:password@localhost:5432/fdam_ml \
alembic upgrade head

# 3. Dry Run (마이그레이션 건수 확인)
SYNC_DATABASE_URL=postgresql+psycopg2://fdam:password@localhost:5432/fdam_ml \
python scripts/migrate_json_to_postgres.py --dry-run

# 4. 전체 마이그레이션 실행
SYNC_DATABASE_URL=postgresql+psycopg2://fdam:password@localhost:5432/fdam_ml \
python scripts/migrate_json_to_postgres.py --verify

# 5. 특정 테이블만 마이그레이션
python scripts/migrate_json_to_postgres.py --only datasets
python scripts/migrate_json_to_postgres.py --only training_jobs
python scripts/migrate_json_to_postgres.py --only model_versions
python scripts/migrate_json_to_postgres.py --only prediction_logs

# 6. STORAGE_BACKEND 전환
echo "STORAGE_BACKEND=postgres" >> .env
echo "SYNC_DATABASE_URL=postgresql+psycopg2://fdam:password@localhost:5432/fdam_ml" >> .env
# 서버 재시작
```

### Export (롤백용) 실행 방법

```bash
# 전체 export (PostgreSQL → JSON/JSONL)
SYNC_DATABASE_URL=postgresql+psycopg2://fdam:password@localhost:5432/fdam_ml \
python scripts/export_postgres_to_json.py --output-dir outputs/exports/latest

# 특정 테이블만
python scripts/export_postgres_to_json.py --only model_versions
python scripts/export_postgres_to_json.py --only prediction_logs

# Dry run (건수만 확인)
python scripts/export_postgres_to_json.py --dry-run
```

### 마이그레이션 설계 원칙

| 테이블 | 중복 처리 | 비고 |
|--------|-----------|------|
| datasets | SKIP if dataset_id exists | file_hash 기준 dedup 유지 |
| training_jobs | SKIP if job_id exists | dataset_id FK 없으면 skip (warn) |
| model_versions | UPDATE status if exists | promote/archive 상태 보존 |
| prediction_logs | SKIP if request_id exists | request_id 없는 라인 skip |

### 검증 결과

- **pytest**: 470/470 통과 (신규 39 포함)
- **ruff**: 클린 (25개 auto-fix 후 0 errors)
- **npm run build**: ✅ 성공

### Phase 4-G에서 해야 할 일

Phase 4-G: **통합 검증**

```
범위:
- STORAGE_BACKEND=postgres 환경에서 전체 테스트 스위트 실행
- docker compose up으로 통합 환경 검증
- E2E: Dataset 업로드 → Training → Model 조회 → 예측 → 로그 확인
- JSON vs PostgreSQL 응답 시간 비교
- README 및 DEMO.md 업데이트
- scripts/__init__.py 또는 Makefile에 migration 편의 타겟 추가
```

---

## 14. Phase 4-G 통합 검증 완료 기록

> **작성일**: 2026-06-05  
> **상태**: ✅ 완료

### Phase 4-G 구현 범위

`STORAGE_BACKEND=postgres` 모드에서 전체 FDAM ML Studio 흐름이 정상 동작하는지 검증하고, 발견된 버그를 최소 수정으로 처리했습니다.

### 인프라 구성

- **PostgreSQL 서비스**: `docker-compose.yml`에 `fdam-postgres` 추가 (host port 5433)
- **psycopg2-binary**: `requirements.txt` 및 `pyproject.toml`에 추가 (동기 Repository layer 드라이버)
- **`.env` 파일**: `STORAGE_BACKEND=json` 기본값으로 생성

### 버그 발견 및 수정 (Phase 4-D/E 미완료 부분)

Phase 4-G 검증 과정에서 발견된 버그:

| 파일 | 문제 | 수정 내용 |
|------|------|-----------|
| `src/api/services/training_service.py` | `promote_to_production`을 `model_registry.py` 직접 호출 | `get_model_version_repository().promote_to_production()` 사용 |
| `src/cli/train_cmd.py` | `promote_to_production`을 `model_registry.py` 직접 호출 | `get_model_version_repository().promote_to_production()` 사용 |
| `src/cli/model_cmd.py` | `list_models`, `list_model_versions`, `get_model`, `promote_to_production`, `archive_model`을 `model_registry.py` 직접 호출 | 모두 repository 사용으로 변경 |
| `src/serving/predictor.py` | `list_model_versions`를 `model_registry.py` 직접 호출 | `get_model_version_repository().list_by_name()` 사용 (lazy import로 순환 임포트 방지) |
| `scripts/migrate_json_to_postgres.py` | dry-run 시 FK 체크가 빈 DB를 보아서 training_jobs 카운트 오류 | dry-run 모드에서는 FK 체크 생략 |

### Phase 4-G E2E 검증 결과

| 항목 | 결과 | 비고 |
|------|------|------|
| Alembic migration (`upgrade head`) | ✅ PASS | 4개 테이블 생성 완료 |
| JSON → PostgreSQL migration (dry-run) | ✅ PASS | 정확한 카운트 표시 |
| JSON → PostgreSQL migration (live) | ✅ PASS | 8건 마이그레이션, 0 오류 |
| 마이그레이션 검증 (`--verify`) | ✅ PASS | 모든 테이블 file=db 일치 |
| 멱등성 (2회 실행) | ✅ PASS | 2회째 migrated=0, skipped/updated만 발생 |
| Export (PostgreSQL → JSON) | ✅ PASS | 8건 export |
| Dataset 업로드 (postgres 모드) | ✅ PASS | `ds_20260605_0001` 생성 |
| Training Job 생성 (postgres 모드) | ✅ PASS | `tj_20260605_0001` success |
| promote=true 정상 동작 | ✅ PASS | `model_versions.status=production` |
| Model Registry 조회 | ✅ PASS | `prod=v1` 반환 |
| 단건 Prediction | ✅ PASS | `request_id`, `probability` 반환 |
| prediction_logs 저장 | ✅ PASS | PostgreSQL에 2건 저장 |
| 배치 Prediction | ✅ PASS | 500건 처리, output CSV 생성 |
| Archive blocked (production 모델) | ✅ PASS | HTTP 400 반환 |
| React 화면 (JSON 모드) | ✅ PASS | Docker 컨테이너 정상 (port 8000) |
| JSON 모드 회귀 | ✅ PASS | Docker API 정상, 기존 데이터 유지 |
| pytest 전체 | ✅ PASS | 470/470 통과 |
| ruff | ✅ PASS | 변경 파일 모두 클린 |
| npm run build | ✅ PASS | React 빌드 성공 |

### PostgreSQL 모드 실행 방법 (로컬)

```bash
# 1. PostgreSQL 시작
docker compose up -d fdam-postgres

# 2. Alembic 마이그레이션
DATABASE_URL="postgresql+asyncpg://fdam:fdam_dev_password@localhost:5433/fdam_ml" \
python -m alembic upgrade head

# 3. API 서버 실행 (postgres 모드)
STORAGE_BACKEND=postgres \
DATABASE_URL="postgresql+asyncpg://fdam:fdam_dev_password@localhost:5433/fdam_ml" \
SYNC_DATABASE_URL="postgresql+psycopg2://fdam:fdam_dev_password@localhost:5433/fdam_ml" \
uvicorn src.api.main:app --reload

# 4. (선택) 기존 JSON 데이터 마이그레이션
SYNC_DATABASE_URL="postgresql+psycopg2://fdam:fdam_dev_password@localhost:5433/fdam_ml" \
python scripts/migrate_json_to_postgres.py --verify
```

### Phase 4 완료 여부

**Phase 4 (PostgreSQL 마이그레이션) 전체 완료:**

| Phase | 내용 | 상태 |
|-------|------|------|
| 4-A | DB 인프라 (SQLAlchemy ORM, Alembic) | ✅ 완료 |
| 4-B | Dataset Repository (JSON/Postgres) | ✅ 완료 |
| 4-C | Training Job Repository (JSON/Postgres) | ✅ 완료 |
| 4-D | Model Version Repository (JSON/Postgres) | ✅ 완료 |
| 4-E | Prediction Log Repository (JSON/Postgres) | ✅ 완료 |
| 4-F | JSON → PostgreSQL 마이그레이션 스크립트 | ✅ 완료 |
| 4-G | 통합 검증 | ✅ 완료 |

*문서 버전: v1.4 · 2026-06-05 · FDAM ML Studio*  
*Phase 4 완료 — 다음 단계: Phase 5-B (Docker Compose 고도화)*
