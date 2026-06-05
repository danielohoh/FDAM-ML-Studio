# Phase 6 FDAM Spring 서비스 연동 설계 문서

> **작성일**: 2026-06-05  
> **작성자**: FDAM ML Studio 팀  
> **문서 상태**: 설계 초안 (구현 전)  
> **대상 독자**: Spring 백엔드 개발자, 프담 프론트엔드 개발자, AI 플랫폼 팀

---

## 1. Phase 6 목표

### 1.1 핵심 목표

| 목표 | 설명 |
|------|------|
| **API 연동** | FDAM Spring 서비스에서 FDAM ML Studio API를 호출해 예측 결과를 활용한다 |
| **화면 연동** | 프담 화면에서 AI 예측 결과를 조회하고 활용할 수 있게 한다 |
| **운영 안정성** | AI 예측 호출 실패가 프담 서비스 본연의 기능에 영향을 주지 않는다 |
| **데이터 품질** | 프담 DB 데이터와 ML 모델의 feature 컬럼이 정확하게 매핑된다 |

### 1.2 Phase 6 완료 기준

- [ ] Spring에서 FDAM ML Studio 단건/배치 예측 API를 호출하고 결과를 받을 수 있다
- [ ] 예측 결과가 프담 화면 최소 1개에서 표시된다
- [ ] API 호출 실패 시 프담 서비스가 정상적으로 동작한다 (Fallback)
- [ ] 예측 로그가 저장된다 (request_id 추적 가능)
- [ ] PoC 기능 1개가 실제 데이터로 검증된다

---

## 2. 연동 대상 API

FDAM ML Studio 기준 API 명세 (FastAPI, `src/api/routers/` 참조)

### 2.1 예측 API (주요 연동 대상)

| Method | Path | 설명 | 인증 |
|--------|------|------|------|
| `POST` | `/predict/{model_name}` | 단건 예측 (JSON input) | `X-API-Key` |
| `POST` | `/predict/{model_name}/batch` | 배치 예측 (CSV multipart) | `X-API-Key` |

#### 단건 예측 Request Body

```json
{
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
  "version": null,
  "threshold": null,
  "log": true,
  "caller": "fdam-spring"
}
```

#### 단건 예측 Response Body

```json
{
  "success": true,
  "message": "Prediction complete.",
  "data": {
    "model_name": "sales_drop_predictor",
    "version": "v1",
    "task": "classification",
    "prediction": 1,
    "prediction_label": "1",
    "probability": 0.82,
    "score": null,
    "threshold": null,
    "latency_ms": 248.25,
    "request_id": "req_20260605_120000_000001",
    "warnings": []
  }
}
```

### 2.2 모델 레지스트리 API (운영 조회용)

| Method | Path | 설명 |
|--------|------|------|
| `GET` | `/models` | 전체 모델 목록 조회 (모델명, 버전, task 확인) |
| `GET` | `/models/{model_name}` | 모델 버전 목록 조회 |
| `GET` | `/models/{model_name}/{version}` | 특정 버전 상세 정보 (feature_schema 포함) |

### 2.3 헬스체크 API (모니터링용)

| Method | Path | 설명 | 인증 불필요 |
|--------|------|------|------------|
| `GET` | `/health` | ML Studio 서버 상태 확인 | ✅ |

#### Health Response 예시

```json
{
  "status": "ok",
  "version": "0.1.0",
  "storage_backend": "json",
  "timestamp": "2026-06-05T12:00:00+09:00"
}
```

---

## 3. 프담에서 필요한 데이터

### 3.1 기본 식별자 (필수)

| 컬럼명 | 타입 | 설명 | 출처 |
|--------|------|------|------|
| `company_id` | String | 가맹본부 ID | 프담 공통 |
| `brand_id` | String | 브랜드 ID | 프담 공통 |
| `store_id` | String | 가맹점 ID | 프담 공통 |

### 3.2 매출 관련 Feature

| 컬럼명 | 타입 | 설명 | 단위 |
|--------|------|------|------|
| `sales_30d` | Long | 최근 30일 매출 합계 | 원 |
| `sales_60d` | Long | 최근 60일 매출 합계 | 원 |
| `sales_growth_rate` | Double | 전월 대비 매출 성장률 | % |
| `avg_daily_sales` | Double | 일평균 매출 | 원 |

### 3.3 운영 관련 Feature

| 컬럼명 | 타입 | 설명 |
|--------|------|------|
| `qscv_score` | Double | QSCV 총점 (0~100) |
| `cs_count` | Integer | 최근 30일 CS 건수 |
| `delivery_ratio` | Double | 배달 비율 (0~1) |
| `open_days` | Integer | 영업일수 |

### 3.4 가맹점 속성 Feature

| 컬럼명 | 타입 | 설명 | 예시값 |
|--------|------|------|--------|
| `region` | String | 지역 | 서울, 경기, 부산 |
| `store_type` | String | 직영/가맹 구분 | 직영, 가맹 |
| `store_age_months` | Integer | 개점 후 경과 월수 | 24 |

