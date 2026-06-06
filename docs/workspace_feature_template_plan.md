# FDAM ML Studio 고도화 기획서

## Workspace / 업체별 모델 관리 / Feature Template 설계

작성 목적: 현재 완성된 FDAM ML Studio 구조를 기반으로, **프랜차이즈 본사·브랜드별 특화 머신러닝 모델을 관리할 수 있는 구조**로 고도화한다.

핵심 방향은 “범용 ML 도구”가 아니라 **프랜차이즈 산업 특화 AI 모델 운영 플랫폼**으로 확장하는 것이다.

---

## 1. 현재 FDAM ML Studio 상태

현재까지 완료된 주요 범위는 다음과 같다.

```text
Phase 1: ML 학습/예측 CLI 엔진
Phase 2: FastAPI 백엔드 API
Phase 3: React 프론트 화면
Phase 4: PostgreSQL 저장소 전환
Phase 5-A: Docker Compose MVP
Phase 5-B: Docker 운영 고도화
```

현재 가능한 기능:

```text
CSV 데이터셋 업로드
데이터셋 컬럼 분석
머신러닝 모델 학습
모델 버전 관리
Production 모델 승격
단건 예측
배치 예측
Prediction Log 저장
JSON / PostgreSQL 저장소 전환
Docker 기반 실행
```

현재 한계:

```text
모델이 어느 업체/브랜드에 속하는지 명확히 관리되지 않음
모델별 필요한 변수를 별도 템플릿으로 관리하지 않음
본사마다 다른 컬럼명/변수 구조를 흡수하는 기능이 없음
사입 예측처럼 브랜드별 기준이 필요한 모델을 체계적으로 관리하기 어려움
```

---

## 2. 고도화 핵심 결론

FDAM ML Studio는 앞으로 아래 구조를 가져야 한다.

```text
Workspace / 고객사 / 브랜드
→ Feature Template
→ Dataset
→ Training Job
→ Model Registry
→ Prediction
```

즉, 모델은 단순히 `model_name + version`으로 관리하면 안 된다. 앞으로는 아래 기준으로 관리해야 한다.

```text
workspace_id
company_id
brand_id
model_type
model_name
version
status
```

예시:

```text
company_id: C001
brand_id: B001
model_type: sales_drop_prediction
model_name: sales_drop_predictor
version: v1
status: production
```

---

## 3. 왜 업체별 모델 관리가 필요한가?

머신러닝 모델은 학습한 데이터의 패턴을 학습한다. 따라서 A치킨 데이터로 만든 모델을 B커피 브랜드에 그대로 적용하면 성능과 해석이 맞지 않을 수 있다.

예시:

```text
A치킨 매출 하락 예측 모델
B커피 매출 하락 예측 모델
C고기 매출 하락 예측 모델
```

이 세 모델은 이름이 모두 `sales_drop_predictor`일 수 있지만, 실제로는 서로 다른 모델이다.

브랜드별로 달라지는 요소:

```text
매출 패턴
객단가
배달 비중
프로모션 효과
날씨 영향
필수 구매 품목
원가 구조
메뉴 구성
QSCV 기준
사입 의심 기준
```

---

## 4. 신규 개념 정의

### 4.1 Workspace

Workspace는 고객사/브랜드/실험 프로젝트를 묶는 최상위 작업 단위다.

예시:

```text
샘플 데모 Workspace
A치킨 본사 Workspace
B커피 본사 Workspace
C고기 브랜드 Workspace
```

Workspace 안에는 다음 리소스가 포함된다.

```text
Companies
Brands
Datasets
Feature Templates
Training Jobs
Model Versions
Predictions
```

---

### 4.2 Company

프랜차이즈 본사를 의미한다.

예시:

```text
company_id: C001
company_name: A치킨 본사
business_type: 외식 프랜차이즈
```

---

### 4.3 Brand

본사 하위의 브랜드를 의미한다.

예시:

```text
brand_id: B001
company_id: C001
brand_name: A치킨
industry_type: chicken
```

---

### 4.4 Model Type

모델의 업무 목적을 의미한다.

예시:

```text
sales_drop_prediction      매출 하락 예측
sales_forecast             예상 매출 예측
procurement_risk           사입 의심 탐지
qscv_risk                  QSCV 리스크 예측
closure_risk               폐점 위험 예측
lead_conversion            계약 전환 가능성 예측
open_delay                 오픈 지연 예측
```

---

### 4.5 Feature Template

모델 학습에 필요한 변수 세트를 정의하는 템플릿이다.

Feature Template에는 다음이 포함된다.

```text
Task 유형
Target 컬럼
필수 Feature
선택 Feature
제외 컬럼
컬럼 매핑 규칙
파생 변수 규칙
적용 범위
```

적용 범위:

```text
global       전체 공통
company      특정 본사 전용
brand        특정 브랜드 전용
industry     특정 업종 전용
```

---

## 5. 메뉴 구조 고도화

현재 메뉴:

```text
대시보드
데이터셋
학습
모델
예측
설정
```

추천 메뉴:

```text
대시보드
워크스페이스
고객사/브랜드
데이터셋
변수 템플릿
학습
모델
예측
설정
```

간소화 버전:

```text
대시보드
워크스페이스
데이터셋
변수 템플릿
학습
모델
예측
설정
```

---

## 6. 메뉴별 역할

### 6.1 워크스페이스

역할:

```text
작업 공간 선택
업체/브랜드 기준 컨텍스트 설정
데이터셋/모델/템플릿 필터링 기준 제공
```

화면 예시:

```text
워크스페이스 선택

- 샘플 데모
- A치킨 본사
- B커피 본사
- C고기 브랜드
```

워크스페이스를 선택하면 이후 화면은 해당 기준으로 필터링된다.

---

### 6.2 고객사/브랜드

역할:

```text
프랜차이즈 본사 등록
브랜드 등록
업종 설정
브랜드별 필수 품목 관리
```

필요 기능:

```text
고객사 목록
고객사 상세
브랜드 목록
브랜드 상세
업종 설정
필수 품목 관리
```

---

### 6.3 데이터셋

역할:

```text
고객사/브랜드별 학습 데이터 관리
CSV 업로드
컬럼 분석
미리보기
Dataset Registry 저장
```

변경점:

현재는 전체 데이터셋 목록만 보여준다. 앞으로는 아래 필터가 필요하다.

```text
workspace_id
company_id
brand_id
model_type
dataset_type
```

---

### 6.4 변수 템플릿

역할:

```text
모델별 필요한 Feature 정의
Target 컬럼 정의
필수/선택 변수 관리
컬럼 매핑 관리
파생 변수 규칙 관리
```

화면 구성:

```text
템플릿 목록
템플릿 상세
Feature 목록
컬럼 매핑
파생 변수 규칙
브랜드 필수 품목 연결
```

---

### 6.5 학습

역할:

```text
데이터셋 + 변수 템플릿을 기반으로 모델 학습
```

변경 전:

```text
Dataset 선택
Model Name 입력
Task 선택
Target 입력
Models 선택
```

변경 후:

```text
Workspace 선택
Company 선택
Brand 선택
Model Type 선택
Feature Template 선택
Dataset 선택
Model Name 입력
Models 선택
Promote 여부 선택
```

Task, Target, Features는 Feature Template에서 자동으로 가져올 수 있어야 한다.

---

### 6.6 모델

역할:

```text
업체/브랜드별 모델 버전 관리
Production 모델 관리
성능 지표 확인
Feature Schema 확인
```

필터:

```text
workspace
company
brand
model_type
status
```

Production 유니크 기준:

```text
company_id + brand_id + model_type + model_name 기준 production은 하나만 허용
```

---

### 6.7 예측

역할:

```text
특정 업체/브랜드의 Production 모델을 사용해 예측
```

변경 후 예측 화면:

```text
Workspace 선택
Company 선택
Brand 선택
Model Type 선택
Model 선택
Version 선택
단건 예측
배치 예측
```

---

## 7. Feature Template 상세 설계

### 7.1 Feature Template 예시: 매출 하락 예측

