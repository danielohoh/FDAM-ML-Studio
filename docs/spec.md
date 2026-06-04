# FDAM ML Studio 바이브 코딩 개발 명세서 v1.0

> 목적: 프담 개발자와 데이터 담당자가 머신러닝 전문 지식이 깊지 않아도, CSV 또는 DB 데이터를 기반으로 머신러닝 모델을 학습·평가·저장·배포·예측할 수 있는 내부 개발자용 ML 플랫폼을 만든다.

---

## 0. 문서 사용 방법

이 문서는 바이브 코딩 에이전트가 바로 구현 계획을 세우고 개발을 시작할 수 있도록 작성된 최종 개발 명세서이다.

이 문서를 기반으로 개발할 때는 반드시 아래 순서를 따른다.

1. 전체 기능을 한 번에 구현하지 않는다.
2. `MVP-1: CLI 기반 학습 파이프라인`을 먼저 완성한다.
3. 그다음 `MVP-2: FastAPI 기반 예측/학습 API`를 구현한다.
4. 이후 `MVP-3: React 관리 화면`을 구현한다.
5. 마지막으로 DB 연동, Docker Compose, 모델 운영 관리 기능을 고도화한다.

---

## 1. 프로젝트 개요

### 1.1 제품명

**FDAM ML Studio**

### 1.2 제품 설명

FDAM ML Studio는 프담 데이터를 활용해 다양한 머신러닝 모델을 쉽게 만들 수 있도록 지원하는 내부 개발자·데이터 담당자용 도구이다.

사용자는 데이터셋을 등록하고, 예측 목표와 모델 후보를 선택한 뒤, 학습을 실행하고, 성능을 비교하고, 가장 좋은 모델을 저장할 수 있다. 저장된 모델은 API 또는 배치 작업을 통해 프담 서비스와 연동할 수 있다.

### 1.3 핵심 방향

FDAM ML Studio는 특정 기능 하나를 만드는 도구가 아니다.

예를 들어 `매출 하락 예측`, `사입 의심 탐지`, `QSCV 리스크 예측`, `계약 전환 가능성 예측`, `오픈 지연 예측`, `이상 매장 탐지` 같은 모델들을 앞으로 계속 만들 수 있게 해주는 **범용 ML 모델 빌더**이다.

### 1.4 최종 목표

```text
프담 데이터
→ 데이터셋 등록
→ 데이터 검증
→ 모델 선택
→ 학습 실행
→ 성능 평가
→ 모델 저장
→ 모델 버전 관리
→ 예측 API 제공
→ 프담 서비스 연동
```

---

## 2. 사용자 정의

### 2.1 주요 사용자

| 사용자 | 역할 |
|---|---|
| 개발자 | 데이터셋 준비, 모델 학습, API 연동, 배포 |
| 데이터 담당자 | 데이터 품질 확인, 컬럼 선택, 성능 비교 |
| 기획자 | 향후 AI 기능 정의, 결과 화면 요구사항 정리 |
| 운영 담당자 | 2차 이후 AI 결과 검토 및 피드백 |

### 2.2 MVP 기준 주요 사용자

MVP에서는 **개발자 + 데이터 담당자**를 핵심 사용자로 본다.

운영 담당자가 직접 사용하는 화면은 2차 이후 프담 AI 대시보드에서 다룬다.

---

## 3. 개발 범위

### 3.1 최종 포함 범위

FDAM ML Studio의 최종 범위는 다음을 포함한다.

- CLI 기반 모델 학습 도구
- FastAPI 기반 학습/예측 API
- React 기반 관리 화면
- CSV 데이터 입력
- DB 데이터 입력
- 모델 학습 Job 관리
- Dataset Registry
- Model Registry
- 모델 버전 관리
- 단건 예측 API
- 배치 예측 API
- 예측 로그 관리
- Docker Compose 실행
- 로컬 Python 실행
- 향후 프담 서비스 연동
- 향후 LLM 리포트 연동 구조 설계
- 프담 AI 기능별 추천 모델 레퍼런스
- 2차 이후 유스케이스 프리셋 구조

### 3.2 MVP 구현 원칙

최종 목표가 크더라도 1차 개발에서는 반드시 아래 순서를 지킨다.

```text
MVP-1: CLI 기반 학습/평가/저장/예측
MVP-2: FastAPI 기반 학습/예측 API
MVP-3: React 기반 관리 화면
MVP-4: DB 입력 연동
MVP-5: Docker Compose 실행 환경 정리
MVP-6: 프담 서비스 연동
```

### 3.3 MVP-1 필수 범위

MVP-1에서는 다음만 반드시 완성한다.

- CSV 파일 입력
- 컬럼 자동 분석
- target 컬럼 지정
- task type 지정
- 모델 후보 선택 또는 자동 추천
- 학습/테스트 데이터 분리
- 결측치 처리
- 문자형 컬럼 인코딩
- 여러 모델 학습
- 성능 비교
- best model 선정
- 모델 저장
- metrics 저장
- features 저장
- config 저장
- 저장된 모델로 예측 실행

### 3.4 MVP-1 제외 범위

MVP-1에서는 다음을 구현하지 않아도 된다.

- React 화면
- 로그인 기능
- 프담 운영 DB 직접 연결
- 모델 실시간 재학습
- LLM 리포트 생성
- SHAP 기반 상세 설명
- Kubernetes 배포
- 외부 고객 노출 화면

---

## 4. 지원할 문제 유형

FDAM ML Studio는 다음 task type을 지원한다.

| Task Type | 설명 | 예시 |
|---|---|---|
| classification | 분류 모델 | 매출 하락 여부, 계약 전환 여부, 오픈 지연 여부 |
| regression | 회귀 모델 | 예상 매출, 예상 지연일, 예상 점수 |
| anomaly | 이상탐지 모델 | 이상 매장 탐지, 사입 의심 패턴 탐지 |
| clustering | 군집화 모델 | 매장 유형 분류, 유사 매장 그룹화 |

MVP에서는 `classification`, `regression`, `anomaly`를 우선 지원한다. `clustering`은 구조만 설계하고 2차 이후 구현한다.


