# 사입 의심 패턴 탐지 PoC 문서

> Phase 6-H — FDAM ML Studio 프랜차이즈 AI 모델 운영 플랫폼

---

## ⚠️ 중요 주의사항

이 PoC에서 생성되는 모델 예측값은 **"사입 확정"이나 "사입 적발"이 아닙니다.**

모든 예측 결과는 **"본사 물류 구매 점검 필요 신호"** 또는 **"비정상 구매 패턴 가능성"** 으로 해석해야 합니다.

예측값(prediction=1)은 **추가 조사의 시작점**이지, 가맹점에 대한 확정적 판단이 아닙니다.

---

## 1. PoC 목적

프랜차이즈 치킨 브랜드 가맹점의 **본사 물류 구매 데이터와 POS 매출 데이터를 비교**하여 사입 의심 패턴을 조기 탐지하는 ML 모델을 만들고, FDAM ML Studio의 Feature Template + Workspace 구조로 브랜드별 모델 관리가 가능함을 확인합니다.

**PoC 목표:**
1. 사입 의심 패턴 탐지 ML 모델의 기술적 실현 가능성 검증
2. Feature Template 기반 브랜드별 모델 관리 구조 시연
3. 실제 고객사 데이터 적용 전 파이프라인 완성도 확인

---

## 2. 샘플 데이터 컬럼 설명

파일 위치: `data/samples/sample_procurement_risk.csv`

- 인코딩: UTF-8 BOM (`utf-8-sig`) — Excel에서 한글 정상 표시
- 행 수: 500행
- 양성(사입 의심) 비율: 약 14% (70/500)

### 2.1 식별자 컬럼

| 컬럼명 | 설명 | 예시 |
|--------|------|------|
| `company_id` | 고객사(본사) ID | `C001_치킨본사A` |
| `brand_id` | 브랜드 ID | `B001_A브랜드` |
| `store_id` | 가맹점 ID | `ST0001` |
| `base_month` | 기준 월 (YYYY-MM) | `2024-03` |

### 2.2 핵심 변수 (필수 — required_yn=true)

| 컬럼명 | 설명 | 정상 범위 | 의심 신호 |
|--------|------|-----------|-----------|
| `pos_sales_amount` | POS 월 매출액 (원) | 2천만~1.2억 | — |
| `logistics_purchase_amount` | 본사 물류 구매액 (원) | 매출의 30~48% | 매출의 20% 미만 |
| `purchase_to_sales_ratio` | 구매액 / 매출액 비율 | 0.30~0.48 | **0.20 미만** |
| `purchase_ratio_vs_brand_avg` | 브랜드 평균 대비 구매 비율 | 0.85~1.20 | 0.60 미만 |
| `required_item_missing_count` | 필수 품목 미구매 건수 | 0~1 | **2 이상** |
| `expected_purchase_qty` | POS 기반 예상 구매액 (원) | 매출의 약 36% | — |
| `purchase_gap_rate` | (실제-예상)/예상 구매 비율 | -0.20~+0.20 | **-0.35 미만** |

### 2.3 보조 변수 (선택)

| 컬럼명 | 설명 | 정상 범위 |
|--------|------|-----------|
| `main_item_purchase_qty` | 닭고기 구매량 (박스/월) | 100~300박스 |
| `main_item_sales_ratio` | 주요 메뉴 판매 비율 | 0.55~0.85 |
| `pos_sales_growth_rate` | 전월 대비 POS 매출 성장률 | -15%~+25% |
| `purchase_growth_rate` | 전월 대비 구매 성장률 | -15%~+25% |
| `menu_sales_count` | 월 메뉴 판매 건수 | 800~5,000 |
| `qscv_score` | QSCV 종합 점수 (0-100) | 62~100 |
| `cs_count` | CS(고객 불만) 건수 | 0~15 |
| `region` | 가맹점 지역 | 서울/인천/부산/대전/광주 |
| `store_type` | 매장 유형 | 직영/가맹/특수 |

### 2.4 레이블