```text
template_name: 매출 하락 예측 템플릿
model_type: sales_drop_prediction
task: classification
target_column: sales_drop_next_month
scope_type: global
```

Feature 목록:

```text
store_id
sales_30d
sales_60d
sales_90d
sales_growth_rate
qscv_score
cs_count
delivery_ratio
region
store_type
open_months
holiday_count
promotion_yn
```

---

### 7.2 Feature Template 예시: 사입 의심 탐지

```text
template_name: 사입 의심 탐지 템플릿
model_type: procurement_risk
task: anomaly 또는 classification
target_column: procurement_risk_label
scope_type: brand
```

Feature 목록:

```text
store_id
pos_sales_amount
logistics_purchase_amount
purchase_to_sales_ratio
purchase_ratio_vs_brand_avg
required_item_missing_count
main_item_purchase_qty
main_item_sales_ratio
expected_purchase_qty
purchase_gap_rate
pos_sales_growth_rate
purchase_growth_rate
menu_sales_count
qscv_score
cs_count
region
store_type
```

---

### 7.3 Feature Template 예시: QSCV 리스크 예측

```text
template_name: QSCV 리스크 예측 템플릿
model_type: qscv_risk
task: classification
target_column: qscv_risk_label
scope_type: global 또는 brand
```

Feature 목록:

```text
store_id
qscv_last_score
qscv_avg_3
qscv_score_change
unresolved_action_count
visit_count_30d
days_since_last_visit
cs_count
sales_growth_rate
region
store_type
```

---

## 8. 사입 예측 특화 설계

사입 예측은 브랜드별 차이가 매우 크므로 별도 관리가 필요하다.

### 8.1 브랜드 필수 품목 관리

치킨 브랜드 예시:

```text
닭고기
튀김유
치킨무
포장박스
소스
```

커피 브랜드 예시:

```text
원두
우유
시럽
컵
얼음컵
```

고기 브랜드 예시:

```text
원육
소스
야채
쌈장
포장재
```

---

### 8.2 필수 품목 테이블

```text
brand_required_items
```

컬럼:

```text
id
company_id
brand_id
item_code
item_name
item_role
required_yn
unit
created_at
updated_at
```

item_role 예시:

```text
main_ingredient
sub_ingredient
packaging
sauce
beverage
etc
```

---

### 8.3 사입 예측 Feature Table 예시

```text
store_procurement_risk_features
```

컬럼:

```text
company_id
brand_id
store_id
base_month
pos_sales_amount
logistics_purchase_amount
purchase_to_sales_ratio
purchase_ratio_vs_brand_avg
required_item_missing_count
main_item_purchase_qty
main_item_sales_ratio
pos_sales_growth_rate
purchase_growth_rate
menu_sales_count
expected_purchase_qty
purchase_gap_rate
qscv_score
cs_count
procurement_risk_label
```

---

## 9. DB 테이블 설계 초안

### 9.1 workspaces

```sql
CREATE TABLE workspaces (
    id BIGSERIAL PRIMARY KEY,
    workspace_id VARCHAR(64) UNIQUE NOT NULL,
    workspace_name VARCHAR(255) NOT NULL,
    description TEXT,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
```

---

### 9.2 companies

```sql
CREATE TABLE companies (
    id BIGSERIAL PRIMARY KEY,
    company_id VARCHAR(64) UNIQUE NOT NULL,
    company_name VARCHAR(255) NOT NULL,
    business_type VARCHAR(100),
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
```

---

### 9.3 brands

```sql
CREATE TABLE brands (
    id BIGSERIAL PRIMARY KEY,
    company_id VARCHAR(64) NOT NULL,
    brand_id VARCHAR(64) UNIQUE NOT NULL,
    brand_name VARCHAR(255) NOT NULL,
    industry_type VARCHAR(100),
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
```

---

### 9.4 model_types

```sql
CREATE TABLE model_types (
    id BIGSERIAL PRIMARY KEY,
    model_type_code VARCHAR(100) UNIQUE NOT NULL,
    model_type_name VARCHAR(255) NOT NULL,
    description TEXT,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
```

---

### 9.5 feature_templates

```sql
CREATE TABLE feature_templates (
    id BIGSERIAL PRIMARY KEY,
    template_id VARCHAR(64) UNIQUE NOT NULL,
    template_name VARCHAR(255) NOT NULL,
    model_type_code VARCHAR(100) NOT NULL,
    task VARCHAR(50) NOT NULL,
    target_column VARCHAR(255),
    scope_type VARCHAR(50) NOT NULL,
    company_id VARCHAR(64),
    brand_id VARCHAR(64),
    description TEXT,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
```

---

### 9.6 feature_template_items

```sql
CREATE TABLE feature_template_items (
    id BIGSERIAL PRIMARY KEY,
    template_id VARCHAR(64) NOT NULL,
    feature_name VARCHAR(255) NOT NULL,
    feature_group VARCHAR(100),
    feature_type VARCHAR(50),
    required_yn BOOLEAN DEFAULT false,
    default_value TEXT,
    description TEXT,
    sort_order INTEGER DEFAULT 0,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
```

---

### 9.7 feature_column_mappings

```sql
CREATE TABLE feature_column_mappings (
    id BIGSERIAL PRIMARY KEY,
    template_id VARCHAR(64) NOT NULL,
    dataset_id VARCHAR(64) NOT NULL,
    standard_feature_name VARCHAR(255) NOT NULL,
    source_column_name VARCHAR(255) NOT NULL,
    transform_rule JSONB,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
```

---

### 9.8 brand_required_items

```sql
CREATE TABLE brand_required_items (
    id BIGSERIAL PRIMARY KEY,
    company_id VARCHAR(64) NOT NULL,
    brand_id VARCHAR(64) NOT NULL,
    item_code VARCHAR(100) NOT NULL,
    item_name VARCHAR(255) NOT NULL,
    item_role VARCHAR(100),
    required_yn BOOLEAN DEFAULT true,
    unit VARCHAR(50),
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
```

---

### 9.9 model_versions 확장

기존 `model_versions` 테이블에 아래 컬럼을 추가한다.

```text
workspace_id
company_id
brand_id
model_type_code
template_id
dataset_id
```

유니크 기준:

```text
company_id + brand_id + model_type_code + model_name + version
```

Production 유니크 기준:

```text
company_id + brand_id + model_type_code + model_name
```

PostgreSQL partial unique index를 활용한다.

```sql
CREATE UNIQUE INDEX uq_production_model_per_brand
ON model_versions(company_id, brand_id, model_type_code, model_name)
WHERE status = 'production';
```

---

### 9.10 datasets 확장

기존 `datasets` 테이블에 아래 컬럼을 추가한다.

```text
workspace_id
company_id
brand_id
dataset_type
model_type_code
template_id
```

---

### 9.11 training_jobs 확장

기존 `training_jobs` 테이블에 아래 컬럼을 추가한다.

```text
workspace_id
company_id
brand_id
model_type_code
template_id
```

---

### 9.12 prediction_logs 확장

기존 `prediction_logs` 테이블에 아래 컬럼을 추가한다.

```text
workspace_id
company_id
brand_id
model_type_code
```

---

## 10. API 설계 초안

### 10.1 Workspace API

```text
GET    /workspaces
POST   /workspaces
GET    /workspaces/{workspace_id}
PUT    /workspaces/{workspace_id}
DELETE /workspaces/{workspace_id}
```

---

### 10.2 Company / Brand API

```text
GET    /companies
POST   /companies
GET    /companies/{company_id}

GET    /companies/{company_id}/brands
POST   /companies/{company_id}/brands
GET    /brands/{brand_id}
PUT    /brands/{brand_id}
```

---

### 10.3 Feature Template API

```text
GET    /feature-templates
POST   /feature-templates
GET    /feature-templates/{template_id}
PUT    /feature-templates/{template_id}
DELETE /feature-templates/{template_id}

POST   /feature-templates/{template_id}/items
PUT    /feature-templates/{template_id}/items/{item_id}
DELETE /feature-templates/{template_id}/items/{item_id}
```

