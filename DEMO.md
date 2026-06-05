# FDAM ML Studio — 사내 시연 가이드

> **대상**: FDAM 개발팀 / 데이터 엔지니어링팀 내부 시연  
> **기준 버전**: Phase 5-B (2026-06-05)

---

## 1. FDAM ML Studio란?

**FDAM ML Studio**는 FDAM 내부 개발자와 데이터 엔지니어가 별도 ML 인프라 없이
CSV 데이터셋을 올리고 → 모델을 학습하고 → 예측을 서빙할 수 있는 **사내 ML 플랫폼**입니다.

### 핵심 가치

| 항목 | 내용 |
|------|------|
| **빠른 실험** | CSV 업로드만으로 분류·회귀·이상 감지 모델 즉시 학습 |
| **후보 비교** | LightGBM, XGBoost, CatBoost, Logistic Regression 등 자동 비교 |
| **모델 버전 관리** | 학습 이력, 지표, 버전 자동 기록. production 승격 원클릭 |
| **즉시 예측** | 학습 완료 즉시 REST API / Web UI에서 단건·배치 예측 가능 |
| **브라우저 UI** | 코드 없이 모든 흐름을 웹 화면에서 완결 |

### 지원 Task

| Task | 설명 | 지원 모델 |
|------|------|-----------|
| **분류 (Classification)** | 이진/다중 분류 | Logistic Regression, Random Forest, LightGBM, XGBoost, CatBoost |
| **회귀 (Regression)** | 수치 예측 | Linear Regression, Random Forest, LightGBM, XGBoost, CatBoost |
| **이상 감지 (Anomaly Detection)** | 비정상 탐지 | Isolation Forest, Local Outlier Factor |

---

## 2. 현재 MVP에서 가능한 기능

### Backend API (FastAPI)

| 기능 | 엔드포인트 |
|------|-----------|
| 서버 상태 확인 | `GET /health` |
| **Dataset** 업로드 / 목록 / 상세 / 미리보기 | `POST /datasets/upload`, `GET /datasets`, `GET /datasets/{id}`, `GET /datasets/{id}/preview` |
| **Training Job** 생성 / 목록 / 상세 | `POST /training/jobs`, `GET /training/jobs`, `GET /training/jobs/{id}` |
| **Model Registry** 목록 / 버전 / 상세 / 승격 / 보관 | `GET /models`, `GET /models/{name}`, `POST /models/{name}/{ver}/promote`, `POST /models/{name}/{ver}/archive` |
| **예측** 단건 JSON / 배치 CSV | `POST /predict/{model_name}`, `POST /predict/{model_name}/batch` |
| Swagger UI | `GET /docs` |

### Frontend UI (React)

| 화면 | 기능 |
|------|------|
| **Dashboard** | 서버 상태, 통계 카드, 최근 Job·모델 요약 |
| **Datasets** | CSV 업로드, 데이터셋 목록, 컬럼 스키마 상세, 미리보기 |
| **Training** | 학습 Job 생성 폼, Job 목록, 상세 지표 모달 |
| **Models** | 모델 카드, 버전 목록, production 승격 / 보관 |
| **Predictions** | 단건 JSON 예측, 배치 CSV 예측, 결과 테이블 |
| **Settings** | API URL / API Key 설정, 연결 테스트 |

### CLI

```bash
python -m src.cli.main train --help
python -m src.cli.main predict --help
python -m src.cli.main predict-batch --help
python -m src.cli.main list-models
python -m src.cli.main promote-model <name> <version>
```

---

## 3. Docker Compose 실행 방법

### 사전 요구사항

- Docker Desktop (macOS/Windows) 또는 Colima + Docker CLI
- Git

### 실행 (3단계)

```bash
# 1. 저장소 클론 (이미 있으면 생략)
git clone <repo-url>
cd FDAM_ML_Studio

# 2. 이미지 빌드 + 전체 실행 (처음에는 2~3분 소요)
make up
# 또는
docker compose up -d

# 3. 서비스 정상 기동 확인
make status
# 또는
docker compose ps
```

