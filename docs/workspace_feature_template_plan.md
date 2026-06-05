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