---

### 10.4 Column Mapping API

```text
GET  /feature-templates/{template_id}/mappings
POST /feature-templates/{template_id}/mappings
POST /feature-templates/{template_id}/auto-map
```

---

### 10.5 Brand Required Item API

```text
GET    /brands/{brand_id}/required-items
POST   /brands/{brand_id}/required-items
PUT    /brands/{brand_id}/required-items/{item_id}
DELETE /brands/{brand_id}/required-items/{item_id}
```

---

## 11. React 화면 설계

### 11.1 Workspace 선택 UI

위치:

```text
Sidebar 상단 또는 Header 상단
```

역할:

```text
현재 작업할 Workspace 선택
선택된 Workspace 기준으로 데이터셋/학습/모델/예측 필터링
```

---

### 11.2 고객사/브랜드 화면

기능:

```text
고객사 목록
고객사 등록
브랜드 등록
업종 설정
브랜드 필수 품목 관리
```

---

### 11.3 변수 템플릿 화면

기능:

```text
템플릿 목록
템플릿 생성
Feature 항목 추가/삭제
Target 설정
Task 설정
필수/선택 변수 설정
컬럼 매핑
파생 변수 규칙
```

---

### 11.4 학습 화면 변경

추가 필드:

```text
Workspace
Company
Brand
Model Type
Feature Template
```

기존 직접 입력 필드 중 일부는 템플릿 선택 시 자동 채움:

```text
Task
Target
Feature 목록
Excluded Features
```

---

### 11.5 모델 화면 변경

추가 필터:

```text
Workspace
Company
Brand
Model Type
Status
```

---

### 11.6 예측 화면 변경

추가 필터:

```text
Workspace
Company
Brand
Model Type
Model
Version
```

---

## 12. 개발 Phase 제안

### Phase 6-A: Workspace / Company / Brand 설계 문서

목표:

```text
현재 고도화 방향 문서화
DB/API/UI 영향 범위 정리
```

산출물:

```text
docs/workspace_feature_template_plan.md
```

---

### Phase 6-B: DB 테이블 확장

목표:

```text
workspace, company, brand, model_type, feature_template 관련 테이블 추가
기존 datasets, training_jobs, model_versions, prediction_logs 컬럼 확장
```

---

### Phase 6-C: Workspace / Company / Brand API

목표:

```text
워크스페이스, 고객사, 브랜드 CRUD API 구현
```

---

### Phase 6-D: Feature Template API

목표:

```text
Feature Template CRUD
Feature Item 관리
Column Mapping 관리
```

---

### Phase 6-E: React Workspace / Company / Brand UI

목표:

```text
프론트에서 업체/브랜드 관리 가능
```

---

### Phase 6-F: React Feature Template UI

목표:

```text
모델별 변수 템플릿 관리 화면 구현
```

---

### Phase 6-G: Dataset / Training / Model / Prediction에 Workspace 적용

목표:

```text
모든 주요 리소스를 workspace/company/brand/model_type 기준으로 관리
```

---

### Phase 6-H: 사입 예측 템플릿 PoC

목표:

```text
브랜드별 필수 품목 기반 사입 의심 탐지 템플릿 생성
샘플 데이터로 모델 학습
```

---

### Phase 6-I: 프담 Spring 연동 설계

목표:

```text
FDAM Spring 서비스에서 ML Studio 모델을 호출하는 구조 설계
```

---

## 13. 구현 시 주의사항

### 13.1 기존 MVP 호환성

기존 샘플 데모가 깨지면 안 된다.

따라서 기본 workspace를 생성한다.

```text
workspace_id: default
company_id: demo_company
brand_id: demo_brand
```

기존 데이터는 모두 default workspace에 귀속시킨다.

---

### 13.2 기존 API 호환성

기존 API는 유지한다.

```text
GET /datasets
POST /training/jobs
GET /models
POST /predict/{model_name}
```

단, 신규 필드는 선택값으로 추가한다.

```text
workspace_id optional
company_id optional
brand_id optional
model_type_code optional
template_id optional
```

기존 클라이언트는 그대로 동작해야 한다.

---

### 13.3 Production 모델 충돌 방지

앞으로 production 모델은 아래 기준으로 하나만 허용한다.

```text
workspace_id + company_id + brand_id + model_type_code + model_name
```

---

### 13.4 Feature Template 없이도 학습 가능해야 함

초기 호환성을 위해 Feature Template은 선택값으로 둔다.

```text
template_id optional
```

템플릿이 없으면 기존 방식처럼 target/task/features를 직접 입력한다.

---

### 13.5 사입 예측 표현 주의

사입 예측 결과는 “사입 적발”로 표현하면 안 된다.

권장 표현:

```text
사입 의심 패턴
비정상 구매 패턴
구매량 이상 신호
본사 물류 구매 점검 필요
```

---

## 14. 첫 PoC 추천: 사입 예측 전에 매출 하락 예측

사입 예측은 민감하고 브랜드별 기준이 복잡하다. 따라서 실제 프담 연동 PoC는 매출 하락 예측이 먼저 적합하다.

추천 순서:

```text
1. 매출 하락 예측 PoC
2. QSCV 리스크 예측 PoC
3. 사입 의심 탐지 PoC
```

다만 Feature Template 구조를 만들 때는 사입 예측까지 감당할 수 있게 설계해야 한다.

---

## 15. 최종 추천 방향

FDAM ML Studio는 앞으로 아래 개념으로 고도화한다.

```text
Workspace 기반 프랜차이즈 AI 모델 관리 플랫폼
```

핵심 구조:

```text
Workspace
→ Company
→ Brand
→ Feature Template
→ Dataset
→ Training Job
→ Model Version
→ Prediction
```

이 구조를 만들면 다음이 가능해진다.

```text
본사별 모델 관리
브랜드별 Production 모델 관리
모델별 변수 템플릿 관리
사입 예측처럼 브랜드별 기준이 필요한 모델 지원
프담 실제 데이터 연동 준비
고객사별 AI PoC 확장
```

---

## 16. CLI 작업 지시문: 다음 단계

다음 Phase를 시작할 때 CLI에 아래 지시문을 사용한다.

```text
docs/workspace_feature_template_plan.md 기준으로 Phase 6-B를 진행해줘.

단, 이번 단계에서는 DB 테이블 확장만 진행해.
API, React 화면, 학습 로직 변경은 아직 하지 마.

목표:
Workspace / Company / Brand / Model Type / Feature Template 관련 DB 테이블을 추가하고,
기존 datasets, training_jobs, model_versions, prediction_logs 테이블에
workspace_id, company_id, brand_id, model_type_code, template_id 필드를 추가한다.

기존 기능은 절대 깨지면 안 되고,
기존 데이터는 default workspace 기준으로 계속 동작해야 한다.
```

---

## 17. 현재 결정사항 요약

```text
업체별 모델 관리 필요
브랜드별 모델 관리 필요
Feature Template 관리 필요
사입 예측은 브랜드별 필수 품목 관리 필요
워크스페이스 개념 도입 추천
기존 API 호환성 유지
default workspace 제공
Phase 6은 Workspace + Feature Template 고도화로 진행
```

---

## 18. 현재 코드베이스 기준 정확한 데이터 모델 매핑

Phase 6-B에서 추가할 워크스페이스/회사/브랜드/모델 타입/템플릿 필드를 실제 코드베이스의 4개 메타데이터 dataclass와 정확하게 매핑한다. 모든 추가 필드는 `str | None = None` (선택적, 하위 호환 보장) 형태로 정의한다.

### 18.1 DatasetRecord (`src/datasets/registry.py:40`)

현재 12개 필드 → Phase 6-B 이후 18개 필드 (6개 추가)

**현재 필드 (12개):**