### 4.1 프담 AI 기능별 추천 모델 레퍼런스

이 표는 FDAM ML Studio의 **고정 MVP 기능 목록이 아니라**, 프담에서 앞으로 만들 수 있는 AI 모델의 대표적인 **유스케이스 레퍼런스**이다.

중요 원칙:

```text
FDAM ML Studio는 아래 기능만 만드는 도구가 아니다.
아래 기능들은 FDAM ML Studio로 만들 수 있는 예시 모델이다.
실제 제품은 사용자가 새로운 데이터셋, target, task type, 모델 후보를 선택해
새로운 머신러닝 모델을 계속 만들 수 있는 범용 ML 모델 빌더로 설계한다.
```

| 기능 | 문제 유형 | 1차 추천 모델 | 보조 모델 | 추천 이유 |
|---|---|---|---|---|
| 매출 하락 예측 | 시계열 예측 + 분류 | LightGBM, XGBoost | Prophet, Random Forest | 매출 추이, 요일, 계절성, QSCV, 배달매출 등 여러 변수를 함께 반영 가능 |
| 사입 의심 탐지 | 이상탐지 | Isolation Forest | LightGBM, XGBoost, K-Means | 정답 라벨이 없어도 비정상 패턴 탐지 가능 |
| QSCV 점수 하락 예측 | 분류/회귀 | LightGBM, CatBoost | Random Forest | 점검 항목, 담당자, 매장 특성 등 카테고리 변수가 많음 |
| 폐점 위험 점수 | 분류 | LightGBM, XGBoost | Logistic Regression, CatBoost | 매출, QSCV, CS, 물류, 계약 이력 등 복합 변수 분석에 적합 |
| 계약 전환 가능성 예측 | 분류 | CatBoost, LightGBM | Logistic Regression | 유입경로, 상담단계, 지역, 담당자 등 카테고리 데이터가 많음 |
| 오픈 지연 예측 | 분류/회귀 | LightGBM, XGBoost | Random Forest | 오픈 예정일 대비 지연 가능성 또는 예상 지연일 예측 가능 |
| 이상 매장 탐지 | 이상탐지/군집화 | Isolation Forest | K-Means, Local Outlier Factor | 위험 라벨 없이도 평균과 다른 매장 탐지 가능 |

#### 4.1.1 유스케이스 프리셋의 역할

프담 AI 기능별 추천 모델은 `use case preset`으로 관리할 수 있다.

프리셋은 사용자의 선택을 쉽게 돕기 위한 기본값이며, 반드시 해당 모델만 사용해야 한다는 의미는 아니다.

예:

```yaml
use_case_presets:
  sales_drop_prediction:
    display_name: "매출 하락 예측"
    task_candidates: ["classification", "regression"]
    primary_models: ["lightgbm", "xgboost"]
    secondary_models: ["prophet", "random_forest"]
    recommended_primary_metric: "f1"
    description: "매출 추이, 요일, 계절성, QSCV, 배달매출 등 여러 변수를 반영해 매출 하락 가능성을 예측한다."

  private_purchase_detection:
    display_name: "사입 의심 탐지"
    task_candidates: ["anomaly", "classification"]
    primary_models: ["isolation_forest"]
    secondary_models: ["lightgbm", "xgboost", "kmeans"]
    recommended_primary_metric: "anomaly_ratio"
    description: "POS 매출 대비 물류 구매량이 비정상적으로 낮은 패턴을 탐지한다."
```

#### 4.1.2 유스케이스 프리셋 설계 원칙

```text
- 프리셋은 모델 학습을 쉽게 시작하기 위한 추천값이다.
- 사용자는 언제든 task type, target, feature, model list, primary metric을 직접 변경할 수 있어야 한다.
- 신규 프랜차이즈 AI 기능이 생기면 코드를 크게 수정하지 않고 preset 파일만 추가해 확장할 수 있어야 한다.
- 프리셋은 MVP 필수 구현 대상이 아니라, 2차 이후 React 화면에서 빠른 시작 템플릿으로 제공한다.
```

#### 4.1.3 프리셋 기반 화면 예시

React 관리 화면에서는 다음과 같이 제공할 수 있다.

```text
학습 방식 선택
○ 직접 설정하기
○ 프리셋으로 시작하기

프리셋 목록
- 매출 하락 예측
- 사입 의심 탐지
- QSCV 점수 하락 예측
- 폐점 위험 점수
- 계약 전환 가능성 예측
- 오픈 지연 예측
- 이상 매장 탐지
- 직접 추가한 커스텀 프리셋
```


---

## 5. 지원 모델

### 5.1 Classification 모델

| 모델 | 라이브러리 | 필수 여부 |
|---|---|---|
| LogisticRegression | scikit-learn | 필수 |
| RandomForestClassifier | scikit-learn | 필수 |
| LGBMClassifier | LightGBM | 필수 |
| XGBClassifier | XGBoost | 필수 |
| CatBoostClassifier | CatBoost | 필수 |

### 5.2 Regression 모델

| 모델 | 라이브러리 | 필수 여부 |
|---|---|---|
| RandomForestRegressor | scikit-learn | 필수 |
| LGBMRegressor | LightGBM | 필수 |
| XGBRegressor | XGBoost | 필수 |
| CatBoostRegressor | CatBoost | 필수 |
| LinearRegression | scikit-learn | 선택 |

### 5.3 Anomaly 모델

| 모델 | 라이브러리 | 필수 여부 |
|---|---|---|
| IsolationForest | scikit-learn | 필수 |
| LocalOutlierFactor | scikit-learn | 선택 |
| OneClassSVM | scikit-learn | 선택 |

### 5.4 Clustering 모델

| 모델 | 라이브러리 | 필수 여부 |
|---|---|---|
| KMeans | scikit-learn | 2차 |
| DBSCAN | scikit-learn | 2차 |

---

## 6. 기술 스택

### 6.1 Backend / ML