| 컬럼명 | 값 | 의미 |
|--------|----|----|
| `procurement_risk_label` | `0` | 정상 구매 패턴 |
| `procurement_risk_label` | `1` | **본사 물류 구매 점검 필요** (사입 의심 신호) |

**레이블 생성 로직 (샘플 데이터 기준):**
- 구매/매출 비율이 0.10~0.20으로 매우 낮은 가맹점 (~13%)
- 이 중 90%에 label=1 부여
- 정상 가맹점 중 3%에도 label=1 부여 (실제 데이터에서의 노이즈 반영)

---

## 3. Feature Template 구성

Template ID: `procurement_risk_template`

```
template_name:    사입 의심 패턴 탐지 템플릿
model_type_code:  procurement_risk
task:             classification
target_column:    procurement_risk_label
scope_type:       brand
```

### 필수 변수 (7개)

| 변수명 | 그룹 | 설명 |
|--------|------|------|
| `pos_sales_amount` | sales | POS 월 매출액 |
| `logistics_purchase_amount` | purchase | 본사 물류 구매액 |
| `purchase_to_sales_ratio` | purchase | 구매/매출 비율 |
| `purchase_ratio_vs_brand_avg` | purchase | 브랜드 평균 대비 구매 비율 |
| `required_item_missing_count` | purchase | 필수 품목 미구매 건수 |
| `expected_purchase_qty` | purchase | POS 기반 예상 구매액 |
| `purchase_gap_rate` | purchase | 실제-예상 구매 격차율 |

### 선택 변수 (9개)

`main_item_purchase_qty`, `main_item_sales_ratio`, `pos_sales_growth_rate`,
`purchase_growth_rate`, `menu_sales_count`, `qscv_score`, `cs_count`, `region`, `store_type`

---

## 4. 브랜드 필수 품목 (Brand Required Items)

치킨 브랜드 `B001_A브랜드` 기준 필수 품목:

| 품목 코드 | 품목명 | 역할 | 단위 | 필수 여부 |
|-----------|--------|------|------|-----------|
| CHKN-001 | 닭고기 | 주재료 | kg | ✅ 필수 |
| OIL-001 | 튀김유 | 주재료 | L | ✅ 필수 |
| SIDE-001 | 치킨무 | 부재료 | kg | ✅ 필수 |
| PKG-001 | 포장박스 | 포장재 | box | ✅ 필수 |
| SAUCE-001 | 시그니처 소스 | 소스 | kg | ✅ 필수 |
| SIDE-002 | 콜라(브랜드) | 음료 | box | 선택 |

`required_item_missing_count` 컬럼은 이 필수 품목들 중 해당 월에 구매하지 않은 항목 수를 의미합니다.

---

## 5. 학습 방법 (PoC 기준)

### 5.1 사전 준비

```bash
# 1. FastAPI 서버 실행
uvicorn src.api.main:app --reload

# 2. Feature Template + 픽스처 설정 (서버 실행 후)
python scripts/setup_poc_fixtures.py
```

### 5.2 데이터셋 업로드

**API (curl):**
```bash
curl -X POST http://localhost:8000/datasets/upload \
  -F "file=@data/samples/sample_procurement_risk.csv" \
  -F "dataset_name=procurement_risk_sample" \
  -F "task=classification" \
  -F "target=procurement_risk_label" \
  -F "template_id=procurement_risk_template"
# → dataset_id: ds_YYYYMMDD_NNNN
```

**React UI:**
1. `/datasets` 화면 → "＋ 새 데이터셋 업로드"
2. `sample_procurement_risk.csv` 선택
3. 데이터셋 이름: `procurement_risk_sample`
4. 작업 유형: `분류 (Classification)`
5. 타깃 컬럼: `procurement_risk_label`
6. (▼ 워크스페이스/템플릿 연결) 템플릿 ID: `procurement_risk_template`

### 5.3 학습 Job 생성

**API (curl):**
```bash
curl -X POST http://localhost:8000/training/jobs \
  -H "Content-Type: application/json" \
  -d '{
    "dataset_id": "ds_YYYYMMDD_NNNN",
    "model_name": "procurement_risk_detector",
    "task": "classification",
    "target": "procurement_risk_label",
    "models": ["lightgbm", "random_forest", "logistic_regression"],
    "primary_metric": "f1",
    "promote": true,
    "template_id": "procurement_risk_template"
  }'
```