| # | 필드명 | 타입 | 비고 |
|---|---|---|---|
| 1 | dataset_id | str | "ds_YYYYMMDD_NNNN" |
| 2 | dataset_name | str | 사용자 노출 명 |
| 3 | source_type | str | "csv" |
| 4 | source_path | str | 원본 경로 문자열 |
| 5 | original_filename | str | 파일명 (stem + suffix) |
| 6 | file_hash | str | SHA-256 64자 |
| 7 | row_count | int | 행 수 |
| 8 | column_count | int | 컬럼 수 |
| 9 | schema_json | dict[str, str] | 컬럼명 → 타입 매핑 |
| 10 | missing_summary | dict[str, float] | 컬럼명 → 결측률 |
| 11 | created_at | str | ISO 8601 KST |
| 12 | created_by | str | 기본 "local_user" |

**Phase 6-B 추가 필드 (6개):**

```python
workspace_id: str | None = None      # 소속 워크스페이스
company_id:   str | None = None      # 소속 고객사 (Company)
brand_id:     str | None = None      # 소속 브랜드 (Company 하위)
dataset_type: str | None = None      # 원천 데이터 종류 (예: "sales_daily", "po_history")
model_type_code: str | None = None   # 어떤 모델 타입을 위한 데이터인지
template_id:  str | None = None      # 어떤 Feature Template을 사용했는지
```

직렬화는 기존과 동일하게 `asdict(record)` / `DatasetRecord(**raw)` 패턴을 유지한다.

### 18.2 ModelRecord (`src/registry/model_registry.py:37`)

현재 11개 필드 → Phase 6-B 이후 16개 필드 (5개 추가)

**현재 필드 (11개):**

| # | 필드명 | 타입 | 비고 |
|---|---|---|---|
| 1 | model_name | str | 모델 식별자 |
| 2 | version | str | "v1", "v2", ... |
| 3 | task | str | classification/regression/anomaly |
| 4 | algorithm | str | "random_forest" 등 |
| 5 | status | str | experiment/staging/production/archived |
| 6 | model_dir | str | 아티팩트 절대경로 |
| 7 | primary_metric | str | 1순위 지표명 |
| 8 | primary_value | float | 1순위 지표값 |
| 9 | created_at | str | ISO 8601 KST |
| 10 | metrics | dict | `field(default_factory=dict)` |
| 11 | feature_schema | dict | `field(default_factory=dict)` |

**Phase 6-B 추가 필드 (5개):**

```python
workspace_id: str | None = None
company_id:   str | None = None
brand_id:     str | None = None
model_type_code: str | None = None   # 매출 하락 예측 / 사입 리스크 등
template_id:  str | None = None      # 학습에 사용한 Feature Template
```

### 18.3 TrainingJobRecord (`src/jobs/job_registry.py:45`)

현재 17개 필드 → Phase 6-B 이후 22개 필드 (5개 추가)

**현재 필드 (17개):**

| # | 필드명 | 타입 | 비고 |
|---|---|---|---|
| 1 | job_id | str | "tj_YYYYMMDD_NNNN" |
| 2 | dataset_id | str | FK 대상 (datasets.dataset_id, RESTRICT) |
| 3 | model_name | str | 사용자 지정 모델명 |
| 4 | task | str | classification/regression/anomaly |
| 5 | target | str \| None | 타겟 컬럼 |
| 6 | selected_models | list[str] | 후보 모델 키 |
| 7 | primary_metric | str \| None | 비교용 지표 |
| 8 | threshold | float | 분류 임계값 |
| 9 | promote | bool | production 즉시 승격 여부 |
| 10 | status | str | pending/running/success/failed |
| 11 | created_at | str | 생성 시각 |
| 12 | started_at | str \| None | 실행 시작 시각 |
| 13 | finished_at | str \| None | 종료 시각 |
| 14 | error_message | str \| None | 실패 메시지 |
| 15 | result_model_name | str \| None | 결과 모델명 |
| 16 | result_version | str \| None | 결과 버전 |
| 17 | metrics_summary | dict \| None | 최고 모델 지표 요약 |

**Phase 6-B 추가 필드 (5개):**

```python
workspace_id:    str | None = None
company_id:      str | None = None
brand_id:        str | None = None
model_type_code: str | None = None
template_id:     str | None = None
```

### 18.4 PredictionLogEntry (`src/serving/prediction_logger.py:47`)

현재 10개 필드 → Phase 6-B 이후 14개 필드 (4개 추가)

**현재 필드 (10개):**

| # | 필드명 | 타입 | 비고 |
|---|---|---|---|
| 1 | request_id | str | "req_YYYYMMDD_HHMMSS_NNNNNN" |
| 2 | model_name | str | 추론 시점 모델명 |
| 3 | version | str | 추론 시점 버전 |
| 4 | input_hash | str | SHA-256[:16] |
| 5 | prediction | Any | 원본 예측값 (int/float) |
| 6 | probability | float \| None | 분류 양성 확률 |
| 7 | score | float \| None | 이상치 점수 |
| 8 | predicted_at | str | ISO 8601 KST |
| 9 | caller | str | 호출자 식별자 |
| 10 | latency_ms | float | 추론 지연시간 |

**Phase 6-B 추가 필드 (4개):**

```python
workspace_id:    str | None = None
company_id:      str | None = None
brand_id:        str | None = None
model_type_code: str | None = None
```

`template_id`는 prediction log에 추가하지 않는다. 예측 시점에는 모델만 알면 충분하며, 어떤 템플릿으로 학습했는지는 ModelRecord.template_id에서 역추적 가능하다.

### 18.5 공통 원칙

```text
- 모든 추가 필드의 기본값: str | None = None
- 기존 JSON 파일에 없는 키 → dataclass **raw 언팩 시 None 자동 할당 (기존 데이터 무결성 보장)
- DB 컬럼은 모두 NULL 허용 (nullable=True)
- API 응답에서 None 노출 여부는 Phase 6-D에서 결정
- JSON ↔ dataclass 왕복에서 데이터 손실/오류 없음
```

---

## 19. PostgreSQL ORM 현행 구조와 충돌 검토

### 19.1 ModelVersionORM 부분 유일 인덱스 현황

`src/db/models/model_version.py:107-112`에 다음 주석이 있다:

```python
# NOTE: The partial unique index "only one production per model_name"
# cannot be expressed in SQLAlchemy __table_args__ portably for SQLite.
# It is added explicitly in the Alembic migration for PostgreSQL:
#   CREATE UNIQUE INDEX uq_one_production_per_model
#       ON model_versions (model_name) WHERE status = 'production';
# The business rule is also enforced in promote_to_production() logic.
```

**중요한 사실**: 위 주석은 "Alembic 마이그레이션에서 추가될 것"이라 하지만, 실제 현재 유일하게 존재하는 마이그레이션 파일 (`alembic/versions/84365ed6a786_create_initial_tables.py`)에는 해당 DDL이 포함되어 있지 않다. 즉, `uq_one_production_per_model` 인덱스는 어느 환경에도 실제로 생성된 적이 없다.

### 19.2 Phase 6-B에서의 인덱스 정책

기존 단일-컬럼 부분 유일 인덱스는 실재하지 않으며, Phase 6-B에서 다음 순서로 처리한다:

1. **방어적 DROP**: `DROP INDEX IF EXISTS uq_one_production_per_model` (PostgreSQL 전용) — 혹시 수동으로 생성한 환경이 있을 경우를 대비.
2. **신규 복합 인덱스 생성**:

```sql
CREATE UNIQUE INDEX uq_production_per_brand
    ON model_versions (company_id, brand_id, model_type_code, model_name)
    WHERE status = 'production';
```

이 인덱스가 Phase 6 이후의 실질적인 "production 유일성" 제약이다. 회사별/브랜드별/모델 타입별로 production 모델을 1개씩만 허용한다.

Phase 6-B에서 `model_version.py:107-112` 주석도 새 인덱스를 가리키도록 갱신한다.

### 19.3 SQLite 부분 유일 인덱스 비호환성

기존 코드베이스 주석에 명시된 것과 동일한 제약이 신규 인덱스에도 적용된다.

```text
- SQLAlchemy Index() 구문으로는 dialect 간 호환되게 WHERE 절을 표현할 수 없음
- uq_production_per_brand도 Alembic 마이그레이션에서 dialect 분기로 추가 (PostgreSQL 전용)
- SQLite 테스트 환경: 인덱스 미생성, promote_to_production() 로직에 코드 레벨 검증 추가
```