| 영역 | 기술 |
|---|---|
| 언어 | Python 3.11 이상 |
| API | FastAPI |
| CLI | Typer 또는 argparse |
| 데이터 처리 | Pandas, Polars 선택 가능 |
| ML | scikit-learn, LightGBM, XGBoost, CatBoost |
| 모델 저장 | joblib |
| 설정 관리 | Pydantic Settings 또는 python-dotenv |
| 메타데이터 저장 | MVP: JSON 파일, 2차: SQLite/PostgreSQL |
| 테스트 | pytest |
| 코드 품질 | ruff, black, mypy 선택 |

### 6.2 Frontend

| 영역 | 기술 |
|---|---|
| 프레임워크 | React |
| 언어 | TypeScript |
| 빌드 | Vite |
| 상태 관리 | Zustand 또는 React Query |
| UI 스타일 | 토스 스타일의 직관적이고 깔끔한 UI |

### 6.3 실행 환경

| 환경 | 지원 여부 |
|---|---|
| 로컬 Python 실행 | 필수 |
| Docker Compose 실행 | 필수 |
| Kubernetes | 2차 이후 고려 |

---

## 7. 프로젝트 구조

```text
fdam-ml-studio/
 ├─ README.md
 ├─ pyproject.toml
 ├─ requirements.txt
 ├─ .env.example
 ├─ docker-compose.yml
 ├─ Dockerfile
 ├─ train.py
 ├─ predict.py
 ├─ api.py
 ├─ data/
 │   ├─ raw/
 │   ├─ processed/
 │   └─ samples/
 ├─ models/
 ├─ metadata/
 │   ├─ datasets.json
 │   ├─ training_jobs.json
 │   ├─ model_registry.json
 │   └─ prediction_logs.jsonl
 ├─ outputs/
 │   ├─ reports/
 │   └─ predictions/
 ├─ templates/
 │   └─ use_case_presets.yaml
 ├─ src/
 │   ├─ config/
 │   │   ├─ settings.py
 │   │   └─ constants.py
 │   ├─ datasets/
 │   │   ├─ loader.py
 │   │   ├─ profiler.py
 │   │   ├─ validator.py
 │   │   └─ registry.py
 │   ├─ preprocessing/
 │   │   ├─ cleaner.py
 │   │   ├─ encoder.py
 │   │   ├─ splitter.py
 │   │   ├─ leakage_checker.py
 │   │   └─ feature_builder.py
 │   ├─ models/
 │   │   ├─ selector.py
 │   │   ├─ factory.py
 │   │   └─ trainer.py
 │   ├─ evaluation/
 │   │   ├─ evaluator.py
 │   │   ├─ metrics.py
 │   │   └─ feature_importance.py
 │   ├─ registry/
 │   │   ├─ model_registry.py
 │   │   └─ versioning.py
 │   ├─ jobs/
 │   │   ├─ training_job.py
 │   │   └─ job_store.py
 │   ├─ serving/
 │   │   ├─ predictor.py
 │   │   └─ batch_predictor.py
 │   ├─ api/
 │   │   ├─ app.py
 │   │   ├─ routes_datasets.py
 │   │   ├─ routes_train.py
 │   │   ├─ routes_models.py
 │   │   └─ routes_predict.py
 │   └─ utils/
 │       ├─ file_utils.py
 │       ├─ json_utils.py
 │       └─ logging.py
 └─ frontend/
     ├─ package.json
     ├─ src/
     └─ README.md
```

---

## 8. 데이터 입력 방식

### 8.1 지원 데이터 입력

| 입력 방식 | MVP 지원 | 설명 |
|---|---|---|
| CSV | 필수 | 로컬 파일 경로 또는 업로드 |
| DB Table | 2차 | PostgreSQL 등 DB 테이블 연결 |
| 임의 SQL | 제외 | 보안상 MVP에서는 허용하지 않음 |

### 8.2 CSV 입력 기준

CSV 입력은 다음 기준을 따른다.

```text
허용 확장자: .csv
기본 인코딩: UTF-8
보조 인코딩: CP949 옵션 지원
최대 파일 크기: 기본 100MB
파일명 저장 방식: UUID 기반 서버 파일명으로 변환
원본 파일명: metadata에만 저장
```

### 8.3 DB 입력 기준

DB 입력은 2차 이후 지원한다.

MVP 이후 DB 연동 시 다음 보안 원칙을 따른다.

```text
- 임의 SQL 실행 금지
- 허용된 테이블만 선택 가능
- SQLAlchemy metadata로 조회 가능한 테이블만 사용
- DB 연결 정보는 .env로 관리
- 비밀번호는 코드에 하드코딩하지 않음
```

---

## 9. Dataset Registry

### 9.1 목적

어떤 데이터로 어떤 모델을 학습했는지 추적하기 위해 모든 데이터셋을 Dataset Registry에 기록한다.

### 9.2 Dataset Registry 필수 필드

```json
{
  "dataset_id": "ds_20260603_0001",
  "dataset_name": "sales_features_sample",
  "source_type": "csv",
  "source_path": "data/raw/uuid_file.csv",
  "original_filename": "sales_features.csv",
  "file_hash": "sha256_hash_value",
  "row_count": 10000,
  "column_count": 32,
  "schema_json": {},
  "missing_summary": {},
  "created_at": "2026-06-03T16:00:00+09:00",
  "created_by": "local_user"
}
```

### 9.3 Dataset Profile

데이터셋 등록 시 다음 정보를 자동 분석한다.

| 항목 | 설명 |
|---|---|
| row_count | 행 수 |
| column_count | 컬럼 수 |
| column_names | 컬럼명 목록 |
| dtype | 컬럼 타입 |
| missing_count | 결측치 수 |
| missing_ratio | 결측치 비율 |
| unique_count | 고유값 개수 |
| sample_values | 샘플 값 |
| numeric_summary | 평균, 표준편차, min, max |
| category_summary | 상위 카테고리 값 |

### 9.4 데이터셋 버전 관리

동일 파일명이라도 내용이 바뀌면 다른 데이터셋으로 본다.

`file_hash`가 다르면 새로운 `dataset_id`를 생성한다.

---

## 10. 데이터 검증

### 10.1 필수 검증

학습 전에 다음을 검증한다.

```text
- 파일 존재 여부
- CSV 파싱 가능 여부
- target 컬럼 존재 여부
- target 컬럼 결측치 여부
- feature 컬럼 최소 1개 이상 존재 여부
- 모든 컬럼이 결측치인 컬럼 여부
- row 수가 최소 기준 이상인지 여부
```