### 3.5 기준 일자

| 컬럼명 | 타입 | 설명 |
|--------|------|------|
| `base_date` | String | 예측 기준일 (yyyy-MM-dd) |

### 3.6 향후 확장 데이터 (예정)

| 컬럼명 | 설명 | 우선순위 |
|--------|------|----------|
| `inventory_ratio` | 재고 비율 (사입 탐지용) | Phase 6-B |
| `purchase_variance` | 사입량 분산 | Phase 6-B |
| `qscv_q_score` | QSCV 품질 항목 점수 | Phase 6-C |
| `qscv_s_score` | QSCV 서비스 항목 점수 | Phase 6-C |
| `qscv_c_score` | QSCV 청결 항목 점수 | Phase 6-C |
| `qscv_v_score` | QSCV 가치 항목 점수 | Phase 6-C |
| `foot_traffic` | 유동인구 지수 | 외부 데이터 필요 |
| `competitor_count` | 반경 내 경쟁 업체 수 | 외부 데이터 필요 |

---

## 4. Feature Table 설계 초안

> 목적: 프담 DB에 ML feature를 사전에 집계/저장하여 예측 속도를 개선하고 일관성을 확보한다.

### 4.1 `store_ai_features_daily` — 가맹점 통합 feature 테이블 (핵심)