### 19.4 FK 정책 — 신규 테이블에도 동일 원칙 적용

기존 코드베이스 FK 정책:

```text
- prediction_logs → model_versions: FK 없음 ("logs outlive model versions")
- training_jobs → datasets: FK 있음 (ondelete='RESTRICT') — 강결합 의도적 선택
- 나머지 테이블 간: FK 없음 (메타데이터 분리, 이식성 우선)
```

**Phase 6-B 신규 테이블 8개: 모두 FK 없음** (기존 정책 준수)

| 신규 테이블 | 논리 부모 | FK 채택 여부 | 사유 |
|---|---|---|---|
| workspaces | — | — | 최상위 |
| companies | workspaces | ❌ | 기존 메타 분리 정책 |
| brands | companies | ❌ | 동일 |
| model_types | — | — | 마스터 코드 |
| feature_templates | companies, brands, model_types | ❌ | 동일 |
| feature_template_items | feature_templates | ❌ | 동일 |
| feature_column_mappings | feature_templates | ❌ | 동일 |
| brand_required_items | brands | ❌ | 동일 |

기존 4개 테이블에 추가하는 `workspace_id`, `company_id`, `brand_id`, `model_type_code`, `template_id` 컬럼도 FK 없음.

### 19.5 JSON 백엔드 영향

```text
- 기존 JSON 파일: 새 필드 없음
- dataclass **raw 언팩 시: 없는 키 → None (dataclass 기본값 작동)
- JSON ↔ dataclass 왕복: 데이터 손실 없음
- API 레이어: None → "default" fallback (Section 21 참조)
- ORM 변경은 STORAGE_BACKEND=json 사용자에게 영향 없음
```

---

## 20. 기존 API 호환성 유지 전략

### 20.1 요청 스키마

신규 필드는 모두 `Optional[str] = None`. 기존 클라이언트가 보내지 않으면 서버에서 자동으로 "default" 대체.

영향 받는 요청 스키마:

```text
src/api/schemas/training.py  → TrainingJobRequest: 5개 필드 추가 (Optional)
src/api/routers/datasets.py  → upload Form: 6개 Form 파라미터 추가 (Optional)
src/api/routers/predictions.py → PredictRequest: 선택적 (caller 필드로 대체 가능)
```

### 20.2 응답 스키마

기존 응답 스키마 **완전 유지**. 새 필드는 필요한 경우에만 `Optional[str] = None`으로 추가. 기존 응답 키 순서/이름/타입 변경 없음.

### 20.3 엔드포인트 경로 및 동작

다음 엔드포인트는 경로/메서드/현행 동작 모두 **불변**:

```text
POST /datasets/upload
GET  /datasets, /datasets/{id}, /datasets/{id}/preview
POST /training/jobs, GET /training/jobs, GET /training/jobs/{id}
GET  /models, /models/{name}, /models/{name}/{version}
POST /models/{name}/{version}/promote
POST /models/{name}/{version}/archive
POST /predict/{model_name}, POST /predict/{model_name}/batch
GET  /predict/outputs/{filename}
```

### 20.4 GET 엔드포인트 필터 파라미터

다음 선택 쿼리 파라미터를 GET 엔드포인트에 추가:

```
?workspace_id=&company_id=&brand_id=&model_type_code=
```

미지정 시 전체 결과 반환 (현행 동작 보존). 영향 엔드포인트: `/datasets`, `/training/jobs`, `/models`, `/models/{model_name}`.

### 20.5 버전 정책

```text
- 모든 변경: additive-only (필드 추가만, 제거/변경 없음)
- no version bump — /v1/ 경로 prefix 불요
- OpenAPI 스키마: patch 단위 증분 권장
```

---

## 21. Default Workspace / Demo Company / Demo Brand 전략

### 21.1 시드 레코드 (Alembic 마이그레이션에 포함)

```sql
INSERT INTO workspaces (workspace_id, workspace_name) VALUES ('default', '기본 워크스페이스');
INSERT INTO companies (company_id, workspace_id, company_name) VALUES ('demo_company', 'default', '데모 고객사');
INSERT INTO brands (brand_id, company_id, brand_name) VALUES ('demo_brand', 'demo_company', '데모 브랜드');
INSERT INTO model_types (model_type_code, model_type_name) VALUES
    ('sales_drop_prediction', '매출 하락 예측'),
    ('procurement_risk',      '사입 리스크 예측'),
    ('qscv_risk',             'QSCV 리스크 예측'),
    ('sales_forecast',        '매출 예측'),
    ('closure_risk',          '폐점 리스크 예측');
```

### 21.2 기존 행에 대한 backfill

```sql
UPDATE datasets        SET workspace_id='default', company_id='demo_company', brand_id='demo_brand' WHERE workspace_id IS NULL;
UPDATE training_jobs   SET workspace_id='default', company_id='demo_company', brand_id='demo_brand' WHERE workspace_id IS NULL;
UPDATE model_versions  SET workspace_id='default', company_id='demo_company', brand_id='demo_brand' WHERE workspace_id IS NULL;
UPDATE prediction_logs SET workspace_id='default', company_id='demo_company', brand_id='demo_brand' WHERE workspace_id IS NULL;
```

**순서 중요**: backfill은 반드시 `uq_production_per_brand` 인덱스 생성보다 **먼저** 수행한다 (NULL 값이 인덱스에 들어가면 부정확한 동작 가능).

### 21.3 JSON 백엔드 동작

```text
- 기존 JSON 파일: 새 필드 없음 → dataclass 기본값 None 할당
- API 레이어: None → "default" fallback 처리 (Phase 6-C에서 정규화)
- 신규 POST 요청: workspace_id 미지정 시 서버가 "default" 채워 저장
```

### 21.4 신규 레코드 기본값 주입 위치

```text
1순위: Pydantic Request 모델의 validator (빈 값 → "default")
2순위: Repository 레이어 save() 진입 시 None → "default"
React 클라이언트: Phase 6-E~6-F Workspace selector 추가 후 명시적 전송
```

---

## 22. Phase 6-B에서 수행할 Alembic 마이그레이션 작업 목록

마이그레이션 파일명 제안: `phase6b_workspace_feature_template`

### 22.1 Upgrade 단계 (순서 엄수)