### 10.2 최소 데이터 기준

```text
classification: 최소 100 rows 권장
regression: 최소 100 rows 권장
anomaly: 최소 100 rows 권장
```

MVP에서는 기준 미달 시 경고만 하고 실행은 허용한다.

### 10.3 결측치 처리

기본 결측치 처리 방식은 다음과 같다.

| 컬럼 유형 | 처리 방식 |
|---|---|
| numeric | median 대체 |
| categorical | "UNKNOWN" 대체 |
| datetime | 기본 feature에서는 제외, 옵션으로 파생변수 생성 |

---

## 11. 전처리 파이프라인

### 11.1 전처리 기본 순서

```text
1. 데이터 로드
2. target 분리
3. 제외 컬럼 제거
4. 데이터 타입 추론
5. 결측치 처리
6. 날짜형 컬럼 처리
7. 문자형 컬럼 인코딩
8. train/test split
9. 모델 학습
```

### 11.2 문자형 컬럼 처리

기본은 OneHotEncoder 또는 OrdinalEncoder를 사용한다.

CatBoost는 카테고리 컬럼을 직접 처리할 수 있으므로, 모델별 처리 방식을 분리한다.

### 11.3 날짜형 컬럼 처리

날짜형 컬럼은 기본적으로 제외한다.

단, 옵션으로 다음 파생변수를 생성할 수 있다.

```text
year
month
day
day_of_week
is_weekend
days_since_date
```

### 11.4 제외 컬럼

사용자는 학습에서 제외할 컬럼을 지정할 수 있어야 한다.

예:

```bash
--exclude-cols store_name,owner_name,phone,next_month_sales
```

---

## 12. 데이터 누수 방지

### 12.1 목적

데이터 누수는 실제 운영에서는 알 수 없는 미래 데이터나 정답 관련 컬럼이 feature에 포함되는 문제이다.

데이터 누수가 발생하면 모델 성능은 좋아 보이지만 실제 서비스에서는 사용할 수 없다.

### 12.2 기본 방지 기준

다음 컬럼은 feature에서 제외해야 한다.

```text
- target 컬럼
- target 생성에 직접 사용한 컬럼
- 미래 시점 데이터
- 결과 확정 후 입력되는 컬럼
- 폐점 예측 모델의 폐점일자
- 매출 하락 예측 모델의 다음달매출
- 계약 전환 예측 모델의 계약완료일
```

### 12.3 자동 경고

시스템은 target과 유사한 이름의 컬럼이 feature에 포함되어 있으면 경고한다.

예:

```text
target: sales_drop_next_month
경고 대상 컬럼:
- next_month_sales
- sales_drop_reason
- sales_after_30d
```

### 12.4 CLI 옵션

```bash
--leakage-check true
--exclude-cols next_month_sales,closed_date,contract_completed_at
```

---

## 13. Train/Test Split

### 13.1 기본 분리

기본은 80:20 분리를 사용한다.

```text
train_ratio: 0.8
test_ratio: 0.2
random_state: 42
```

### 13.2 시간 기반 데이터 분리

프담 데이터는 날짜가 중요한 경우가 많다.

따라서 `date_col`을 지정하면 시간 기반 split을 지원한다.

```bash
--date-col base_date
--split-method time
```

시간 기반 split은 과거 데이터를 train, 최신 데이터를 test로 사용한다.

### 13.3 분류 모델 stratify

classification task에서는 target 분포가 유지되도록 stratify 옵션을 기본 적용한다.

단, 클래스 수가 너무 적으면 stratify를 비활성화하고 경고한다.

---

## 14. 클래스 불균형 처리

### 14.1 문제

프랜차이즈 위험 탐지 데이터는 보통 정상 데이터가 훨씬 많고 위험 데이터가 적다.

예:

```text
정상 매장: 95%
위험 매장: 5%
```

이 경우 accuracy만 보면 95%가 나와도 실제 위험 매장을 전혀 찾지 못할 수 있다.

### 14.2 필수 저장 지표

classification task에서는 다음을 저장한다.

```text
class_distribution
confusion_matrix
accuracy
precision
recall
f1
roc_auc
pr_auc 가능 시 저장
```

### 14.3 불균형 경고 기준

한 클래스 비율이 10% 이하이면 불균형 데이터로 경고한다.

```text
Warning: target class is imbalanced. Accuracy may be misleading. Please check recall, f1, pr_auc.
```

### 14.4 Best Model 선정 기준

classification 기본 best metric은 `f1`이다.

단, 사용자가 선택할 수 있어야 한다.

```bash
--primary-metric f1
--primary-metric recall
--primary-metric precision
--primary-metric roc_auc
```

위험 탐지성 모델은 `recall` 또는 `f1`을 우선 지표로 사용할 수 있게 한다.

---

## 15. Threshold 관리

### 15.1 목적

classification 모델은 확률을 예측한다.

이 확률을 실제 class로 바꾸는 기준값이 threshold이다.

기본 threshold는 0.5이다.

### 15.2 설정 방식

```bash
--threshold 0.5
```

예:

```text
threshold = 0.3: 위험 매장을 더 많이 탐지
threshold = 0.5: 기본값
threshold = 0.7: 확실한 대상만 탐지
```

### 15.3 저장 위치

threshold 값은 `config.json`에 저장한다.

---

## 16. 모델 학습

### 16.1 모델 선택 방식

모델 선택은 두 가지 방식으로 제공한다.

| 방식 | 설명 |
|---|---|
| auto | task type에 따라 추천 모델 전체 실행 |
| manual | 사용자가 지정한 모델만 실행 |

### 16.2 CLI 예시

```bash
python train.py \
  --dataset data/raw/sales_features.csv \
  --dataset-name sales_features_sample \
  --target sales_drop_next_month \
  --task classification \
  --models lightgbm,xgboost,random_forest,catboost \
  --model-name sales_drop_predictor \
  --primary-metric f1 \
  --threshold 0.5
```

### 16.3 모델 Factory

모델 생성은 `model_factory.py`에서 담당한다.