**React UI:**
1. `/training` 화면
2. 변수 템플릿: `사입 의심 패턴 탐지 템플릿` 선택 → task/target 자동 채움
3. 데이터셋: `procurement_risk_sample` 선택
4. 모델 이름: `procurement_risk_detector`
5. 모델 선택: auto (LightGBM 포함)
6. 기본 평가 지표: `F1 Score`
7. Production 승격: ON
8. ▶ 학습 시작

### 5.4 예상 학습 결과

샘플 데이터는 명확한 분리 신호가 있어 높은 성능이 예상됩니다:

| 지표 | 예상 범위 |
|------|-----------|
| F1 Score | 0.85~0.95 |
| Precision | 0.80~0.95 |
| Recall | 0.85~0.95 |
| ROC AUC | 0.92~0.98 |

> **주의**: 샘플 데이터는 실제보다 분리가 명확하게 설계되었습니다.
> 실제 고객사 데이터에서는 성능이 낮을 수 있으며, 추가 피처 엔지니어링이 필요합니다.

---

## 6. 예측 방법

### 6.1 단건 예측

```bash
curl -X POST http://localhost:8000/predict/procurement_risk_detector \
  -H "Content-Type: application/json" \
  -d '{
    "input_data": {
      "pos_sales_amount": 80000000,
      "logistics_purchase_amount": 12000000,
      "purchase_to_sales_ratio": 0.15,
      "purchase_ratio_vs_brand_avg": 0.43,
      "required_item_missing_count": 3,
      "expected_purchase_qty": 28800000,
      "purchase_gap_rate": -0.58,
      "main_item_purchase_qty": 45,
      "main_item_sales_ratio": 0.38,
      "pos_sales_growth_rate": 0.05,
      "purchase_growth_rate": -0.40,
      "menu_sales_count": 3200,
      "qscv_score": 68.5,
      "cs_count": 12,
      "region": "서울",
      "store_type": "가맹"
    }
  }'
```

### 6.2 배치 예측

```bash
curl -X POST http://localhost:8000/predict/procurement_risk_detector/batch \
  -F "file=@data/samples/sample_procurement_risk.csv" \
  -F "save_output=true"
```

---

## 7. 결과 해석 기준

### 7.1 예측값 해석

| 예측값 | 확률(probability) | 해석 | 권장 조치 |
|--------|-------------------|------|-----------|
| 0 | 0.00~0.30 | **정상 구매 패턴** | 모니터링 유지 |
| 0 | 0.30~0.49 | **경계 (점검 고려)** | 다음 월 재확인 |
| 1 | 0.50~0.70 | **비정상 구매 패턴 가능성** | 본사 담당자 확인 요청 |
| 1 | 0.70~1.00 | **본사 물류 구매 점검 필요** | 현장 점검 우선순위 상위 배정 |

### 7.2 주요 점검 포인트

prediction=1인 가맹점에 대해 아래 항목을 우선 확인합니다:

1. **purchase_to_sales_ratio** — 구매/매출 비율이 브랜드 기준 대비 현저히 낮은지
2. **required_item_missing_count** — 필수 품목(닭고기, 튀김유, 치킨무)을 구매하지 않은 월이 있는지
3. **purchase_gap_rate** — 예상 구매량 대비 실제 구매가 크게 낮은지
4. **POS vs 물류 일관성** — 매출은 유지되는데 구매만 급감하는 패턴인지

### 7.3 절대 금지 표현

| 금지 표현 | 대체 표현 |
|-----------|-----------|
| 사입 확정 | 사입 의심 신호 |
| 사입 적발 | 본사 물류 구매 점검 필요 |
| 불법 사입 | 비정상 구매 패턴 가능성 |
| 규정 위반 | 구매 이상 신호 감지 |

---

## 8. 실제 고객사 적용 시 필요한 데이터

현재 샘플 데이터는 시뮬레이션이며, 실제 고객사 적용을 위해서는 아래 데이터가 필요합니다:

### 8.1 필수 데이터 소스

| 데이터 소스 | 필요 항목 | 주기 |
|-------------|-----------|------|
| **본사 물류 시스템** | 가맹점별 품목별 구매 내역, 구매금액, 구매수량 | 월별 |
| **POS 시스템** | 가맹점별 일별/월별 매출액, 메뉴별 판매량, 판매 건수 | 일별/월별 |
| **QSCV 시스템** | 가맹점별 QSCV 점수, CS 건수 | 월별 |
| **가맹점 마스터** | 가맹점 ID, 지역, 개점일, 매장 유형 | 정적 |
| **브랜드 필수 품목 목록** | 필수 구매 SKU, 필수 여부, 단위 | 정적 (변경 시 업데이트) |

### 8.2 전처리 필요 사항

1. **`purchase_to_sales_ratio`**: 물류 구매액 / POS 매출액 직접 계산
2. **`required_item_missing_count`**: 브랜드 필수 품목 목록 기준으로 미구매 건수 집계
3. **`purchase_ratio_vs_brand_avg`**: 해당 브랜드 전체 가맹점의 평균 비율 대비 계산
4. **`purchase_gap_rate`**: 브랜드별 원가율 기준으로 예상 구매량 산출 필요
5. **`main_item_purchase_qty`**: 닭고기 SKU 코드로 필터링하여 집계

### 8.3 브랜드별 기준값 설정 필요 항목

- 정상 구매/매출 비율 범위 (브랜드마다 다름)
- 필수 품목 목록 (브랜드마다 다름)
- 예상 구매량 산출 원가율 (브랜드/메뉴 구성에 따라 다름)

---

## 9. 주의사항

1. **표현 신중**: 모든 예측 결과는 "의심 신호"이며 최종 판단은 사람이 해야 합니다.

2. **샘플 데이터 한계**: 현재 데이터는 명확한 패턴으로 생성된 시뮬레이션 데이터입니다.
   실제 데이터는 훨씬 복잡하며, 계절성·지역성·메뉴 변경 등 다양한 요인을 고려해야 합니다.

3. **가맹점 특수 상황**: 신규 개점 초기, 리모델링 기간, 지역 행사 등으로 인한 구매 패턴 변화는
   사입이 아니라 정상적인 특수 상황일 수 있습니다.

4. **모델 재학습 필요**: 시즌별, 브랜드 정책 변경 시 모델을 재학습해야 합니다.

5. **Workspace 기반 관리**: 실제 운영 시 회사/브랜드별로 별도 workspace와 Feature Template을
   사용하여 모델을 독립적으로 관리하세요.

---

## 10. PoC 진행 체크리스트

```
[ ] FastAPI 서버 실행
[ ] python scripts/setup_poc_fixtures.py 실행 → Feature Template 생성 확인
[ ] /feature-templates 화면에서 'procurement_risk_template' 확인
[ ] sample_procurement_risk.csv 업로드 (template_id 연결)
[ ] Training Job 생성 (model_name: procurement_risk_detector)
[ ] 학습 완료 후 /models에서 production 모델 확인
[ ] 단건 예측 테스트 (위험 매장 / 정상 매장 각 1건)
[ ] 배치 예측 테스트 (sample_procurement_risk.csv 전체)
[ ] 예측 결과 해석 확인 (prediction=1 → "본사 물류 구매 점검 필요")
```

---

## 11. 관련 파일

| 파일 | 설명 |
|------|------|
| `data/samples/sample_procurement_risk.csv` | PoC 샘플 데이터 (500행) |
| `data/samples/generate_samples.py` | 샘플 데이터 생성 스크립트 |
| `data/fixtures/procurement_risk_template.json` | Feature Template + Brand Items 픽스처 |
| `scripts/setup_poc_fixtures.py` | API를 통한 픽스처 생성 스크립트 |
| `docs/workspace_feature_template_plan.md` | 전체 설계 문서 |

---

*문서 작성: Phase 6-H (FDAM ML Studio)*
*최종 업데이트: 2026-06*