```text
[ 신규 테이블 ]
 1. CREATE TABLE workspaces            (workspace_id PK, workspace_name, description, created_at, updated_at)
 2. CREATE TABLE companies             (company_id PK, workspace_id, company_name, business_type, created_at, updated_at)
 3. CREATE TABLE brands                (brand_id PK, company_id, brand_name, industry_type, created_at, updated_at)
 4. CREATE TABLE model_types           (model_type_code PK, model_type_name, description, created_at, updated_at)
 5. CREATE TABLE feature_templates     (template_id PK, company_id, brand_id, model_type_code, template_name, task, target_column, scope_type, description, created_at, updated_at)
 6. CREATE TABLE feature_template_items(id PK, template_id, feature_name, feature_group, feature_type, required_yn, default_value, description, sort_order, created_at, updated_at)
 7. CREATE TABLE feature_column_mappings(id PK, template_id, dataset_id, standard_feature_name, source_column_name, transform_rule JSONB, created_at, updated_at)
 8. CREATE TABLE brand_required_items  (id PK, company_id, brand_id, item_code, item_name, item_role, required_yn, unit, created_at, updated_at)

[ 기존 테이블 컬럼 추가 — 모두 VARCHAR(64) NULLABLE ]
 9. ALTER TABLE datasets        ADD COLUMN workspace_id, company_id, brand_id, dataset_type, model_type_code, template_id
10. ALTER TABLE training_jobs   ADD COLUMN workspace_id, company_id, brand_id, model_type_code, template_id
11. ALTER TABLE model_versions  ADD COLUMN workspace_id, company_id, brand_id, model_type_code, template_id
12. ALTER TABLE prediction_logs ADD COLUMN workspace_id, company_id, brand_id, model_type_code

[ 시드 데이터 ]
13. INSERT INTO workspaces  ('default', '기본 워크스페이스')
14. INSERT INTO companies   ('demo_company', 'default', '데모 고객사')
15. INSERT INTO brands      ('demo_brand', 'demo_company', '데모 브랜드')
16. INSERT INTO model_types (5개 마스터 코드: sales_drop_prediction, procurement_risk, qscv_risk, sales_forecast, closure_risk)

[ 기존 행 backfill ]
17. UPDATE datasets        WHERE workspace_id IS NULL
18. UPDATE training_jobs   WHERE workspace_id IS NULL
19. UPDATE model_versions  WHERE workspace_id IS NULL
20. UPDATE prediction_logs WHERE workspace_id IS NULL

[ 인덱스 정리 및 신규 생성 ]
21. DROP INDEX IF EXISTS uq_one_production_per_model  (방어적, PostgreSQL 전용)
22. CREATE UNIQUE INDEX uq_production_per_brand ON model_versions(company_id, brand_id, model_type_code, model_name) WHERE status='production'  (PostgreSQL 전용, dialect 분기)
23. CREATE INDEX ix_datasets_workspace         ON datasets(workspace_id)
24. CREATE INDEX ix_datasets_company_brand     ON datasets(company_id, brand_id)
25. CREATE INDEX ix_training_jobs_workspace    ON training_jobs(workspace_id)
26. CREATE INDEX ix_training_jobs_company_brand ON training_jobs(company_id, brand_id)
27. CREATE INDEX ix_model_versions_workspace   ON model_versions(workspace_id)
28. CREATE INDEX ix_model_versions_company_brand_type ON model_versions(company_id, brand_id, model_type_code)
29. CREATE INDEX ix_prediction_logs_workspace  ON prediction_logs(workspace_id)
30. CREATE INDEX ix_prediction_logs_company_brand ON prediction_logs(company_id, brand_id)
```

**순서 불변식**: 신규 컬럼 추가(9~12) → 시드 INSERT(13~16) → backfill UPDATE(17~20) → 인덱스 생성(21~30)

backfill이 인덱스 생성보다 반드시 먼저인 이유: `uq_production_per_brand`가 NULL workspace 값에 대해 부정확하게 동작하는 것을 방지.

### 22.2 Downgrade 단계 (역순)

```text
 1. DROP INDEX ix_prediction_logs_company_brand
 2. DROP INDEX ix_prediction_logs_workspace
 3. DROP INDEX ix_model_versions_company_brand_type
 4. DROP INDEX ix_model_versions_workspace
 5. DROP INDEX ix_training_jobs_company_brand
 6. DROP INDEX ix_training_jobs_workspace
 7. DROP INDEX ix_datasets_company_brand
 8. DROP INDEX ix_datasets_workspace
 9. DROP INDEX IF EXISTS uq_production_per_brand
10. (uq_one_production_per_model 복원 생략 — 이전에도 실재한 환경 없음)
11. DROP COLUMN prediction_logs.{workspace_id, company_id, brand_id, model_type_code}
12. DROP COLUMN model_versions.{workspace_id, company_id, brand_id, model_type_code, template_id}
13. DROP COLUMN training_jobs.{workspace_id, company_id, brand_id, model_type_code, template_id}
14. DROP COLUMN datasets.{workspace_id, company_id, brand_id, dataset_type, model_type_code, template_id}
15. DROP TABLE brand_required_items
16. DROP TABLE feature_column_mappings
17. DROP TABLE feature_template_items
18. DROP TABLE feature_templates
19. DROP TABLE model_types
20. DROP TABLE brands
21. DROP TABLE companies
22. DROP TABLE workspaces
```

SQLite 지원: DROP COLUMN은 SQLAlchemy `batch_alter_table()` context 사용 필요.

---

## 23. 위험 요소 및 롤백 전략

| # | 위험 요소 | 영향 | 완화 방안 |
|---|---|---|---|
| 1 | backfill UPDATE가 인덱스 생성보다 늦게 수행됨 | NULL workspace_id가 production 유일 인덱스에 포함되어 기존 production 모델 승격이 실패할 수 있음 | 마이그레이션 순서 엄수 (Section 22.1 스텝 17~20 이후 스텝 22) |
| 2 | dataclass 기본값 `None`을 누락하고 필드만 추가 | 기존 JSON 파일 load 시 `TypeError: __init__() missing required argument` | 모든 추가 필드에 반드시 `= None` 기본값 설정. Phase 6-C 작업 전 단위 테스트 추가 |
| 3 | 기존 production 모델 데이터가 신규 유일 인덱스 위반 | 마이그레이션 실패 (PostgreSQL 트랜잭션 자동 롤백) | backfill 이후 인덱스 생성 전, 충돌 여부 미리 검사: `SELECT company_id, brand_id, model_type_code, model_name, COUNT(*) FROM model_versions WHERE status='production' GROUP BY 1,2,3,4 HAVING COUNT(*) > 1` |
| 4 | SQLite 테스트 DB에서 부분 유일 인덱스 미생성 | 테스트 환경에서 production 유일성 미검증 | promote_to_production() 로직에 코드 레벨 검증 추가 (Phase 6-B 코드 변경 범위) |
| 5 | JSON 백엔드 사용자: 새 필드 JSON 직렬화 시 `None` 노출 | 응답에 `null` 값 포함 — 기존 클라이언트가 예상치 못한 키 처리 실패 가능 | API 응답에서 `None` 필드는 `exclude_none=True` 또는 별도 직렬화 처리 (Phase 6-D에서 결정) |
| 6 | Alembic 마이그레이션 SQLite에서 컬럼 추가 문법 오류 | `ALTER TABLE ... ADD COLUMN`은 SQLite에서 제한적으로 지원 | SQLAlchemy `batch_alter_table()` context 사용 (기존 마이그레이션과 동일 패턴) |
| 7 | 기존 203+ 테스트 중 일부가 새 dataclass 필드로 인해 실패 | 테스트 격리 환경에서 `TypeError` 또는 fixture mismatch | Phase 6-C에서 모든 테스트를 새 필드 포함 fixture로 업데이트 |

### 23.1 롤백 절차

```text
1. PostgreSQL: alembic downgrade -1 (트랜잭션 자동 롤백 — 신규 테이블/컬럼만 제거)
2. SQLite 로컬: alembic downgrade -1 (batch_alter_table 역순 수행)
3. 데이터 손실 없음: 기존 4개 테이블의 기본 컬럼은 건드리지 않음
4. JSON 백엔드 사용자: 마이그레이션 관계없음 (JSON 파일 직접 수정 불필요)
5. 비상 시: 신규 테이블 DROP + 추가 컬럼 DROP만으로 원상 복구 가능
```

---

## 24. 영향 범위 매트릭스 (Phase별 × Layer별)

각 Phase에서 어떤 레이어가 변경되는지 전체 그림을 한눈에 파악한다.

| Phase | DB (ORM/Alembic) | API (FastAPI) | Repository | CLI | React | Docker | 테스트 |
|---|---|---|---|---|---|---|---|
| **6-A** | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **6-B** | ✅ 신규 8테이블 + 기존 4테이블 컬럼 확장 + 인덱스 | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ 마이그레이션 smoke test |
| **6-C** | ❌ | ✅ 신규 3 라우터 (workspace, company, model_type) | ✅ 신규 8 Repo (JSON+PG) | ❌ | ❌ | ❌ | ✅ CRUD API 테스트 |
| **6-D** | ❌ | ✅ 신규 1 라우터 (feature_template + items + mappings) | ✅ FeatureTemplate Repo | ❌ | ❌ | ❌ | ✅ Template CRUD 테스트 |
| **6-E** | ❌ | ❌ | ❌ | ❌ | ✅ 신규 페이지 (workspace, company/brand) + Sidebar WorkspaceSwitcher | ❌ | ⚠️ 선택적 |
| **6-F** | ❌ | ❌ | ❌ | ❌ | ✅ 신규 페이지 (feature-templates) | ❌ | ⚠️ 선택적 |
| **6-G** | ❌ | ✅ 기존 4 라우터에 optional 필드 + 필터 파라미터 추가 | ✅ 기존 4 Repo 업데이트 (workspace 필터) | ⚠️ predict/train에 선택 인수 추가 | ✅ Training Form + Model 화면 workspace 필터 추가 | ❌ | ✅ 기존 API 호환성 회귀 테스트 |
| **6-H** | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ 샘플 데이터 학습 테스트 |
| **6-I** | ❌ | ❌ | ❌ | ❌ | ❌ | ⚠️ Spring 연동 환경 설정 | ❌ |