```python
create_model(task: str, model_key: str, params: dict)
```

### 16.4 하이퍼파라미터

MVP에서는 기본 하이퍼파라미터를 사용한다.

2차 이후 간단한 튜닝 옵션을 추가한다.

```bash
--tune false
```

---

## 17. 평가 지표

### 17.1 Classification Metrics

```text
accuracy
precision
recall
f1
roc_auc
pr_auc
confusion_matrix
class_distribution
```

### 17.2 Regression Metrics

```text
mae
mse
rmse
r2
```

### 17.3 Anomaly Metrics

정답 라벨이 없는 anomaly task에서는 일반적인 accuracy를 계산하지 않는다.

대신 다음을 저장한다.

```text
anomaly_count
anomaly_ratio
score_min
score_max
score_mean
score_std
score_distribution
```

### 17.4 Anomaly Best Model 기준

정답 라벨이 없는 anomaly task에서는 best model을 자동 선정하지 않는다.

대신 모델별 탐지 건수와 score 분포를 비교하여 사용자 검토 대상으로 표시한다.

정답 라벨이 있는 경우에는 classification 방식으로 평가할 수 있다.

---

## 18. Feature Importance

### 18.1 목적

모델 신뢰성을 높이기 위해 어떤 feature가 예측에 영향을 많이 줬는지 저장한다.

### 18.2 저장 파일

```text
feature_importance.csv
```

### 18.3 파일 구조

```csv
feature,importance,rank
sales_growth_rate,0.321,1
qscv_score_change,0.211,2
logistics_purchase_rate,0.189,3
```

### 18.4 지원 모델

```text
RandomForest
LightGBM
XGBoost
CatBoost
```

MVP에서는 모델이 기본 제공하는 feature importance만 저장한다.

SHAP 기반 설명은 2차 이후 추가한다.

---

## 19. Training Job 관리

### 19.1 목적

학습 작업은 시간이 오래 걸릴 수 있으므로 모든 학습 실행은 Training Job으로 관리한다.

### 19.2 상태값

```text
pending
running
success
failed
canceled
```

### 19.3 Training Job 필드

```json
{
  "job_id": "job_20260603_0001",
  "dataset_id": "ds_20260603_0001",
  "model_name": "sales_drop_predictor",
  "task": "classification",
  "target": "sales_drop_next_month",
  "selected_models": ["lightgbm", "xgboost", "random_forest"],
  "status": "success",
  "started_at": "2026-06-03T16:00:00+09:00",
  "finished_at": "2026-06-03T16:03:00+09:00",
  "error_message": null,
  "output_model_path": "models/sales_drop_predictor/v1",
  "metrics_summary": {}
}
```

### 19.4 Job 로그

각 Job은 로그 파일을 생성한다.

```text
outputs/logs/{job_id}.log
```

### 19.5 중복 실행

동일한 dataset_id, target, task, model_name 조합이 이미 running 상태이면 중복 실행을 막고 경고한다.

---

## 20. Model Registry

### 20.1 목적

저장된 모델의 버전, 성능, 상태, 사용 데이터셋을 추적한다.

### 20.2 모델 저장 경로

```text
models/{model_name}/{version}/
 ├─ model.joblib
 ├─ metrics.json
 ├─ features.json
 ├─ config.json
 ├─ label_info.json
 ├─ feature_importance.csv
 ├─ sample_predictions.csv
 └─ README.md
```

### 20.3 version 규칙

모델 버전은 자동 생성한다.

```text
v1
v2
v3
```

추가로 Git 커밋 해시를 config에 저장한다.

### 20.4 모델 상태

각 모델 버전은 다음 상태를 가진다.

```text
experiment
staging
production
archived
```

### 20.5 운영 모델 규칙

같은 `model_name` 내에서 `production` 상태는 하나만 허용한다.

version을 명시하지 않고 예측 API를 호출하면 production 버전을 사용한다.

```text
POST /predict/sales_drop_predictor
→ production 버전 사용

POST /predict/sales_drop_predictor/v2
→ v2 버전 사용
```

### 20.6 config.json 필수 필드

```json
{
  "model_name": "sales_drop_predictor",
  "version": "v1",
  "task": "classification",
  "algorithm": "lightgbm",
  "target": "sales_drop_next_month",
  "dataset_id": "ds_20260603_0001",
  "dataset_hash": "sha256_hash_value",
  "features": [],
  "excluded_columns": [],
  "threshold": 0.5,
  "primary_metric": "f1",
  "random_state": 42,
  "python_version": "3.11.x",
  "package_versions": {},
  "command_args": {},
  "git_commit_hash": "optional",
  "created_at": "2026-06-03T16:00:00+09:00",
  "created_by": "local_user"
}
```

---

## 21. 모델 저장 결과

### 21.1 model.joblib

학습된 모델과 전처리 파이프라인을 함께 저장한다.

반드시 전처리기와 모델이 함께 로드되어야 한다.

권장 구조:

```text
Pipeline(preprocessor, model)
```

### 21.2 metrics.json

모델 성능 지표를 저장한다.

### 21.3 features.json

학습에 사용된 feature 목록과 타입을 저장한다.

### 21.4 label_info.json

target 컬럼의 라벨 정보를 저장한다.

classification 예:

```json
{
  "target": "sales_drop_next_month",
  "classes": [0, 1],
  "class_distribution": {
    "0": 950,
    "1": 50
  }
}
```

### 21.5 sample_predictions.csv

테스트 데이터 일부에 대한 예측 결과를 저장한다.

---

## 22. 예측 기능

### 22.1 단건 예측

저장된 모델을 불러와 단건 데이터를 예측한다.

CLI 예:

```bash
python predict.py \
  --model-name sales_drop_predictor \
  --version v1 \
  --input data/samples/predict_one.json
```

### 22.2 배치 예측

CSV 파일 전체에 대해 예측한다.

CLI 예:

```bash
python predict.py \
  --model-name sales_drop_predictor \
  --version production \
  --input data/raw/new_store_features.csv \
  --output outputs/predictions/sales_drop_predictions.csv
```

### 22.3 예측 결과 컬럼

배치 예측 결과에는 다음 컬럼을 추가한다.