> **처음 빌드 시 소요 시간**: LightGBM, XGBoost, CatBoost 등 ML 라이브러리 설치로 인해 약 3~5분 소요됩니다.  
> 이후 재실행(`make up`)은 캐시 덕분에 30초 내외입니다.

### 종료

```bash
make down
# 또는
docker compose down
```

### 유용한 명령어

```bash
make logs     # 실시간 로그 확인 (Ctrl-C로 종료)
make status   # 컨테이너 상태 확인
make build    # 이미지 재빌드 (코드 변경 시)
make clean    # 컨테이너 + 이미지 완전 제거
```

---

## 4. 접속 URL

| 서비스 | URL | 설명 |
|--------|-----|------|
| **Backend API** | http://localhost:8000 | FastAPI 서버 |
| **Swagger UI** | http://localhost:8000/docs | 전체 API 문서 + 인터랙티브 테스트 |
| **ReDoc** | http://localhost:8000/redoc | 읽기 전용 API 문서 |
| **Frontend** | http://localhost:5173 | React 관리 UI |
| **Health Check** | http://localhost:8000/health | 서버 상태 (인증 불필요) |

---

## 5. 시연 순서

> 전체 흐름: **설정 확인 → 데이터 업로드 → 학습 → 모델 승격 → 예측**

---

### Step 0. 서버 기동 확인

```bash
# 터미널에서 실행
make up
make status
```

예상 출력:
```
NAME               STATUS          PORTS
fdam-ml-api        Up (healthy)    0.0.0.0:8000->8000/tcp
fdam-ml-frontend   Up (healthy)    0.0.0.0:5173->80/tcp
```

`(healthy)` 표시 확인 후 브라우저로 이동합니다.

---

### Step 1. Settings에서 API 연결 확인

1. 브라우저에서 **http://localhost:5173/settings** 접속
2. **API Base URL** 확인: `http://localhost:8000`
3. **🔗 연결 테스트** 버튼 클릭
4. "✅ 서버 연결 성공" 메시지 확인
5. (API 인증 사용 시) API Key 입력 후 저장

> 인증 없이 시연하는 경우 API Key 란은 비워도 됩니다.

---

### Step 2. Dataset 업로드

1. **http://localhost:5173/datasets** 접속
2. **"＋ 새 데이터셋 업로드"** 버튼 클릭
3. 파일 선택: `data/samples/sample_classification.csv`
4. 정보 입력:
   - **데이터셋 이름**: `sales_classification`
   - **작업 유형**: `분류 (Classification)`
   - **타겟 컬럼**: `sales_drop_next_month`
5. **업로드** 버튼 클릭
6. 목록에서 업로드된 데이터셋 카드 확인
7. 카드 클릭 → **상세 모달**에서 컬럼 스키마(이름/타입/결측률) 확인
8. **미리보기 탭**에서 상위 10행 테이블 확인

**curl로 확인하고 싶다면:**
```bash
curl http://localhost:8000/datasets
```

---

### Step 3. Training Job 생성

1. **http://localhost:5173/training** 접속
2. **"새 학습 Job 생성"** 카드에서 옵션 설정:

   | 항목 | 값 |
   |------|-----|
   | 데이터셋 | `sales_classification` (Step 2에서 업로드한 것) |
   | 모델 이름 | `sales_drop_predictor` |
   | 작업 유형 | `분류 (Classification)` |
   | 타겟 컬럼 | `sales_drop_next_month` |
   | 모델 선택 | `auto` (자동 후보 탐색) |
   | 평가 지표 | `f1` |
   | Promote | **ON** (학습 후 즉시 production 지정) |

3. **▶ 학습 시작** 클릭
4. 로딩 스피너 확인 (학습 진행 중)
5. 학습 완료 후 **결과 카드** 표시:
   - 선택된 최적 모델 (예: `lightgbm`)
   - F1 / Accuracy / Precision / Recall 지표
   - 🚀 production 승격 여부