**범례**:

```text
✅ 해당 Phase에서 반드시 변경
⚠️ 선택적 또는 부분 변경
❌ 변경 없음
```

**병렬 실행 가능 Phase 쌍**:

```text
6-C + 6-D   → 각각 독립적 신규 API (의존성 없음)
6-E + 6-F   → 각각 독립적 신규 UI 페이지 (의존성 없음)
```

**선행 관계**:

```text
6-B → 모든 후속 Phase (DB 없이 API/UI 불가)
6-C, 6-D → 6-G (Workspace 적용 전 API 준비 필요)
6-E, 6-F → 6-G (UI에서 Workspace 선택 후 기존 화면에 필터 연결)
6-G → 6-H (사입 PoC는 Workspace 구조 완성 후)
```

---

## Phase 6-F 구현 노트 (완료)

### 개요

React Feature Template 관리 UI를 `/feature-templates` 경로에 구현했다.
Phase 6-D에서 만든 14개 백엔드 API를 그대로 사용하며, 기존 화면(Dataset/Training/Model/Prediction)에는 영향이 없다.

### 생성된 파일 목록

| 파일 | 설명 |
|------|------|
| `frontend/src/entities/featureTemplate/model/types.ts` | FeatureTemplate, Item, Mapping, AutoMap 타입 정의 |
| `frontend/src/entities/featureTemplate/api/featureTemplateApi.ts` | 14개 API 함수 (axios 래퍼) |
| `frontend/src/features/featureTemplates/hooks/useFeatureTemplates.ts` | 14개 TanStack Query 훅 |
| `frontend/src/pages/featureTemplates/FeatureTemplatesPage.tsx` | 메인 페이지 컴포넌트 |
| `frontend/src/pages/featureTemplates/FeatureTemplatesPage.module.css` | Toss 스타일 CSS 모듈 |

### 수정된 파일 목록

| 파일 | 수정 내용 |
|------|-----------|
| `frontend/src/app/router.tsx` | `/feature-templates` lazy import + Route 추가 |
| `frontend/src/widgets/sidebar/Sidebar.tsx` | `📋 변수 템플릿` 메뉴 항목 추가, 버전 Phase 6-F 업데이트 |
| `README.md` | 로드맵 Phase 6-F 완료 표시, 라우팅 테이블 업데이트 |
| `docs/workspace_feature_template_plan.md` | Phase 6-F 구현 노트 추가 |

### 화면 구조

```
/feature-templates
├── 좌측 패널 (320px 고정)
│   ├── 템플릿 목록 (클릭 시 우측 패널 활성화)
│   └── 인라인 생성 폼 (template_id, template_name, task, scope, target_column, description)
└── 우측 패널 (flex 1fr)
    ├── 템플릿 메타 카드 (수정/삭제 버튼)
    └── 탭
        ├── 📋 변수 항목 탭
        │   ├── 변수 항목 목록 (sort_order 순, required * 표시, feature_type 컬러 칩)
        │   └── 인라인 추가/수정/삭제 폼
        └── 🔗 컬럼 매핑 탭
            ├── 🪄 자동 매핑 섹션 (CSV 컬럼 텍스트 입력 → auto-map API 호출 → 결과 표시)
            ├── 매핑 목록 (표준 변수명 → CSV 컬럼명)
            └── 인라인 추가/수정/삭제 폼
```

### 사용 API 목록

| 기능 | 메서드 | 경로 |
|------|--------|------|
| 템플릿 목록 조회 | GET | /feature-templates |
| 템플릿 생성 | POST | /feature-templates |
| 템플릿 수정 | PUT | /feature-templates/{id} |
| 템플릿 삭제 | DELETE | /feature-templates/{id} |
| 변수 항목 목록 조회 | GET | /feature-templates/{id}/items |
| 변수 항목 생성 | POST | /feature-templates/{id}/items |
| 변수 항목 수정 | PUT | /feature-templates/{id}/items/{item_id} |
| 변수 항목 삭제 | DELETE | /feature-templates/{id}/items/{item_id} |
| 컬럼 매핑 목록 조회 | GET | /feature-templates/{id}/mappings |
| 컬럼 매핑 생성 | POST | /feature-templates/{id}/mappings |
| 컬럼 매핑 수정 | PUT | /feature-templates/{id}/mappings/{mapping_id} |
| 컬럼 매핑 삭제 | DELETE | /feature-templates/{id}/mappings/{mapping_id} |
| 자동 매핑 실행 | POST | /feature-templates/{id}/auto-map |

### 구현 원칙

- **기존 API 무수정**: Phase 6-D 백엔드 API를 그대로 사용
- **Workspace 재사용**: `getSelectedWorkspaceId()` from WorkspaceSwitcher로 생성 시 workspace_id 기본값 적용
- **기존 화면 영향 없음**: Dataset/Training/Model/Prediction 화면 코드 미수정
- **Training Template 선택 미구현**: Phase 6-G에서 진행
- **Toss 스타일 유지**: CompaniesPage/WorkspacePage 패턴을 그대로 따름

### 검증 항목

- [x] `npm run build` 통과 (TypeScript 에러 없음)
- [x] `/feature-templates` 라우팅 정상
- [x] 템플릿 목록 조회
- [x] 템플릿 생성/수정/삭제
- [x] Feature Item 추가/수정/삭제
- [x] Column Mapping 추가/수정/삭제
- [x] Auto-map 실행 (결과 카드 표시)
- [x] 기존 화면 영향 없음
- [x] `ruff check src tests` 통과

### Phase 6-G에서 할 일

- Training 화면에 Feature Template 선택 UI 추가
- 선택한 template_id를 학습 Job 생성 시 전달
- 데이터셋 업로드 시 template의 feature_items 기반 컬럼 검증
- Workspace 필터를 Dataset/Training/Model/Prediction 화면에 적용 (선택적)

---

## Phase 6-G 구현 노트 (완료)

### 개요

기존 Dataset / Training / Model 흐름에 Workspace / Company / Brand / ModelType / FeatureTemplate 컨텍스트를 선택적으로 연결했다.
기존 API 응답 구조는 변경하지 않았으며, workspace 없이도 기존 방식 그대로 동작한다.

### 변경 원칙

- 모든 신규 필드는 `Optional` (백엔드 dataclass에서 `field(default=None)`)
- 기존 JSON 파일 (datasets.json, training_jobs.json, model_registry.json)은 그대로 로드 가능
- 기존 API 요청에 새 필드를 보내지 않아도 완벽하게 동작

### 변경된 백엔드 파일

| 파일 | 변경 내용 |
|------|-----------|
| `src/datasets/registry.py` | `DatasetRecord`에 6개 optional 필드 추가; `register_dataset()`에 context kwargs 추가 |
| `src/jobs/job_registry.py` | `TrainingJobRecord`에 5개 optional 필드 추가; `create_job()`에 context kwargs 추가 |
| `src/registry/model_registry.py` | `ModelRecord`에 6개 optional 필드 추가 |
| `src/registry/model_saver.py` | `save_model()`에 context kwargs 추가; `ModelRecord` 생성 시 전달 |
| `src/api/schemas/datasets.py` | `DatasetListItemResponse`, `DatasetDetailResponse`에 optional 필드 추가 |
| `src/api/schemas/training.py` | `TrainingJobRequest`, `TrainingJobDetailResponse`에 optional 필드 추가 |
| `src/api/routers/datasets.py` | `upload_dataset()`에 optional Form 필드 추가; `_record_to_list_item()` 업데이트 |
| `src/api/services/training_service.py` | `create_job()`, `save_model()` 호출 시 context 전달 |
| `src/repositories/json/dataset_json_repo.py` | `register()` 서명 업데이트 |
| `src/repositories/json/training_job_json_repo.py` | `create_job()` 서명 업데이트 |
| `src/repositories/dataset_repo.py` | Protocol `register()` 서명 업데이트 |
| `src/repositories/training_job_repo.py` | Protocol `create_job()` 서명 업데이트 |
| `src/repositories/postgres/dataset_pg_repo.py` | `register()` 서명 + `_orm_to_record()` 업데이트 |
| `src/repositories/postgres/training_job_pg_repo.py` | `create_job()` 서명 + `_orm_to_record()` 업데이트 |