```text
prediction
prediction_label
prediction_score
prediction_probability
model_name
model_version
predicted_at
```

classification의 경우 probability를 제공할 수 있으면 저장한다.

anomaly의 경우 anomaly score를 저장한다.

---

## 23. Prediction Logging

### 23.1 목적

예측 API 호출 이력을 남겨 운영 추적과 모델 성능 재평가에 활용한다.

### 23.2 저장 항목

```json
{
  "request_id": "req_20260603_0001",
  "model_name": "sales_drop_predictor",
  "version": "v1",
  "input_hash": "sha256_hash_value",
  "prediction": 1,
  "probability": 0.82,
  "score": null,
  "predicted_at": "2026-06-03T16:05:00+09:00",
  "caller": "local_api",
  "latency_ms": 23
}
```

### 23.3 저장 방식

MVP에서는 `metadata/prediction_logs.jsonl`에 저장한다.

2차 이후 PostgreSQL 또는 ClickHouse로 확장할 수 있다.

---

## 24. FastAPI 요구사항

### 24.1 기본 API

```http
GET /health
```

서버 상태를 반환한다.

### 24.2 Dataset API

```http
POST /datasets/upload
GET /datasets
GET /datasets/{dataset_id}
GET /datasets/{dataset_id}/preview
```

#### POST /datasets/upload

CSV 파일을 업로드하고 Dataset Registry에 등록한다.

#### GET /datasets/{dataset_id}/preview

컬럼 목록, 타입, 결측치, 샘플 row를 반환한다.

### 24.3 Training API

```http
POST /train
GET /train-jobs
GET /train-jobs/{job_id}
GET /train-jobs/{job_id}/result
```

#### POST /train

학습 Job을 생성한다.

요청 예:

```json
{
  "dataset_id": "ds_20260603_0001",
  "model_name": "sales_drop_predictor",
  "task": "classification",
  "target": "sales_drop_next_month",
  "models": ["lightgbm", "xgboost", "random_forest"],
  "primary_metric": "f1",
  "threshold": 0.5,
  "exclude_columns": ["store_name", "next_month_sales"]
}
```

응답 예:

```json
{
  "job_id": "job_20260603_0001",
  "status": "pending"
}
```

### 24.4 Model API

```http
GET /models
GET /models/{model_name}
GET /models/{model_name}/{version}
POST /models/{model_name}/{version}/promote
POST /models/{model_name}/{version}/archive
```

#### promote

특정 모델 버전을 `production`으로 승격한다.

기존 production 모델은 자동으로 `archived` 또는 `staging`으로 변경한다.

### 24.5 Prediction API

```http
POST /predict/{model_name}
POST /predict/{model_name}/{version}
POST /predict-batch/{model_name}
POST /predict-batch/{model_name}/{version}
```

version을 생략하면 production 버전을 사용한다.

---

## 25. 최소 API 인증

### 25.1 MVP 보안 기준

사용자 선택 기준에 따라 MVP 보안은 최소 수준으로 한다.

다만 FastAPI가 CSV 업로드와 예측 API를 제공하므로 선택적 API Key 인증을 제공한다.

### 25.2 환경변수

```env
ENABLE_API_AUTH=false
FDAM_ML_API_KEY=dev-secret-key
```

### 25.3 동작 방식

```text
ENABLE_API_AUTH=false
→ 인증 없이 사용 가능

ENABLE_API_AUTH=true
→ 모든 API 요청에서 X-API-Key 검증
```

---

## 26. Metadata Storage

### 26.1 MVP 방식

MVP에서는 파일 기반 JSON으로 관리한다.

```text
metadata/datasets.json
metadata/training_jobs.json
metadata/model_registry.json
metadata/prediction_logs.jsonl
```

### 26.2 2차 방식

React 화면과 여러 사용자가 안정적으로 사용하려면 SQLite 또는 PostgreSQL 기반 metadata DB를 도입한다.

관리 대상:

```text
datasets
training_jobs
model_versions
prediction_logs
```

---

## 27. React 관리 화면

### 27.1 디자인 방향

토스 스타일의 직관적이고 깔끔한 UI를 기준으로 한다.

디자인 원칙:

```text
- 흰 배경 중심
- 넓은 여백
- 카드형 섹션
- 불필요한 선 최소화
- 핵심 숫자 크게 표시
- 위험/성공/진행 상태를 명확하게 표현
- 개발자 도구지만 비전문가도 이해하기 쉽게 구성
```

### 27.2 화면 구성

#### 1. Dashboard

표시 항목:

```text
- 등록된 데이터셋 수
- 학습 완료 모델 수
- production 모델 수
- 최근 학습 Job 상태
- 최근 예측 호출 수
```

#### 2. Dataset 관리

기능:

```text
- CSV 업로드
- 데이터셋 목록
- 컬럼 미리보기
- 결측치 요약
- 샘플 데이터 조회
```

#### 3. Training Job 생성

기능:

```text
- 데이터셋 선택
- task type 선택
- target 컬럼 선택
- 제외 컬럼 선택
- 모델 후보 선택
- primary metric 선택
- threshold 설정
- 학습 실행
```

#### 4. Training Job 목록

기능:

```text
- Job 상태 조회
- 진행 중/성공/실패 표시
- 실패 사유 표시
- 결과 보기
```

#### 5. 학습 결과 상세

표시 항목:

```text
- 모델별 성능 비교
- best model 표시
- confusion matrix
- feature importance
- sample predictions
- 저장된 모델 경로
```

#### 6. Model Registry

기능:

```text
- 모델 목록
- 버전 목록
- 상태 변경
- production 승격
- archived 처리
```

#### 7. Prediction Test

기능:

```text
- 모델 선택
- 버전 선택
- JSON 입력
- 단건 예측 실행
- 결과 확인
```

---

## 28. 로컬 실행 방식

### 28.1 설치

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 28.2 학습 실행

```bash
python train.py \
  --dataset data/samples/sample_classification.csv \
  --dataset-name sample_classification \
  --target target \
  --task classification \
  --models lightgbm,xgboost,random_forest,catboost \
  --model-name sample_predictor
```

### 28.3 예측 실행