6. **"최근 학습 Job"** 목록에서 `success` 배지 확인
7. Job 행 클릭 → **상세 모달**에서 전체 지표 확인

> `auto` 선택 시 5개 후보 모델(Logistic Regression, Random Forest, LightGBM, XGBoost, CatBoost)을 자동으로 학습하고 성능을 비교합니다.  
> 시연 시간이 부족하면 특정 모델(예: `logistic_regression`)을 직접 선택하면 약 5초 내로 완료됩니다.

---

### Step 4. Model Registry에서 production 확인

1. **http://localhost:5173/models** 접속
2. 상단 요약 카드 확인: **전체 모델 수 / Production 수**
3. `sales_drop_predictor` 카드에 녹색 점(●) 표시 확인 → production 버전 있음
4. 카드 클릭 → **버전 목록 모달** 열림
   - `v1` 행에 `production` 배지 확인
   - 알고리즘, 주요 지표 표시 확인
5. 버전 행 클릭 → **상세 모달**
   - 성능 지표 전체 표시
   - 특성 목록 (수치형 / 범주형 구분)

---

### Step 5. Prediction 단건 예측

1. **http://localhost:5173/predictions** 접속
2. **모델 선택**: `sales_drop_predictor` (★ = production 있음)
3. **버전**: "production 자동 사용" 유지
4. **🔮 단건 예측** 탭 선택
5. **예시 JSON** 버튼 클릭 → 입력 예시 자동 완성
6. 값을 적절히 수정하거나 그대로 사용:
   ```json
   {
     "store_id": "S0001",
     "sales_30d": 54570756,
     "sales_60d": 67094071,
     "qscv_score": 82.35,
     "cs_count": 8,
     "delivery_ratio": 0.858,
     "region": "서울",
     "store_type": "직영"
   }
   ```
7. **▶ 예측 실행** 클릭
8. 결과 카드 확인:
   - **예측값** (0 = 정상, 1 = 매출 하락 예상)
   - **양성 확률** (%)
   - **Latency** (ms)
   - **Request ID**

**curl로도 확인 가능:**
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
    "caller": "demo"
  }'
```

---

### Step 6. Prediction 배치 예측

1. **http://localhost:5173/predictions** 접속 (Step 5에서 이어서)
2. **📊 배치 예측** 탭 클릭
3. `data/samples/sample_classification.csv` 파일 업로드 (드래그 & 드롭 또는 클릭)
4. **결과 CSV 저장** 토글 ON
5. **▶ 배치 예측 실행** 클릭
6. 결과 확인:
   - **처리된 행 수** (500건)
   - **결과 CSV 저장 경로** (outputs/predictions/)
   - **결과 미리보기 테이블** (상위 5행, 예측 컬럼 하이라이트)

**curl로도 확인 가능:**
```bash
curl -X POST http://localhost:8000/predict/sales_drop_predictor/batch \
  -F "file=@data/samples/sample_classification.csv" \
  -F "save_output=true" \
  -F "log=true"