### 변경된 프론트엔드 파일

| 파일 | 변경 내용 |
|------|-----------|
| `frontend/src/entities/dataset/model/types.ts` | `DatasetContextFields` interface 추가; `DatasetListItem` + `UploadPayload` 확장 |
| `frontend/src/entities/dataset/api/datasetApi.ts` | `uploadDataset()` - optional context fields를 FormData에 추가 |
| `frontend/src/entities/training/model/types.ts` | `TrainingJobRequest`, `TrainingJobDetail`에 optional context 필드 추가 |
| `frontend/src/features/datasets/ui/DatasetUploadModal.tsx` | 워크스페이스/템플릿 선택 collapsible 섹션 추가 (기본값: 현재 워크스페이스) |
| `frontend/src/features/datasets/ui/DatasetUploadModal.module.css` | context 섹션 CSS 추가 |
| `frontend/src/features/training/ui/TrainingJobForm.tsx` | Feature Template selector 추가; 선택 시 task/target 자동 채움; feature items 안내 표시 |
| `frontend/src/features/training/ui/TrainingJobForm.module.css` | template hint CSS 추가 |
| `frontend/src/pages/datasets/DatasetsPage.tsx` | 데이터셋 카드에 workspace/template/model_type 배지 표시 |
| `frontend/src/pages/datasets/DatasetsPage.module.css` | context badge CSS 추가 |

### 추가된 테스트

| 테스트 | 설명 |
|--------|------|
| `test_upload_with_workspace_id` | workspace_id + template_id로 업로드 시 응답에 포함 확인 |
| `test_upload_without_workspace_still_works` | 기존 방식 (workspace 없음) 정상 동작 확인 (backward compat) |
| `test_list_datasets_includes_context_fields` | 목록 응답에 context 필드 포함 확인 |
| `test_training_request_accepts_workspace_context` | Training API가 workspace/template 필드 허용 확인 |
| `test_training_without_context_still_works` | 기존 방식 학습 요청 정상 동작 확인 (backward compat) |

### 검증 항목

- [x] `ruff check src tests` 통과
- [x] `npm run build` 통과 (TypeScript 에러 없음)
- [x] 신규 테스트 5개 통과
- [x] 기존 API 테스트 101개 통과 (regression 없음)
- [x] 기존 repository/dataset 테스트 110개 통과
- [x] Dataset upload — workspace 없이 동작
- [x] Dataset upload — workspace_id + template_id 포함 시 응답에 반영
- [x] Training form — Feature Template 선택 시 task/target 자동 채움
- [x] Training form — template 없이 기존 방식 그대로 동작
- [x] Dataset 카드 — workspace/template 배지 표시 (있을 때만)

### Phase 6-H에서 할 일

- 사입 예측 PoC (브랜드별 필수 품목 기반)
- 브랜드 필수 품목(brand_required_items)을 활용한 사입 예측 파이프라인
- FDAM Spring 서비스 연동 준비

---

## Phase 6-H 구현 노트 (완료)

### 개요

브랜드별 필수 품목 기반 **사입 의심 패턴 탐지** PoC를 구현했다.
기존 Dataset / Training / Model / Prediction 흐름을 그대로 활용하며,
Feature Template과 Workspace 구조로 브랜드별 모델 관리 가능성을 시연한다.

> **중요**: 모든 예측 결과는 "사입 확정"이 아닌 "본사 물류 구매 점검 필요 신호"다.

### 생성된 파일 목록

| 파일 | 설명 |
|------|------|
| `data/samples/sample_procurement_risk.csv` | 사입 의심 탐지 샘플 데이터 (500행 × 21컬럼, ~14% 양성) |
| `data/samples/generate_samples.py` | `generate_procurement_risk()` 함수 추가 |
| `data/fixtures/procurement_risk_template.json` | Feature Template + Feature Items + Brand Required Items 픽스처 |
| `scripts/setup_poc_fixtures.py` | API를 통한 Feature Template/Items 생성 스크립트 |
| `docs/procurement_risk_poc.md` | PoC 전체 가이드 문서 (목적, 컬럼 설명, 학습/예측 방법, 해석 기준) |

### 수정된 파일 목록

| 파일 | 수정 내용 |
|------|-----------|
| `tests/test_datasets.py` | Phase 6-H 샘플 CSV 테스트 5개 추가 |
| `README.md` | Phase 6-H 완료 표시, PoC 사용법 섹션 추가 |
| `docs/workspace_feature_template_plan.md` | Phase 6-H 구현 노트 추가 |

### 샘플 데이터 특성

- **행 수**: 500행 (UTF-8 BOM 인코딩)
- **컬럼 수**: 21개
- **양성(사입 의심) 비율**: ~14% (70행)
- **레이블 생성 방식**: 두 집단 생성 (정상 87% + 의심 13%), 의심 집단에서 90% label=1 부여
- **의심 신호**: purchase_to_sales_ratio < 0.20, required_item_missing_count >= 2, purchase_gap_rate < -0.35

### Feature Template 구성

```
template_id:      procurement_risk_template
template_name:    사입 의심 패턴 탐지 템플릿
model_type_code:  procurement_risk
task:             classification
target_column:    procurement_risk_label
scope_type:       brand
```

**필수 변수 7개**: pos_sales_amount, logistics_purchase_amount, purchase_to_sales_ratio,
purchase_ratio_vs_brand_avg, required_item_missing_count, expected_purchase_qty, purchase_gap_rate

**선택 변수 9개**: main_item_purchase_qty, main_item_sales_ratio, pos_sales_growth_rate,
purchase_growth_rate, menu_sales_count, qscv_score, cs_count, region, store_type

### 브랜드 필수 품목 (치킨 브랜드 B001_A브랜드 기준)

| 품목 | 역할 | 필수 여부 |
|------|------|-----------|
| 닭고기 (CHKN-001) | 주재료 | ✅ 필수 |
| 튀김유 (OIL-001) | 주재료 | ✅ 필수 |
| 치킨무 (SIDE-001) | 부재료 | ✅ 필수 |
| 포장박스 (PKG-001) | 포장재 | ✅ 필수 |
| 시그니처 소스 (SAUCE-001) | 소스 | ✅ 필수 |
| 콜라(브랜드) (SIDE-002) | 음료 | 선택 |

### 테스트 결과

| 테스트 | 결과 |
|--------|------|
| `test_load_csv_procurement_risk_sample` | ✅ |
| `test_procurement_risk_label_distribution` | ✅ (양성 14%) |
| `test_procurement_risk_bom_encoding` | ✅ |
| `test_procurement_risk_feature_ranges` | ✅ |
| `test_procurement_risk_risk_stores_lower_ratio` | ✅ |
| `test_procurement_risk_upload_via_api` | ✅ |

### 표현 원칙

| 금지 표현 | 권장 표현 |
|-----------|-----------|
| 사입 확정 | 사입 의심 패턴 |
| 사입 적발 | 본사 물류 구매 점검 필요 |
| 불법 사입 | 비정상 구매 패턴 가능성 |

### Phase 6-I에서 할 일

- FDAM Spring 서비스 연동 설계
- FDAM ML Studio 모델을 Spring 서비스에서 호출하는 구조 구현
- REST API 인터페이스 및 인증 방식 설계