```bash
python predict.py \
  --model-name sample_predictor \
  --version v1 \
  --input data/samples/predict_sample.csv \
  --output outputs/predictions/result.csv
```

### 28.4 API 실행

```bash
uvicorn src.api.app:app --host 0.0.0.0 --port 8000 --reload
```

---

## 29. Docker Compose 실행 방식

### 29.1 docker-compose.yml 구성

```yaml
services:
  fdam-ml-api:
    build: .
    container_name: fdam-ml-api
    ports:
      - "8000:8000"
    volumes:
      - ./data:/app/data
      - ./models:/app/models
      - ./metadata:/app/metadata
      - ./outputs:/app/outputs
    environment:
      - ENABLE_API_AUTH=false
      - FDAM_ML_API_KEY=dev-secret-key
    command: uvicorn src.api.app:app --host 0.0.0.0 --port 8000
```

### 29.2 실행

```bash
docker compose up -d --build
```

---

## 30. 환경변수

`.env.example`에 다음을 포함한다.

```env
APP_ENV=local
APP_NAME=FDAM ML Studio
DATA_DIR=./data
MODEL_DIR=./models
METADATA_DIR=./metadata
OUTPUT_DIR=./outputs
ENABLE_API_AUTH=false
FDAM_ML_API_KEY=dev-secret-key
DEFAULT_RANDOM_STATE=42
MAX_UPLOAD_SIZE_MB=100
DEFAULT_ENCODING=utf-8
FALLBACK_ENCODING=cp949
```

---

## 31. 오류 처리 기준

### 31.1 사용자 친화적 에러 메시지

에러 메시지는 개발자가 바로 원인을 알 수 있게 작성한다.

예:

```text
Error: target column 'sales_drop_next_month' not found in dataset.
Available columns: sales_30d, qscv_score, cs_count
```

### 31.2 주요 에러 케이스

```text
- CSV 파일 없음
- CSV 인코딩 실패
- target 컬럼 없음
- target 값이 모두 동일함
- feature 컬럼이 없음
- 모델 학습 실패
- 모델 저장 실패
- 저장된 모델 없음
- 예측 입력 컬럼 불일치
```

### 31.3 예측 입력 컬럼 검증

예측 시 입력 데이터는 학습 당시 feature 목록과 일치해야 한다.

누락 컬럼이 있으면 에러를 반환한다.

추가 컬럼은 기본적으로 무시하되 경고한다.

---

## 32. 재현성 기준

학습 결과 재현을 위해 다음을 저장한다.

```text
random_state
python_version
package_versions
command_args
dataset_id
dataset_hash
git_commit_hash
created_at
created_by
```

MVP에서는 package_versions를 `pip freeze` 결과로 저장한다.

---

## 33. 모델 모니터링 설계

MVP에서는 예측 로그까지만 남긴다.

2차 이후 다음을 추가한다.

```text
- 실제 결과값 수집
- 예측값 vs 실제값 비교
- 모델 성능 재평가
- 데이터 분포 변화 탐지
- 모델 드리프트 감지
- 재학습 필요 알림
```

---

## 34. 향후 LLM 연동 설계

MVP에서는 LLM을 개발하지 않는다.

단, 향후 확장을 위해 모델 예측 결과를 LLM이 설명할 수 있도록 결과 구조를 명확히 한다.

예:

```json
{
  "store_id": "S001",
  "prediction": 1,
  "probability": 0.82,
  "top_features": [
    {"feature": "sales_growth_rate", "value": -0.18, "importance": 0.31},
    {"feature": "qscv_score_change", "value": -12, "importance": 0.22}
  ]
}
```

향후 LLM은 위 결과를 바탕으로 다음을 생성한다.

```text
- 위험 원인 설명
- 관리 액션 추천
- 월간 리포트
- 담당자 점검 체크리스트
```

---

## 35. 프담 연동 방향

### 35.1 1차

FDAM ML Studio는 독립 도구로 운영한다.

### 35.2 2차

프담 백엔드가 FDAM ML Studio의 FastAPI를 호출한다.

```text
프담 Spring/Kotlin API
→ FDAM ML Studio FastAPI
→ 예측 결과 반환
→ 프담 DB 저장
→ 프담 화면 노출
```

### 35.3 3차

프담 관리자 화면에서 AI 모델 결과를 조회한다.

예:

```text
AI 운영진단
AI 위험 매장 추천
AI 매출 하락 조기경보
AI 사입 의심 탐지
```

---

## 36. 보안 기준

### 36.1 MVP 보안 기준

사용자 선택에 따라 MVP에서는 내부 개발용 최소 보안으로 시작한다.

다만 다음은 지킨다.

```text
- DB 비밀번호 하드코딩 금지
- 업로드 파일명 UUID 변환
- API Key 인증 옵션 제공
- 로그에 민감정보 출력 금지
- 모델 파일 경로 traversal 방지
```

### 36.2 2차 보안 기준

운영 연동 전에는 다음을 추가한다.

```text
- 본사별 데이터 분리
- 개인정보 마스킹
- 권한 관리
- 외부 LLM 전송 제한
- 예측 결과 조회 로그
```

---

## 37. 테스트 기준

### 37.1 Unit Test

테스트 대상:

```text
Dataset Loader
Dataset Profiler
Preprocessor
Leakage Checker
Model Selector
Trainer
Evaluator
Model Registry
Predictor
```

### 37.2 Integration Test

테스트 시나리오:

```text
CSV 입력
→ 데이터셋 등록
→ classification 학습
→ 모델 저장
→ 모델 로드
→ 예측 실행
→ 예측 결과 저장
```

### 37.3 Sample Data

다음 샘플 데이터를 포함한다.

```text
data/samples/sample_classification.csv
data/samples/sample_regression.csv
data/samples/sample_anomaly.csv
```

샘플 데이터는 실제 고객 데이터가 아닌 더미 데이터로 만든다.

---

## 38. 완료 기준

### 38.1 MVP-1 완료 기준