```

---

## 6. 시연 멘트 (스크립트)

### 시작 멘트

> "FDAM ML Studio는 FDAM 개발팀이 ML 전문 인프라 없이 자체 데이터로 모델을 학습하고 서빙할 수 있게 만든 내부 플랫폼입니다.
> 오늘은 CSV 데이터를 올리고, 5분 안에 예측 API까지 만드는 전체 흐름을 보여드리겠습니다."

### Dataset 업로드 시

> "먼저 데이터셋을 등록합니다. CSV 파일을 드래그해서 올리고, 어떤 task인지, 타겟 컬럼이 뭔지만 알려주면 됩니다.
> 업로드와 동시에 컬럼 타입 분석, 결측치 비율, 데이터 미리보기가 자동으로 제공됩니다."

### Training Job 생성 시

> "이제 학습을 실행합니다. auto를 선택하면 task에 맞는 후보 모델 5가지를 자동으로 돌리고, 성능이 가장 좋은 걸 선택해 줍니다.
> Promote를 켜두면 학습 완료 즉시 이 모델이 production 버전으로 등록됩니다."

### Model Registry 시

> "학습이 끝나면 모델 레지스트리에 버전이 자동으로 기록됩니다.
> F1, Precision, Recall, Accuracy 지표가 버전별로 남고, 나중에 더 좋은 모델이 나오면 버전을 올려 승격할 수 있습니다."

### Prediction 시

> "이제 예측 화면에서 방금 만든 모델로 바로 테스트할 수 있습니다.
> JSON으로 단건 예측하거나, CSV 파일로 배치 예측하고 결과를 다운로드하는 것까지 UI 안에서 모두 됩니다."

### 마무리 멘트

> "지금 보신 흐름 전체가 코드 한 줄 없이 브라우저에서 완결됩니다.
> 이걸 기반으로 실제 프담 DB 연동, 비동기 학습 큐, Spring 서비스 통합 순서로 고도화할 계획입니다."

---

## 7. 현재 한계

### 7-1. JSON 파일 기반 메타데이터 (JSON 모드 사용 시)

`make up` (JSON 기본 모드)에서는 메타데이터가 JSON/JSONL 파일로 저장됩니다.

```
metadata/
├── datasets.json           # Dataset Registry
├── training_jobs.json      # Training Job 이력
├── model_registry.json     # 모델 버전 목록
└── prediction_logs.jsonl   # 예측 로그 (append-only)
```

- **동시성 없음**: 복수의 학습 Job을 동시에 실행하면 파일 쓰기 충돌 가능
- **확장성 없음**: 수천 건 이상의 기록이 쌓이면 파일 I/O 느려짐
- **트랜잭션 없음**: 학습 중 서버 재시작 시 불완전한 기록이 남을 수 있음

> ✅ **Phase 5-B에서 개선됨**: `make up-prod` (PostgreSQL 모드)를 사용하면
> 동시성, 트랜잭션, 인덱싱이 PostgreSQL DB 레벨에서 모두 보장됩니다.

### 7-2. 실제 FDAM DB 미연동

현재는 `data/samples/` 샘플 CSV 또는 직접 업로드한 CSV만 사용 가능합니다.

- FDAM 운영 DB(MySQL / PostgreSQL)의 피처 테이블에서 직접 데이터를 끌어오는 기능 미구현
- FDAM의 Feature Store / ETL 파이프라인과 아직 미연동

### 7-3. 비동기 Job Queue 미적용

현재 `POST /training/jobs`는 **동기 방식**으로 학습을 실행합니다.

- 학습이 완료될 때까지 HTTP 연결이 유지됨 (수 초 ~ 수 분)
- 대용량 데이터 / 복잡한 모델일수록 타임아웃 위험 증가
- 복수 사용자가 동시에 학습 요청 시 서버 부하 집중
- Celery / Redis 기반 비동기 Job Queue 미적용 상태

---

## 8. 다음 고도화 계획

### 8-1. PostgreSQL 마이그레이션 ✅ 완료 (Phase 4)

- JSON 파일 기반 → PostgreSQL 테이블 전환 완료
- SQLAlchemy + Alembic으로 스키마 관리
- Dataset / Training Job / Model Version / Prediction Log 모두 DB 지원
- `make up-prod && make migrate`로 즉시 사용 가능

### 8-2. Docker 운영 고도화 ✅ 완료 (Phase 5-B)

- nginx reverse proxy 추가 (단일 포트 80)
- docker-compose.prod.yml: PostgreSQL + nginx 운영 모드
- Makefile 개선: `make up-prod`, `make migrate`, `make import-json`
- `docs/docker_deployment.md` 배포 가이드 작성

### 8-3. FDAM Spring API 연동

- FDAM Spring 서비스에서 `POST /predict/{model_name}` 직접 호출
- FDAM 인증 토큰 기반 API Key 발급 흐름 설계
- 예측 결과를 FDAM 운영 DB에 자동 기록하는 Webhook 설계
- Java Client SDK (또는 OpenAPI codegen) 제공 검토

### 8-4. 실제 FDAM Feature Table 설계

- FDAM 업무 도메인 기반 피처 정의:
  - 가맹점 매출 피처 (30일·60일·90일 매출, 성장률 등)
  - CS / 품질 피처 (qscv_score, cs_count, delivery_ratio 등)
  - 지역 / 채널 피처 (region, store_type, contract_type 등)
- Feature Store 연동 또는 주기적 ETL 파이프라인 설계
- 모델별 Feature Schema 버전 관리

---

## 부록 — 빠른 CLI 시연 (선택 사항)

Docker 없이 로컬에서도 CLI로 전체 흐름을 빠르게 시연할 수 있습니다.

```bash
# 1. 환경 활성화
source .venv/bin/activate