```sql
CREATE TABLE store_ai_features_daily (
    id                  BIGINT          PRIMARY KEY AUTO_INCREMENT,
    
    -- 식별자
    company_id          VARCHAR(50)     NOT NULL,
    brand_id            VARCHAR(50)     NOT NULL,
    store_id            VARCHAR(50)     NOT NULL,
    base_date           DATE            NOT NULL,
    
    -- 매출 feature
    sales_30d           BIGINT,
    sales_60d           BIGINT,
    sales_90d           BIGINT,
    sales_growth_rate   DECIMAL(10, 4),
    avg_daily_sales     DECIMAL(15, 2),
    
    -- 운영 feature
    qscv_score          DECIMAL(5, 2),
    cs_count            INT,
    delivery_ratio      DECIMAL(5, 4),
    open_days           INT,
    
    -- 가맹점 속성 (비교적 고정)
    region              VARCHAR(20),
    store_type          VARCHAR(10),
    store_age_months    INT,
    
    -- 메타
    created_at          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    
    UNIQUE KEY uq_store_date (store_id, base_date),
    INDEX idx_company_brand_date (company_id, brand_id, base_date),
    INDEX idx_base_date (base_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

**집계 주기**: 매일 새벽 배치 (전일 기준)  
**보관 기간**: 90일 (롤링, 오래된 데이터는 summary 테이블로 이관)

---

### 4.2 `lead_ai_features` — 사입 의심 탐지 feature 테이블

```sql
CREATE TABLE lead_ai_features (
    id                  BIGINT          PRIMARY KEY AUTO_INCREMENT,
    company_id          VARCHAR(50)     NOT NULL,
    brand_id            VARCHAR(50)     NOT NULL,
    store_id            VARCHAR(50)     NOT NULL,
    base_date           DATE            NOT NULL,
    
    -- 사입 관련 feature
    purchase_amount_30d BIGINT          COMMENT '최근 30일 사입 금액',
    purchase_variance   DECIMAL(10, 4)  COMMENT '사입량 분산 (이상치 탐지용)',
    inventory_ratio     DECIMAL(5, 4)   COMMENT '재고 비율',
    purchase_count_30d  INT             COMMENT '사입 횟수',
    avg_purchase_amount DECIMAL(15, 2)  COMMENT '평균 사입 금액',
    
    -- 매출-사입 비교
    sales_purchase_ratio DECIMAL(10, 4) COMMENT '매출 대비 사입 비율',
    
    created_at          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    
    UNIQUE KEY uq_lead_store_date (store_id, base_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

---

### 4.3 `qscv_ai_features` — QSCV 리스크 예측 feature 테이블

```sql
CREATE TABLE qscv_ai_features (
    id                  BIGINT          PRIMARY KEY AUTO_INCREMENT,
    company_id          VARCHAR(50)     NOT NULL,
    brand_id            VARCHAR(50)     NOT NULL,
    store_id            VARCHAR(50)     NOT NULL,
    base_date           DATE            NOT NULL,
    
    -- QSCV 세부 항목
    qscv_score          DECIMAL(5, 2)   COMMENT 'QSCV 총점',
    q_score             DECIMAL(5, 2)   COMMENT '품질(Quality) 점수',
    s_score             DECIMAL(5, 2)   COMMENT '서비스(Service) 점수',
    c_score             DECIMAL(5, 2)   COMMENT '청결(Cleanliness) 점수',
    v_score             DECIMAL(5, 2)   COMMENT '가치(Value) 점수',
    
    -- 트렌드 feature
    qscv_score_3m_avg   DECIMAL(5, 2)   COMMENT '3개월 평균 QSCV',
    qscv_drop_rate      DECIMAL(10, 4)  COMMENT 'QSCV 하락률 (최근 vs 3개월)',
    cs_count_30d        INT             COMMENT '최근 30일 CS 건수',
    cs_count_90d        INT             COMMENT '최근 90일 CS 건수',
    
    created_at          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    
    UNIQUE KEY uq_qscv_store_date (store_id, base_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

---

### 4.4 `open_ai_features` — 개점 성공 예측 feature 테이블

```sql
CREATE TABLE open_ai_features (
    id                  BIGINT          PRIMARY KEY AUTO_INCREMENT,
    company_id          VARCHAR(50)     NOT NULL,
    brand_id            VARCHAR(50)     NOT NULL,
    store_id            VARCHAR(50)     NOT NULL,  -- 신규 예정 가맹점 ID
    
    -- 상권 feature (외부 데이터)
    region              VARCHAR(20),
    foot_traffic_index  DECIMAL(10, 4)  COMMENT '유동인구 지수',
    competitor_count    INT             COMMENT '반경 500m 내 경쟁 업체 수',
    
    -- 점주 feature
    owner_experience_months INT         COMMENT '점주 경험 월수',
    
    -- 유사 매장 비교
    similar_store_avg_sales DECIMAL(15, 2) COMMENT '인근 유사 매장 평균 매출',
    
    predicted_at        DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

---

### 4.5 `sales_ai_features` — 매출 예측 전용 feature 테이블

```sql
CREATE TABLE sales_ai_features (
    id                  BIGINT          PRIMARY KEY AUTO_INCREMENT,
    company_id          VARCHAR(50)     NOT NULL,
    brand_id            VARCHAR(50)     NOT NULL,
    store_id            VARCHAR(50)     NOT NULL,
    base_date           DATE            NOT NULL,
    
    -- 시계열 feature (롤링 윈도우)
    sales_7d            BIGINT,
    sales_14d           BIGINT,
    sales_30d           BIGINT,
    sales_60d           BIGINT,
    sales_90d           BIGINT,
    
    -- 계절성 feature
    month               INT             COMMENT '월 (1~12)',
    day_of_week         INT             COMMENT '요일 (0=월~6=일)',
    is_holiday          TINYINT(1),
    
    -- 트렌드 feature
    sales_mom_change    DECIMAL(10, 4)  COMMENT '전월 대비 변화율',
    sales_yoy_change    DECIMAL(10, 4)  COMMENT '전년동기 대비 변화율',
    
    created_at          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    
    UNIQUE KEY uq_sales_store_date (store_id, base_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

---

## 5. Spring 연동 방식

### 5.1 RestClient vs WebClient 비교

| 항목 | RestClient (Spring 6.1+) | WebClient (Spring WebFlux) |
|------|--------------------------|---------------------------|
| **방식** | 동기 블로킹 | 비동기 논블로킹 |
| **설정 복잡도** | 낮음 (단순, Spring MVC와 자연스럽게 통합) | 높음 (Reactor, Flux/Mono 학습 필요) |
| **프담 현재 스택** | Spring MVC (서블릿 기반) → **자연스러운 선택** | WebFlux 전환 필요 |
| **타임아웃 설정** | `connectTimeout`, `readTimeout` 직접 설정 | `responseTimeout`, 세밀한 제어 가능 |
| **에러 처리** | `try-catch` + `onStatus()` | `onErrorMap`, `retry()` 오퍼레이터 |
| **테스트 용이성** | MockServer, WireMock 연동 쉬움 | 동일하지만 Reactor 테스트 추가 필요 |
| **추천** | ✅ **1순위** (프담이 MVC 기반이라면) | 비동기 처리가 필수일 때만 선택 |

**결론: RestClient 사용 권장**  
프담이 Spring MVC 기반이라면 RestClient가 더 자연스럽고 운영 안정성이 높다.  
예측 응답 시간이 1초 이내를 목표로 하므로 동기 호출로도 충분하다.

---

### 5.2 API Key Header 전달 방식

```java
// application.yml 설정
fdam:
  ml-studio:
    base-url: http://fdam-ml-studio:8000
    api-key: ${FDAM_ML_API_KEY}
    connect-timeout: 3000   # ms
    read-timeout: 10000     # ms

// RestClient Bean 설정
@Configuration
public class MlStudioClientConfig {

    @Bean
    public RestClient mlStudioRestClient(
            @Value("${fdam.ml-studio.base-url}") String baseUrl,
            @Value("${fdam.ml-studio.api-key}") String apiKey
    ) {
        return RestClient.builder()
                .baseUrl(baseUrl)
                .defaultHeader("X-API-Key", apiKey)
                .defaultHeader("Content-Type", "application/json")
                .requestFactory(/* HttpComponentsClientHttpRequestFactory with timeout */)
                .build();
    }
}
```

**API Key 관리 원칙**:
- 소스코드에 하드코딩 금지
- `application-{env}.yml`에 `${ENV_VAR}` 참조로만 사용
- Vault 또는 Kubernetes Secret으로 주입 (운영 환경)
- 로그에 API Key 노출 금지 (요청 로그 마스킹 필수)

---

### 5.3 Timeout / Retry 정책

```
단건 예측 기준:
  - Connect Timeout : 3초
  - Read Timeout    : 10초
  - 총 허용 시간    : 13초 이내

배치 예측 기준:
  - Connect Timeout : 3초  
  - Read Timeout    : 60초 (행 수에 따라 조정)
```

**Retry 정책 (단건 예측)**:

```
1회 실패 → 500ms 대기 → 재시도
2회 실패 → 1000ms 대기 → 재시도  
3회 실패 → Fallback 응답 반환 (예측값 없음으로 처리)
```

**Retry 비적용 케이스**:
- `422 Unprocessable Entity` → 데이터 문제. 재시도 의미 없음
- `401 Unauthorized` → API Key 문제. 즉시 알림 필요
- `404 Not Found` → 모델 없음. 재시도 의미 없음

---

### 5.4 오류 처리 정책

```
오류 유형별 처리:

Connection Refused / Timeout
  → 예측 결과 없음으로 처리 (서비스 계속 동작)
  → 슬랙/모니터링 알림 발송
  → fallback_reason: "ML_STUDIO_UNREACHABLE"

401 Unauthorized
  → 즉시 운영팀 알림 (API Key 만료/오류 의심)
  → fallback_reason: "ML_STUDIO_AUTH_FAILURE"

422 Unprocessable Entity
  → feature 매핑 오류. 개발팀 알림
  → fallback_reason: "FEATURE_SCHEMA_MISMATCH"
  → 오류 상세를 warn 레벨 로그로 기록

500 Internal Server Error
  → Retry 후 Fallback
  → fallback_reason: "ML_STUDIO_SERVER_ERROR"

정책 원칙:
  - AI 예측 실패가 프담 서비스를 중단시켜서는 안 된다
  - 예측 결과가 없는 경우 화면에 "AI 예측 준비 중" 등 안내 문구 표시
  - 모든 실패는 prediction_call_log에 기록 (추적 가능성 확보)
```

---

### 5.5 응답 DTO 설계 (Spring 측)

```java
// ML Studio 단건 예측 응답 DTO
public record MlPredictResponseDto(
    String modelName,
    String version,
    String task,
    Double prediction,
    String predictionLabel,
    Double probability,
    Double score,
    Double threshold,
    Double latencyMs,
    String requestId,
    List<String> warnings
) {}

// 프담 내부 AI 예측 결과 DTO (화면 표시용)
public record AiPredictionResultDto(
    String storeId,
    String modelName,
    String modelVersion,
    boolean hasPrediction,           // 예측 결과 존재 여부
    Integer prediction,              // 0 또는 1 (분류)
    Double probability,              // 예측 확률
    String riskLevel,                // "HIGH", "MEDIUM", "LOW"
    String fallbackReason,           // 실패 시 이유 코드
    LocalDateTime predictedAt,
    String requestId
) {}

// 위험도 계산 (probability 기반)
// probability >= 0.7  → "HIGH"
// probability >= 0.4  → "MEDIUM"
// probability <  0.4  → "LOW"
```

---

## 6. 예측 결과 저장 방식

### 6.1 저장 여부 결정

| 케이스 | 저장 여부 | 이유 |
|--------|-----------|------|
| 단건 예측 (실시간 조회) | 선택적 저장 | 매 조회마다 저장 시 DB 부하 |
| 배치 예측 (일일 배치) | **필수 저장** | 화면 표시, 이력 추적 |
| 위험 매장 탐지 결과 | **필수 저장** | 운영팀 액션 이력 관리 |

**권장 전략**: 실시간 단건 예측은 캐싱(Redis, TTL 1시간) 활용. 배치 예측 결과만 DB 저장.

---

### 6.2 `ai_prediction_result` 테이블 설계

```sql
CREATE TABLE ai_prediction_result (
    id              BIGINT          PRIMARY KEY AUTO_INCREMENT,
    
    -- 요청 추적
    request_id      VARCHAR(100)    NOT NULL COMMENT 'ML Studio request_id (req_YYYYMMDD_...)',
    
    -- 식별자
    company_id      VARCHAR(50)     NOT NULL,
    brand_id        VARCHAR(50)     NOT NULL,
    store_id        VARCHAR(50)     NOT NULL,
    
    -- 모델 정보
    model_name      VARCHAR(100)    NOT NULL COMMENT '예: sales_drop_predictor',
    model_version   VARCHAR(20)     NOT NULL COMMENT '예: v1',
    task            VARCHAR(20)     NOT NULL COMMENT 'classification, regression, anomaly',
    
    -- 예측 결과
    prediction      DECIMAL(10, 6)  COMMENT '예측값 (분류: 0/1, 회귀: 실수)',
    probability     DECIMAL(10, 6)  COMMENT '분류 시 양성 확률 (0~1)',
    risk_level      VARCHAR(10)     COMMENT 'HIGH, MEDIUM, LOW',
    threshold       DECIMAL(10, 6)  COMMENT '사용된 threshold 값',
    
    -- 성능 메타
    latency_ms      DECIMAL(10, 2)  COMMENT 'ML Studio 응답 시간(ms)',
    
    -- 입력 feature 해시 (원본 feature 직접 저장 대신 해시만)
    input_hash      VARCHAR(64)     COMMENT 'SHA-256 of input JSON (중복 탐지용)',
    
    -- 배치 여부
    is_batch        TINYINT(1)      DEFAULT 0,
    base_date       DATE            COMMENT '예측 기준일',
    
    -- 상태
    success         TINYINT(1)      NOT NULL DEFAULT 1,
    fallback_reason VARCHAR(50)     COMMENT '실패 시 이유 코드',
    
    created_at      DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    
    INDEX idx_store_model (store_id, model_name, base_date),
    INDEX idx_request_id (request_id),
    INDEX idx_company_date (company_id, base_date),
    INDEX idx_risk_level (risk_level, base_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

---

### 6.3 원본 Feature 저장 여부와 보안 고려

| 옵션 | 장점 | 단점 | 권장 |
|------|------|------|------|
| **feature 전체 저장** | 재현성 확보, 디버깅 편리 | DB 용량 증가, 민감정보 노출 위험 | ❌ 초기에는 비권장 |
| **input_hash 저장** | 가볍고, 중복 탐지 가능 | 재현 불가 | ✅ 기본 전략 |
| **별도 스토리지** | 감사 목적으로 장기 보관 가능 | 구현 복잡도 증가 | 📋 Phase 6-F 이후 검토 |

**결론**: 초기에는 `input_hash`만 저장. 재현이 필요한 경우 `store_ai_features_daily`에서 base_date + store_id로 재구성한다.

**민감 데이터 취급 원칙**:
- 가맹점 매출 원시 데이터는 FDAM ML Studio 외부 전송 최소화
- feature는 집계값만 전송 (ex: 30일 합계, 비율)
- 개인식별정보 (점주 개인정보 등)는 feature에 포함 금지

---

## 7. 프담 화면 연동 후보

### 7.1 기존 화면 연동

| 화면 | 연동 위치 | AI 정보 종류 | 구현 난이도 |
|------|-----------|-------------|------------|
| **가맹점 상세 화면** | 가맹점 정보 패널 우측 | 매출 하락 위험도, QSCV 리스크 점수 | ⭐⭐ 중간 |
| **운영관리 대시보드** | 요약 카드 또는 경고 배너 | 위험 가맹점 건수, 요주의 가맹점 목록 | ⭐⭐⭐ 높음 |
| **매출분석 화면** | 매출 차트 하단 | 다음 달 매출 하락 예측 그래프 | ⭐⭐⭐ 높음 |

### 7.2 신규 화면 후보

| 화면명 | 설명 | 우선순위 |
|--------|------|----------|
| **AI 운영진단 화면** | 가맹점별 AI 진단 결과 종합 표시 (매출, QSCV, 사입) | Phase 6-E |
| **위험 매장 리스트** | 위험도 HIGH 가맹점을 정렬 표시, 상태별 필터링 | Phase 6-E |
| **AI 예측 이력** | 특정 가맹점의 예측 이력 타임라인 | Phase 6-F |

### 7.3 가맹점 상세 화면 AI 패널 예시 (권장 첫 화면)

```
┌─────────────────────────────────────────┐
│ 🤖 AI 진단 결과                          │
│                                          │
│ 매출 하락 위험    ██████░░░░  62%  HIGH   │
│ QSCV 리스크      ████░░░░░░  38%  LOW    │
│                                          │
│ 기준일: 2026-06-04  │  모델: v1          │
│ [상세 보기]                               │
└─────────────────────────────────────────┘
```

---

## 8. 첫 번째 PoC 추천 기능 비교

### 8.1 비교표

| 항목 | 매출 하락 예측 | 사입 의심 탐지 | QSCV 리스크 예측 |
|------|---------------|--------------|----------------|
| **비즈니스 임팩트** | ⭐⭐⭐ 매우 높음 (매출 보호 직결) | ⭐⭐ 높음 (규정 위반 탐지) | ⭐⭐ 높음 (품질 보전) |
| **데이터 가용성** | ⭐⭐⭐ 높음 (매출 데이터 충분) | ⭐ 낮음 (사입 데이터 접근 복잡) | ⭐⭐ 중간 (QSCV 정기 측정) |
| **모델 난이도** | ⭐ 낮음 (이진 분류, 표준적) | ⭐⭐⭐ 높음 (이상 탐지, 도메인 지식 필요) | ⭐⭐ 중간 (분류/회귀 모두 가능) |
| **Feature 준비 용이성** | ⭐⭐⭐ 높음 (매출, QSCV로 충분) | ⭐ 낮음 (사입 DB 연결 필요) | ⭐⭐ 중간 (QSCV 항목별 점수 필요) |
| **화면 표시 직관성** | ⭐⭐⭐ 높음 ("다음 달 매출 하락 확률 62%") | ⭐ 낮음 (설명 어려움) | ⭐⭐ 중간 ("QSCV 하락 위험") |
| **오탐 허용도** | ⭐⭐⭐ 높음 (경고 표시 수준) | ⭐ 낮음 (오탐 시 분쟁 가능) | ⭐⭐ 중간 |
| **기존 샘플 데이터** | ✅ 있음 (`sample_classification.csv`) | ❌ 없음 | ❌ 없음 |
| **Spring 연동 복잡도** | ⭐ 낮음 (단건 분류 호출) | ⭐⭐⭐ 높음 (anomaly 결과 해석 복잡) | ⭐⭐ 중간 |

### 8.2 최종 PoC 순위 결정

```
1순위: 매출 하락 예측 ✅ 강력 권장
  이유: 
    - 이미 sample_classification.csv로 sales_drop_predictor 모델이 존재
    - Spring 연동이 가장 단순 (POST /predict, 이진 분류 결과)
    - "다음 달 매출 하락 확률 XX%" 표시가 직관적
    - 오탐 허용도가 높아 초기 PoC에 적합
    - 필요 feature 모두 매출 DB에서 확보 가능

2순위: QSCV 리스크 예측
  이유: QSCV 데이터는 정기 측정으로 비교적 접근 쉬움.
  단, QSCV 항목별 세부 점수 feature 준비가 선행되어야 함.

3순위: 사입 의심 탐지
  이유: 비즈니스 임팩트는 크나, 데이터 준비와 오탐 리스크가 높아 
  충분한 데이터 검증 이후 착수 권장.
```

---

## 9. 보안/권한 설계

### 9.1 API Key 관리

| 환경 | 관리 방식 |
|------|-----------|
| 로컬 개발 | `application-local.yml`, `.gitignore` 처리 |
| CI/CD | GitHub Actions Secret 또는 Jenkins Credential |
| 운영 서버 | Kubernetes Secret 또는 HashiCorp Vault |

**규칙**:
- API Key는 90일마다 로테이션
- 구버전 Key는 로테이션 완료 후 즉시 폐기
- Key 노출 시 즉시 폐기 후 신규 발급 절차 문서화

---

### 9.2 회사별 데이터 분리

```
요청 시 강제 company_id 주입:
  - Spring Security Context에서 인증된 사용자의 company_id를 추출
  - 요청 DTO에 company_id를 서버 측에서 강제 설정 (클라이언트 변조 방지)
  - 예측 결과 조회 시 WHERE company_id = :authenticated_company_id 조건 필수

ML Studio 측:
  - 현재 단일 모델 (전사 공통). 회사별 분리 필요 시 model_name에 company_id 포함
  - 예: sales_drop_predictor_company_A, sales_drop_predictor_company_B
```

---

### 9.3 사용자 권한별 AI 결과 조회 제한

| 역할 | 조회 가능 범위 |
|------|---------------|
| `ROLE_SUPER_ADMIN` | 전체 회사, 전체 가맹점 |
| `ROLE_COMPANY_ADMIN` | 자사 가맹점 전체 |
| `ROLE_BRAND_MANAGER` | 담당 브랜드의 가맹점 |
| `ROLE_STORE_MANAGER` | 본인 가맹점만 |
| `ROLE_VIEWER` | AI 예측 결과 조회 불가 (보안) |

---

### 9.4 로그 정책

```
기록 대상:
  - ML Studio 호출 시각, 응답 시각, latency_ms
  - request_id (ML Studio 발급)
  - model_name, model_version
  - store_id, company_id (식별 가능 수준)
  - 성공/실패 여부, fallback_reason

기록 금지:
  - API Key 원문
  - feature 원시값 (매출 금액 등 민감 데이터)
  - 개인정보

보관 기간: 90일 (감사 목적 로그는 1년)
로그 레벨:
  - 성공: DEBUG (운영 중 과도한 로그 방지)
  - 실패/Fallback: WARN
  - API Key 오류 (401): ERROR + 즉시 알림
```

---

### 9.5 민감 데이터 외부 전송 제한

```
전송 허용:
  - 집계된 수치 (sales_30d, qscv_score 등)
  - 가맹점 ID, 지역, 가맹점 유형
  - 기준일자

전송 금지:
  - 점주 이름, 연락처, 주민번호
  - 가맹계약 세부 조건
  - 원시 거래 데이터 (개별 주문 내역)
  - 고객 개인정보

전송 최소화 원칙:
  - feature는 모델이 요구하는 컬럼만 전송 (feature_schema 기준)
  - 불필요한 컬럼은 전송 전에 필터링
```

---

## 10. 개발 Phase 제안

### Phase 6-A: Spring Client 모듈 생성

**목표**: ML Studio API 호출을 위한 Spring 클라이언트 모듈 구축

| 작업 | 설명 |
|------|------|
| `MlStudioClientConfig` 작성 | RestClient Bean 설정, timeout, API Key 헤더 |
| `MlStudioPredictClient` 작성 | 단건/배치 예측 메서드, Retry, Fallback 로직 |
| `MlStudioHealthClient` 작성 | `/health` 호출, 모니터링 연동 |
| 응답 DTO 작성 | `MlPredictResponseDto`, `AiPredictionResultDto` |
| 단위 테스트 | WireMock으로 ML Studio API 모킹, 정상/오류 케이스 |

**완료 기준**: `/health` 호출 성공, 단건 예측 호출 및 응답 파싱 성공

---

### Phase 6-B: Feature Table 설계 및 샘플 데이터 생성

**목표**: 프담 DB에 ML feature 집계 인프라 구축

| 작업 | 설명 |
|------|------|
| Liquibase/Flyway 마이그레이션 작성 | `store_ai_features_daily` 테이블 생성 |
| 집계 배치 개발 | 매일 새벽 실행, 전일 기준 feature 집계 |
| 샘플 데이터 INSERT | PoC용 10개 가맹점 기준 30일치 feature |
| Feature 검증 쿼리 작성 | 누락값, 이상치 확인 |

**완료 기준**: 100개 이상 store_ai_features_daily 레코드 정상 생성 확인

---

### Phase 6-C: 단건 예측 연동

**목표**: 가맹점 상세 화면에서 AI 예측 결과 표시

| 작업 | 설명 |
|------|------|
| `AiPredictionService` 작성 | feature 조회 → ML Studio 호출 → 결과 반환 |
| 가맹점 상세 API 수정 | 응답에 `aiPrediction` 필드 추가 |
| `ai_prediction_result` 저장 | 일 1회 갱신 (배치 또는 첫 조회 시) |
| 프론트 수정 | AI 예측 결과 패널 표시 |

**완료 기준**: 가맹점 상세 화면에서 "매출 하락 위험 62% (HIGH)" 표시 확인

---

### Phase 6-D: 배치 예측 연동

**목표**: 전체 가맹점 대상 일일 배치 예측 실행

| 작업 | 설명 |
|------|------|
| 배치 Job 개발 | Spring Batch 또는 @Scheduled, 매일 새벽 3시 |
| CSV 생성 | `store_ai_features_daily` → CSV export |
| Batch API 호출 | `POST /predict/{model_name}/batch` |
| 결과 저장 | `ai_prediction_result` bulk insert |
| 알림 발송 | 위험도 HIGH 가맹점 담당자에게 알림 |

**완료 기준**: 배치 실행 후 전체 가맹점 예측 결과 DB 저장 확인

---

### Phase 6-E: 프담 화면 표시

**목표**: AI 예측 결과를 다양한 화면에서 활용

| 작업 | 설명 |
|------|------|
| 위험 매장 리스트 화면 | 위험도 HIGH/MEDIUM 가맹점 목록, 필터링 |
| 운영관리 대시보드 연동 | 위험 가맹점 요약 카드 |
| AI 운영진단 화면 (신규) | 가맹점별 AI 진단 종합 표시 |

**완료 기준**: 위험 매장 리스트 화면에서 위험 가맹점 10개 이상 표시 확인

---

### Phase 6-F: 운영 로그/모니터링

**목표**: AI 예측 호출 품질과 안정성 모니터링 체계 구축

| 작업 | 설명 |
|------|------|
| `prediction_call_log` 테이블 생성 | 호출 이력, 응답 시간, 실패율 추적 |
| 대시보드 연동 | Grafana / 사내 모니터링 툴에 ML Studio 연동 지표 |
| 알림 규칙 설정 | 실패율 5% 초과 시 슬랙 알림 |
| 주간 리포트 | 모델 예측 정확도 추적 (실제 매출 vs 예측) |

**완료 기준**: Grafana 대시보드에서 ML Studio 호출 성공률 99% 이상 확인

---

## 11. 위험 요소 및 대응 방안

| 위험 요소 | 설명 | 대응 방안 | 심각도 |
|-----------|------|-----------|--------|
| **실제 데이터 품질 부족** | 샘플 데이터로 학습한 모델이 실제 환경에서 성능 미달 | PoC에서 실제 데이터 100개 이상으로 검증. 성능 미달 시 재학습 | 🔴 높음 |
| **company_id / store_id 매핑 오류** | ML Studio의 store_id와 프담 store_id 체계 불일치 | 연동 전 ID 매핑 테이블 명세 합의. 통합 테스트 필수 | 🔴 높음 |
| **feature 컬럼 불일치** | 모델이 기대하는 컬럼명과 프담 DB 컬럼명 다름 | `/models/{name}/{version}` API로 `feature_schema` 조회 후 매핑 코드 작성 | 🔴 높음 |
| **예측 결과 해석 오류** | probability 0.62를 "62% 확률"로 표시하는 UX 오해 | UI에 "예측 참고용" 안내 문구 명시. 확률 vs 위험도 구분 교육 | 🟡 중간 |
| **ML Studio 서비스 다운** | 예측 API 응답 없음 → 프담 화면 오류 | Fallback 처리 필수. "AI 예측 준비 중" 표시로 대체 | 🟡 중간 |
| **회사별 모델 분리 필요성** | 회사마다 데이터 분포가 달라 공통 모델 성능 저하 | 초기에는 전사 공통 모델. 데이터 충분 시 회사별 모델 분리 검토 | 🟡 중간 |
| **배치 처리 지연** | 전체 가맹점 배치 예측이 새벽 배치 시간 초과 | 배치 분할 처리 (1000개씩), 타임아웃 개별 설정 | 🟢 낮음 |
| **비용** | ML Studio 서버 운영 비용 증가 | 예측 호출 수 모니터링, 불필요한 중복 호출 제거 (캐시 활용) | 🟢 낮음 |

---

## 12. 최종 추천 방향

### 12.1 전략: "PoC First, Expand Later"

```
❌ 잘못된 접근:
  전체 프담 화면 → AI 연동 → 모든 기능 동시 개발 → 지연 + 품질 문제

✅ 권장 접근:
  1개 기능 PoC → 검증 → 점진적 확대
```

### 12.2 권장 PoC 로드맵

```
Week 1~2 (Phase 6-A):
  → Spring RestClient로 /health 및 /predict 단건 호출 성공
  → sales_drop_predictor 모델로 테스트 가맹점 10개 예측 확인

Week 3~4 (Phase 6-B + 6-C):
  → store_ai_features_daily 테이블 생성 및 30일치 샘플 데이터 적재
  → 가맹점 상세 화면에 AI 예측 결과 패널 표시 (1개 화면 집중)

Week 5~6 (검증):
  → 실제 데이터 vs 예측 결과 비교 검토
  → 프담 운영팀 피드백 수집

Week 7~8 (Phase 6-D):
  → 전체 가맹점 배치 예측 연동 (위험 매장 알림)

Week 9+ (Phase 6-E, 6-F):
  → 화면 확장, 모니터링 체계 구축
```

### 12.3 Go/No-Go 기준 (PoC 검증 후 결정)

| 기준 | 목표값 | 측정 방법 |
|------|--------|-----------|
| 예측 정확도 (F1) | ≥ 0.75 | 실제 매출 하락 vs 예측 비교 (30일 추적) |
| API 평균 응답 시간 | ≤ 500ms | Spring 측 latency 로그 |
| Fallback 발생률 | ≤ 1% | `ai_prediction_result` 성공률 |
| 운영팀 만족도 | "유용하다" ≥ 70% | 사용자 피드백 설문 |

---

## 부록: 참고 자료

### A. FDAM ML Studio API 베이스 URL

| 환경 | URL |
|------|-----|
| 로컬 개발 | `http://localhost:8000` |
| Docker Compose | `http://fdam-ml-studio:8000` |
| 운영 (예정) | `https://ml-studio.fdam.internal` |

### B. 현재 사용 가능한 모델 (Phase 5-B 기준)

| model_name | task | 설명 |
|------------|------|------|
| `sales_drop_predictor` | classification | 매출 하락 예측 (샘플 데이터 기반) |

> 실제 데이터 기반 모델은 Phase 6-B 이후 추가 학습 예정

### C. 필수 Feature Schema (sales_drop_predictor)

```
현재 샘플 모델의 feature_schema:
GET /models/sales_drop_predictor/v1 → data.feature_schema 참조

예시 컬럼:
  numerical_features: [sales_30d, sales_60d, qscv_score, cs_count, delivery_ratio]
  categorical_features: [region, store_type]
  excluded_columns: [store_id, sales_drop_next_month]
```

### D. Spring 의존성 추가 (예정)

```gradle
// build.gradle
dependencies {
    // RestClient는 Spring Boot 3.2+ 내장 (별도 의존성 불필요)
    // Retry는 spring-retry 사용
    implementation 'org.springframework.retry:spring-retry'
    implementation 'org.springframework.boot:spring-boot-starter-aop'  // @Retryable AOP
}
```

---

*이 문서는 Phase 6 구현 진행에 따라 업데이트됩니다.*  
*최종 구현 코드와 불일치가 발생할 경우 실제 코드를 우선합니다.*