```text
□ CSV 파일로 classification 모델 학습 가능
□ CSV 파일로 regression 모델 학습 가능
□ CSV 파일로 anomaly 모델 학습 가능
□ 여러 모델 성능 비교 가능
□ best model 저장 가능
□ model.joblib 저장 가능
□ metrics.json 저장 가능
□ features.json 저장 가능
□ config.json 저장 가능
□ 저장된 모델로 예측 가능
□ Dataset Registry 기록 가능
□ Training Job 기록 가능
□ Model Registry 기록 가능
□ 에러 메시지가 명확함
```

### 38.2 MVP-2 완료 기준

```text
□ FastAPI 서버 실행 가능
□ /health 동작
□ Dataset API 동작
□ Training API 동작
□ Model API 동작
□ Prediction API 동작
□ 단건 예측 가능
□ 배치 예측 가능
□ Prediction Logging 가능
```

### 38.3 MVP-3 완료 기준

```text
□ React 화면 실행 가능
□ 데이터셋 업로드 가능
□ 데이터셋 미리보기 가능
□ 학습 Job 생성 가능
□ 학습 결과 조회 가능
□ 모델 목록 조회 가능
□ 모델 production 승격 가능
□ 단건 예측 테스트 가능
```

---

## 39. 바이브 코딩 에이전트 작업 지시문

아래 지시문을 그대로 개발 에이전트에게 전달할 수 있다.

```md
# 목표
FDAM ML Studio를 개발한다.
FDAM ML Studio는 개발자와 데이터 담당자가 CSV 또는 DB 데이터를 기반으로 머신러닝 모델을 학습, 평가, 저장, 예측할 수 있는 내부 ML 플랫폼이다.

# 가장 중요한 구현 원칙
한 번에 전체를 만들지 말고 아래 순서로 구현한다.

1. CLI 기반 학습/평가/저장/예측 파이프라인
2. FastAPI 기반 학습/예측 API
3. React 기반 관리 화면
4. DB 입력 연동
5. Docker Compose 실행 환경

# MVP-1 필수 기능
- CSV 파일 입력
- target 컬럼 지정
- task type 지정: classification, regression, anomaly
- 모델 후보 선택 또는 자동 추천
- 결측치 처리
- 문자형 컬럼 인코딩
- train/test split
- 여러 모델 학습
- 성능 평가
- best model 선정
- 모델 저장
- metrics.json 저장
- features.json 저장
- config.json 저장
- Dataset Registry 기록
- Training Job 기록
- Model Registry 기록
- 저장된 모델로 예측

# 지원 모델
classification:
- LogisticRegression
- RandomForestClassifier
- LGBMClassifier
- XGBClassifier
- CatBoostClassifier

regression:
- RandomForestRegressor
- LGBMRegressor
- XGBRegressor
- CatBoostRegressor

anomaly:
- IsolationForest
- LocalOutlierFactor

# 반드시 구현해야 하는 설계 요소
- Dataset Registry
- Training Job 관리
- Model Registry
- Model Deployment Status: experiment, staging, production, archived
- 데이터 누수 방지 경고
- 클래스 불균형 경고
- threshold 설정
- feature importance 저장
- prediction logging
- 재현성 정보 저장

# 저장 구조
models/{model_name}/{version}/
 ├─ model.joblib
 ├─ metrics.json
 ├─ features.json
 ├─ config.json
 ├─ label_info.json
 ├─ feature_importance.csv
 ├─ sample_predictions.csv
 └─ README.md

# API 요구사항
GET /health
POST /datasets/upload
GET /datasets
GET /datasets/{dataset_id}/preview
POST /train
GET /train-jobs
GET /train-jobs/{job_id}
GET /train-jobs/{job_id}/result
GET /models
GET /models/{model_name}
GET /models/{model_name}/{version}
POST /models/{model_name}/{version}/promote
POST /predict/{model_name}
POST /predict/{model_name}/{version}
POST /predict-batch/{model_name}
POST /predict-batch/{model_name}/{version}

# 로컬 실행 지원
python train.py ...
python predict.py ...
uvicorn src.api.app:app --reload

# Docker Compose 지원
docker compose up -d --build

# 주의사항
- MVP에서는 임의 SQL 실행을 허용하지 않는다.
- 모델 학습 시 target leakage를 경고해야 한다.
- classification에서는 accuracy만 보고 best model을 고르면 안 된다.
- anomaly task에서 라벨이 없으면 best model을 자동 선정하지 않는다.
- version을 생략한 예측 API는 production 모델을 사용한다.
- 같은 model_name 안에서 production 모델은 하나만 허용한다.
- 예측 입력 컬럼은 학습 feature와 일치해야 한다.
- 모든 에러 메시지는 개발자가 이해하기 쉽게 작성한다.
```

---

## 40. 향후 확장 아이디어

### 40.1 프담 AI 기능화

FDAM ML Studio로 학습한 모델을 활용해 다음 프담 AI 기능을 만들 수 있다.

```text
- AI 운영진단
- AI 위험 매장 추천
- AI 매출 하락 조기경보
- AI 사입 의심 탐지
- AI QSCV 리스크 예측
- AI 계약 전환 가능성 예측
- AI 오픈 지연 예측
```

### 40.2 LLM 설명 리포트

머신러닝 모델이 예측한 결과를 LLM이 자연어로 설명한다.

```text
머신러닝: 위험도 82점
LLM: 왜 위험한지, 어떤 조치를 해야 하는지 설명
```

### 40.3 프담 AI 상품화

향후 상품 구조:

```text
FDAM AI Basic: 위험 점수화/이상탐지
FDAM AI Pro: 머신러닝 예측 모델
FDAM AI Enterprise: 브랜드별 맞춤 모델
FDAM AI Report: 월간 AI 운영진단 리포트
```

---

# 최종 요약

FDAM ML Studio는 단순히 모델을 한 번 학습시키는 스크립트가 아니다.

데이터셋 등록부터 학습 Job, 모델 버전, 운영 모델, 예측 로그까지 추적되는 내부 ML 개발 플랫폼이다.

이 구조로 만들어야 프담은 단순히 “AI 기능을 붙인 ERP”가 아니라, 프랜차이즈 산업 데이터를 계속 학습하고 고도화하는 **프랜차이즈 AI 플랫폼**으로 확장할 수 있다.