# 2. 데이터셋 학습 (LightGBM, production 승격)
python -m src.cli.main train \
  --dataset data/samples/sample_classification.csv \
  --dataset-name demo_clf \
  --target sales_drop_next_month \
  --task classification \
  --models lightgbm \
  --model-name demo_predictor \
  --promote

# 3. 단건 예측
python -m src.cli.main predict \
  --model-name demo_predictor \
  --input-json '{"store_id":"S0001","sales_30d":54570756,"sales_60d":67094071,"qscv_score":82.35,"cs_count":8,"delivery_ratio":0.858,"region":"서울","store_type":"직영"}'

# 4. 배치 예측 + CSV 저장
python -m src.cli.main predict-batch \
  --model-name demo_predictor \
  --input-csv data/samples/sample_classification.csv \
  --save-output

# 5. 모델 목록 확인
python -m src.cli.main list-models
```

---

---

## 9. PostgreSQL 모드 시연 방법 (Phase 5-B 이후)

Phase 5-B에서 PostgreSQL 백엔드 + nginx 단일 포트 구성이 추가되었습니다.

### 9-1. 시작 방법

```bash
# PostgreSQL + nginx 모드 시작 (이미지 재빌드 포함)
make up-prod

# DB 마이그레이션 (최초 1회)
make migrate

# 접속 확인
curl http://localhost/health
```

### 9-2. 접속 URL (PostgreSQL 모드)

| 서비스 | URL |
|--------|-----|
| **Frontend** | http://localhost |
| **API (nginx proxy)** | http://localhost/api/ |
| **Swagger UI** | http://localhost/docs |
| **Health** | http://localhost/health |

> Frontend Settings에서 API Base URL을 `http://localhost/api`로 설정하세요.

### 9-3. 차이점

| 항목 | JSON 모드 (`make up`) | PostgreSQL 모드 (`make up-prod`) |
|------|----------------------|----------------------------------|
| 스토리지 | JSON/JSONL 파일 | PostgreSQL DB |
| 진입점 | 포트 8000 (API), 5173 (UI) | 포트 80 (nginx 단일) |
| API URL | `http://localhost:8000` | `http://localhost/api` |
| 운영 적합성 | 개발용 | 사내 서버 배포 후보 |

### 9-4. 한계 개선 (Phase 4-G 이후 해소됨)

**7-1. JSON 파일 기반 메타데이터** → `make up-prod`로 PostgreSQL 사용 시 해소  
동시성 / 트랜잭션 / 인덱싱이 모두 DB 레벨에서 보장됩니다.

---

## 10. 유용한 make 명령어 (Phase 5-B 추가)

```bash
make up-prod       # PostgreSQL + nginx 모드로 시작
make migrate       # DB 마이그레이션 실행 (최초 1회)
make import-json   # 기존 JSON 데이터를 PostgreSQL로 이전
make clean-runtime # outputs/, logs/ 정리 (소스 유지)
make build-prod    # 운영 모드 이미지 재빌드
make help          # 전체 명령어 목록
```

---

*최종 수정: 2026-06-05 · FDAM ML Studio Phase 5-B*
