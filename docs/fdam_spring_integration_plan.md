# FDAM ML Studio — Spring 서비스 연동 설계 문서

> **작성일**: 2026-06-05 (Phase 6-I 최종 업데이트: 2026-06-06)
> **문서 상태**: Phase 6-I 설계 완료 (구현은 별도 프담 백엔드 프로젝트에서 진행)
> **대상 독자**: Spring 백엔드 개발자, 프담 프론트엔드 개발자, AI 플랫폼 팀

---

## Phase 6-I 요약

이 문서는 FDAM ML Studio를 프담 Spring 서비스에서 호출하기 위한 **연동 인터페이스, DTO, 보안 정책, 예측 결과 저장 방식, Java/Spring 코드 예시**를 정의한다.

**현재 FDAM ML Studio 상태 (Phase 6-H 완료 기준):**

| Phase | 완료 내용 |
|-------|-----------|
| Phase 6-C | Workspace / Company / Brand / ModelType API (17 endpoints) |
| Phase 6-D | Feature Template API (14 endpoints, CRUD + auto-map) |
| Phase 6-E | React Workspace / Company / Brand UI |
| Phase 6-F | React Feature Template UI |
| Phase 6-G | Dataset / Training / Model에 Workspace/Template 컨텍스트 연결 |
| Phase 6-H | 사입 의심 패턴 탐지 PoC (샘플 데이터, Feature Template, 문서) |

**Phase 6-I 범위**: 실제 Spring 코드 구현 전 연동 명세 완성. 구현은 별도 프담 백엔드 프로젝트에서 진행.

---

## 1. 연동 목표

| 목표 | 설명 |
|------|------|
| **API 연동** | FDAM Spring 서비스에서 ML Studio API를 호출해 예측 결과를 활용 |
| **화면 연동** | 프담 화면에서 AI 예측 결과를 조회하고 활용 |
| **운영 안정성** | AI 예측 호출 실패가 프담 서비스 본연의 기능에 영향을 주지 않음 |
| **데이터 품질** | 프담 DB 데이터와 ML 모델 feature 컬럼이 정확하게 매핑됨 |

**Phase 6-I 완료 기준:**
- [ ] Spring에서 ML Studio 단건/배치 예측 API 호출 및 응답 파싱 가능
- [ ] 예측 결과가 프담 화면 최소 1개에서 표시됨
- [ ] API 호출 실패 시 프담 서비스 정상 동작 (Fallback)
- [ ] 예측 로그 저장 (request_id 추적 가능)
- [ ] PoC 기능 1개가 실제 데이터로 검증됨

---

## 2. 연동 대상 API 전체 목록

FDAM ML Studio 기준 API (FastAPI, `src/api/routers/` 참조). 기본 URL: `http://localhost:8000`

### 2.1 헬스체크 API (모니터링용)

| Method | Path | 설명 | 인증 |
|--------|------|------|------|
| `GET` | `/health` | ML Studio 서버 상태 확인 | 불필요 |

**Response:**
```json
{
  "success": true,
  "message": "OK",
  "data": {
    "app_name": "FDAM ML Studio",
    "version": "0.1.0",
    "environment": "local",
    "status": "ok",
    "storage_backend": "json"
  }
}
```

---

### 2.2 예측 API (핵심 연동 대상)

| Method | Path | 설명 | 인증 |
|--------|------|------|------|
| `POST` | `/predict/{model_name}` | 단건 예측 (JSON input) | `X-API-Key` |
| `POST` | `/predict/{model_name}/batch` | 배치 예측 (CSV multipart) | `X-API-Key` |

#### 단건 예측 Request Body (PredictRequest)

```json
{
  "input_data": {
    "pos_sales_amount": 80000000,
    "logistics_purchase_amount": 12000000,
    "purchase_to_sales_ratio": 0.15,
    "required_item_missing_count": 3,
    "purchase_gap_rate": -0.58,
    "qscv_score": 68.5,
    "region": "서울",
    "store_type": "가맹"
  },
  "version": null,
  "threshold": null,
  "log": true,
  "caller": "fdam-spring"
}
```

#### 단건 예측 Response Body (PredictResponse, ApiResponse 래핑)

```json
{
  "success": true,
  "message": "Prediction complete.",
  "data": {
    "model_name": "procurement_risk_detector",
    "version": "v1",
    "task": "classification",
    "prediction": 1,
    "prediction_label": "1",
    "probability": 0.87,
    "score": null,
    "threshold": 0.5,
    "latency_ms": 142.5,
    "request_id": "req_20260606_120000_000001",
    "warnings": []
  }
}
```

> **⚠️ 사입 탐지 결과 해석**: prediction=1 → "본사 물류 구매 점검 필요". "사입 확정" 표현 절대 사용 금지.

#### 배치 예측 Request (multipart/form-data)

| 필드 | 타입 | 설명 |
|------|------|------|
| `file` | File | CSV 파일 (모델 feature 컬럼 포함) |
| `version` | String (선택) | 모델 버전 (없으면 production 사용) |
| `threshold` | Float (선택) | 분류 임계값 override |
| `save_output` | Boolean | 결과 CSV 저장 여부 |
| `log` | Boolean | 예측 로그 기록 여부 |

---

### 2.3 모델 레지스트리 API

| Method | Path | 설명 | 인증 |
|--------|------|------|------|
| `GET` | `/models` | 전체 모델 목록 (모델명, 버전, task 요약) | `X-API-Key` |
| `GET` | `/models/{model_name}` | 특정 모델의 전체 버전 목록 | `X-API-Key` |
| `GET` | `/models/{model_name}/{version}` | 특정 버전 상세 정보 (feature_schema 포함) | `X-API-Key` |
| `POST` | `/models/{model_name}/{version}/promote` | 버전을 production으로 승격 | `X-API-Key` |

**feature_schema 예시** (GET /models/sales_drop_predictor/v1):
```json
{
  "numeric_features": ["sales_30d", "sales_60d", "qscv_score", "cs_count", "delivery_ratio"],
  "categorical_features": ["region", "store_type"],
  "exclude_columns": ["store_id", "base_date"],
  "feature_names": ["sales_30d", "sales_60d", "qscv_score", "cs_count", "delivery_ratio", "region", "store_type"]
}
```

---

### 2.4 Feature Template API (컬럼 매핑 참조용)

| Method | Path | 설명 | 인증 |
|--------|------|------|------|
| `GET` | `/feature-templates` | 전체 템플릿 목록 | `X-API-Key` |
| `GET` | `/feature-templates/{template_id}` | 템플릿 상세 | `X-API-Key` |
| `GET` | `/feature-templates/{template_id}/items` | 템플릿 변수 항목 목록 | `X-API-Key` |
| `GET` | `/feature-templates/{template_id}/mappings` | 컬럼 매핑 목록 | `X-API-Key` |
| `POST` | `/feature-templates/{template_id}/auto-map` | 자동 컬럼 매핑 실행 | `X-API-Key` |

**Spring에서 활용**: 모델 feature 컬럼명과 프담 DB 컬럼명 매핑 시 `column_mappings` API 참조.

---

### 2.5 Workspace / Company / Brand API (컨텍스트 조회용)

| Method | Path | 설명 | 인증 |
|--------|------|------|------|
| `GET` | `/workspaces` | 워크스페이스 목록 | `X-API-Key` |
| `GET` | `/companies` | 고객사 목록 (`?workspace_id=` 필터 가능) | `X-API-Key` |
| `GET` | `/companies/{company_id}/brands` | 특정 고객사의 브랜드 목록 | `X-API-Key` |

---

### 2.6 API 응답 공통 Envelope

모든 API 응답은 `ApiResponse<T>` 형식:

```json
{
  "success": true,
  "message": "OK",
  "data": { ... },
  "request_id": null
}
```

| 필드 | 타입 | 설명 |
|------|------|------|
| `success` | Boolean | 요청 성공 여부 |
| `message` | String | 결과 메시지 |
| `data` | T \| null | 실제 응답 페이로드 |
| `request_id` | String \| null | 요청 추적 ID (예측 API만 존재) |

---

## 3. Spring DTO 설계

### 3.1 MlPredictRequest

```java
package com.fdam.spring.client.dto;

import java.util.Map;

/**
 * POST /predict/{model_name} 요청 DTO
 * ML Studio의 PredictRequest 스키마에 대응
 */
public record MlPredictRequest(
    Map<String, Object> inputData,     // feature key-value (model feature_schema 참조)
    String version,                     // null → production 버전 사용
    Double threshold,                   // null → 저장된 threshold 사용 (분류 전용)
    boolean log,                        // 예측 로그 기록 여부 (기본 true)
    String caller                       // 호출자 식별자 (예: "fdam-spring-batch")
) {
    /** 기본 요청 생성 (production 버전, 로그 ON, fdam-spring caller) */
    public static MlPredictRequest of(Map<String, Object> inputData) {
        return new MlPredictRequest(inputData, null, null, true, "fdam-spring");
    }

    /** caller 지정 요청 생성 */
    public static MlPredictRequest of(Map<String, Object> inputData, String caller) {
        return new MlPredictRequest(inputData, null, null, true, caller);
    }
}
```

---

### 3.2 MlPredictResponse

```java
package com.fdam.spring.client.dto;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;

/**
 * POST /predict/{model_name} 응답 DTO (data 필드 내부)
 * ML Studio의 PredictResponse 스키마에 대응
 */
public record MlPredictResponse(
    @JsonProperty("model_name")    String modelName,
    @JsonProperty("version")       String version,
    @JsonProperty("task")          String task,
    @JsonProperty("prediction")    Double prediction,       // 분류: 0.0/1.0, 회귀: 연속값
    @JsonProperty("prediction_label") String predictionLabel,
    @JsonProperty("probability")   Double probability,      // 분류: 양성 확률 (0~1)
    @JsonProperty("score")         Double score,            // 이상 탐지: 이상 점수
    @JsonProperty("threshold")     Double threshold,
    @JsonProperty("latency_ms")    Double latencyMs,
    @JsonProperty("request_id")    String requestId,
    @JsonProperty("warnings")      List<String> warnings
) {
    /** 예측 결과가 양성(위험)인지 판단 */
    public boolean isPositive() {
        return prediction != null && prediction >= 0.5;
    }

    /** 위험도 레벨 반환 (probability 기반) */
    public String riskLevel() {
        if (probability == null) return "UNKNOWN";
        if (probability >= 0.70) return "HIGH";
        if (probability >= 0.40) return "MEDIUM";
        return "LOW";
    }
}
```

---

### 3.3 MlApiResponse (공통 Envelope)

```java
package com.fdam.spring.client.dto;

import com.fasterxml.jackson.annotation.JsonProperty;

/**
 * ML Studio 모든 API 응답의 공통 Envelope
 * ApiResponse<T> 스키마에 대응
 */
public record MlApiResponse<T>(
    @JsonProperty("success")    boolean success,
    @JsonProperty("message")    String message,
    @JsonProperty("data")       T data,
    @JsonProperty("request_id") String requestId
) {}
```

---

### 3.4 MlBatchPredictResponse

```java
package com.fdam.spring.client.dto;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;
import java.util.Map;

/**
 * POST /predict/{model_name}/batch 응답 DTO
 */
public record MlBatchPredictResponse(
    @JsonProperty("model_name")  String modelName,
    @JsonProperty("version")     String version,
    @JsonProperty("n_rows")      int nRows,
    @JsonProperty("output_path") String outputPath,   // null if save_output=false
    @JsonProperty("preview")     List<Map<String, Object>> preview  // 상위 5행
) {}
```

---

### 3.5 MlModelSummaryResponse

```java
package com.fdam.spring.client.dto;

import com.fasterxml.jackson.annotation.JsonProperty;

/**
 * GET /models 응답 아이템 DTO
 */
public record MlModelSummaryResponse(
    @JsonProperty("model_name")           String modelName,
    @JsonProperty("task")                 String task,
    @JsonProperty("version_count")        int versionCount,
    @JsonProperty("latest_version")       String latestVersion,
    @JsonProperty("production_version")   String productionVersion,   // null if no production
    @JsonProperty("latest_status")        String latestStatus,
    @JsonProperty("latest_created_at")    String latestCreatedAt,
    @JsonProperty("latest_algorithm")     String latestAlgorithm,
    @JsonProperty("latest_primary_metric") String latestPrimaryMetric,
    @JsonProperty("latest_primary_value")  double latestPrimaryValue
) {
    /** production 버전이 있는지 확인 */
    public boolean hasProductionVersion() {
        return productionVersion != null && !productionVersion.isBlank();
    }
}
```

---

### 3.6 MlModelVersionResponse

```java
package com.fdam.spring.client.dto;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.Map;

/**
 * GET /models/{model_name}/{version} 응답 DTO
 * feature_schema 포함 — 컬럼 매핑 검증에 활용
 */
public record MlModelVersionResponse(
    @JsonProperty("model_name")      String modelName,
    @JsonProperty("version")         String version,
    @JsonProperty("task")            String task,
    @JsonProperty("algorithm")       String algorithm,
    @JsonProperty("status")          String status,
    @JsonProperty("model_dir")       String modelDir,
    @JsonProperty("primary_metric")  String primaryMetric,
    @JsonProperty("primary_value")   double primaryValue,
    @JsonProperty("created_at")      String createdAt,
    @JsonProperty("metrics")         Map<String, Object> metrics,
    @JsonProperty("feature_schema")  MlFeatureSchema featureSchema
) {}

/**
 * feature_schema 내부 구조
 */
public record MlFeatureSchema(
    @JsonProperty("numeric_features")    List<String> numericFeatures,
    @JsonProperty("categorical_features") List<String> categoricalFeatures,
    @JsonProperty("exclude_columns")     List<String> excludeColumns,
    @JsonProperty("feature_names")       List<String> featureNames
) {}
```

---

### 3.7 MlPredictionResultDto (프담 내부 저장/표시용)

```java
package com.fdam.spring.service.dto;

import java.time.LocalDateTime;

/**
 * ML Studio 예측 결과를 프담 내부에서 표현하는 DTO
 * ai_prediction_result 테이블에서 로드하거나 실시간 예측 결과로 구성
 */
public record MlPredictionResultDto(
    String storeId,
    String companyId,
    String brandId,
    String modelName,
    String modelVersion,
    String modelTypeCode,           // "sales_drop_prediction" | "procurement_risk" 등
    boolean hasPrediction,          // 예측 결과 존재 여부 (false면 Fallback)
    Integer prediction,             // 0 또는 1 (분류), null이면 실패
    Double probability,             // 양성 확률 (0~1)
    String riskLevel,               // "HIGH" | "MEDIUM" | "LOW" | "UNKNOWN"
    String displayMessage,          // 화면 표시 메시지 (아래 규칙 참조)
    String fallbackReason,          // 실패 시 코드: ML_STUDIO_UNREACHABLE 등
    String requestId,               // ML Studio 발급 request_id
    LocalDateTime predictedAt,
    Double latencyMs
) {
    /**
     * 매출 하락 예측 결과 → 화면 표시 메시지 생성
     * - prediction=1, probability>=0.7 → "매출 하락 위험 높음 (HIGH)"
     * - prediction=1, probability>=0.4 → "매출 하락 위험 중간 (MEDIUM)"
     * - prediction=0                   → "정상 범위 (LOW)"
     * - hasPrediction=false            → "AI 예측 준비 중"
     */
    public static String buildDisplayMessage(String modelTypeCode, boolean hasPrediction,
            Integer prediction, Double probability) {
        if (!hasPrediction) return "AI 예측 준비 중";

        return switch (modelTypeCode) {
            case "sales_drop_prediction" -> buildSalesDropMessage(prediction, probability);
            case "procurement_risk" -> buildProcurementRiskMessage(prediction, probability);
            default -> buildGenericMessage(prediction, probability);
        };
    }

    private static String buildSalesDropMessage(Integer prediction, Double probability) {
        if (prediction == null) return "예측 불가";
        if (prediction == 0) return "정상 범위";
        double prob = probability != null ? probability : 0.0;
        if (prob >= 0.70) return String.format("매출 하락 위험 높음 (%.0f%%)", prob * 100);
        if (prob >= 0.40) return String.format("매출 하락 위험 중간 (%.0f%%)", prob * 100);
        return "매출 하락 위험 낮음";
    }

    // ⚠️ 사입 관련: "확정" "적발" 표현 절대 사용 금지
    private static String buildProcurementRiskMessage(Integer prediction, Double probability) {
        if (prediction == null) return "예측 불가";
        if (prediction == 0) return "정상 구매 패턴";
        double prob = probability != null ? probability : 0.0;
        if (prob >= 0.70) return "본사 물류 구매 점검 필요 (비정상 구매 패턴 가능성)";
        if (prob >= 0.40) return "구매 이상 신호 감지 (점검 권고)";
        return "사입 의심 패턴 (경미)";
    }

    private static String buildGenericMessage(Integer prediction, Double probability) {
        if (prediction == null) return "예측 불가";
        double prob = probability != null ? probability : 0.0;
        return String.format("예측값: %d (확률: %.0f%%)", prediction, prob * 100);
    }
}
```

---

### 3.8 MlFeatureTemplateDto

```java
package com.fdam.spring.client.dto;

import com.fasterxml.jackson.annotation.JsonProperty;

/**
 * GET /feature-templates/{template_id} 응답 DTO
 * 컬럼 매핑 검증에 활용
 */
public record MlFeatureTemplateDto(
    @JsonProperty("template_id")     String templateId,
    @JsonProperty("template_name")   String templateName,
    @JsonProperty("model_type_code") String modelTypeCode,
    @JsonProperty("task")            String task,
    @JsonProperty("target_column")   String targetColumn,
    @JsonProperty("scope_type")      String scopeType,
    @JsonProperty("workspace_id")    String workspaceId,
    @JsonProperty("company_id")      String companyId,
    @JsonProperty("brand_id")        String brandId,
    @JsonProperty("description")     String description,
    @JsonProperty("created_at")      String createdAt
) {}
```

---

### 3.9 MlErrorResponse

```java
package com.fdam.spring.client.dto;

/**
 * ML Studio API 오류 응답 DTO
 * HTTP 4xx/5xx 응답 시 detail 필드 파싱용
 */
public record MlErrorResponse(
    boolean success,
    String message,
    Object detail    // String 또는 List<Map> (422 Validation Error 시)
) {}
```

---

## 4. Spring Client 구현

### 4.1 의존성 (build.gradle)

```gradle
dependencies {
    // Spring Boot 3.2+: RestClient 내장 (별도 의존성 없음)
    implementation 'org.springframework.boot:spring-boot-starter-web'

    // Retry 정책
    implementation 'org.springframework.retry:spring-retry'
    implementation 'org.springframework.boot:spring-boot-starter-aop'

    // HttpComponents (타임아웃 정밀 제어)
    implementation 'org.apache.httpcomponents.client5:httpclient5'

    // Jackson (JSON 직렬화, Spring Boot 기본 내장)
    // implementation 'com.fasterxml.jackson.core:jackson-databind'

    // WebClient (선택: 비동기 배치 예측 시)
    // implementation 'org.springframework.boot:spring-boot-starter-webflux'

    // 테스트
    testImplementation 'com.github.tomakehurst:wiremock-standalone:3.3.1'
}
```

---

### 4.2 application.yml 설정

```yaml
fdam:
  ml-studio:
    base-url: ${ML_STUDIO_BASE_URL:http://localhost:8000}
    api-key: ${FDAM_ML_API_KEY:}          # 환경변수로 주입, 소스코드 하드코딩 금지
    connect-timeout-ms: 3000
    read-timeout-ms: 10000                 # 단건 예측 기본
    batch-read-timeout-ms: 60000           # 배치 예측 (행 수에 따라 조정)
    retry:
      max-attempts: 3
      backoff-initial-ms: 500
      backoff-multiplier: 2.0
    logging:
      mask-api-key: true                   # 로그에서 API Key 마스킹
      log-request-body: false              # feature 원시값 로그 금지
```

---

### 4.3 RestClient Bean 설정 (권장)

```java
package com.fdam.spring.client.config;

import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;
import java.util.concurrent.TimeUnit;

@Configuration
public class MlStudioClientConfig {

    @Value("${fdam.ml-studio.base-url}")
    private String baseUrl;

    @Value("${fdam.ml-studio.api-key}")
    private String apiKey;

    @Value("${fdam.ml-studio.connect-timeout-ms:3000}")
    private int connectTimeoutMs;

    @Value("${fdam.ml-studio.read-timeout-ms:10000}")
    private int readTimeoutMs;

    @Bean("mlStudioRestClient")
    public RestClient mlStudioRestClient() {
        RequestConfig requestConfig = RequestConfig.custom()
            .setConnectTimeout(connectTimeoutMs, TimeUnit.MILLISECONDS)
            .setResponseTimeout(readTimeoutMs, TimeUnit.MILLISECONDS)
            .build();

        CloseableHttpClient httpClient = HttpClients.custom()
            .setDefaultRequestConfig(requestConfig)
            .build();

        return RestClient.builder()
            .baseUrl(baseUrl)
            .defaultHeader("X-API-Key", apiKey)   // API Key: 모든 요청에 자동 포함
            .defaultHeader("Content-Type", "application/json")
            .requestFactory(new HttpComponentsClientHttpRequestFactory(httpClient))
            .defaultStatusHandler(
                status -> status.is4xxClientError() || status.is5xxServerError(),
                (request, response) -> {
                    // HTTP 오류를 MlStudioException으로 변환
                    throw new MlStudioException(
                        "ML Studio API error: " + response.getStatusCode(),
                        response.getStatusCode().value()
                    );
                }
            )
            .build();
    }

    @Bean("mlStudioBatchRestClient")
    public RestClient mlStudioBatchRestClient(
            @Value("${fdam.ml-studio.batch-read-timeout-ms:60000}") int batchTimeout) {
        RequestConfig batchConfig = RequestConfig.custom()
            .setConnectTimeout(connectTimeoutMs, TimeUnit.MILLISECONDS)
            .setResponseTimeout(batchTimeout, TimeUnit.MILLISECONDS)
            .build();

        CloseableHttpClient httpClient = HttpClients.custom()
            .setDefaultRequestConfig(batchConfig)
            .build();

        return RestClient.builder()
            .baseUrl(baseUrl)
            .defaultHeader("X-API-Key", apiKey)
            .requestFactory(new HttpComponentsClientHttpRequestFactory(httpClient))
            .build();
    }
}
```

---

### 4.4 MlStudioPredictClient (핵심 클라이언트)

```java
package com.fdam.spring.client;

import com.fdam.spring.client.dto.*;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.retry.annotation.Backoff;
import org.springframework.retry.annotation.Recover;
import org.springframework.retry.annotation.Retryable;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.multipart.MultipartFile;
import java.util.List;
import java.util.Optional;

@Slf4j
@Component
@RequiredArgsConstructor
public class MlStudioPredictClient {

    @Qualifier("mlStudioRestClient")
    private final RestClient restClient;

    @Qualifier("mlStudioBatchRestClient")
    private final RestClient batchRestClient;

    /**
     * 단건 예측 (POST /predict/{model_name})
     *
     * 실패 시 최대 3회 재시도 (500ms → 1000ms → 2000ms 대기).
     * 422 (feature 오류), 404 (모델 없음)는 재시도 제외.
     *
     * @param modelName 모델명 (예: "sales_drop_predictor")
     * @param request   예측 요청 DTO
     * @return Optional.empty() if fallback triggered
     */
    @Retryable(
        retryFor = { MlStudioException.class },
        noRetryFor = { MlStudioFeatureException.class, MlStudioNotFoundException.class },
        maxAttempts = 3,
        backoff = @Backoff(delay = 500, multiplier = 2.0)
    )
    public Optional<MlPredictResponse> predict(String modelName, MlPredictRequest request) {
        log.debug("ML Studio predict: model={}, caller={}", modelName, request.caller());

        MlApiResponse<MlPredictResponse> response = restClient.post()
            .uri("/predict/{model_name}", modelName)
            .body(request)
            .retrieve()
            .body(new ParameterizedTypeReference<MlApiResponse<MlPredictResponse>>() {});

        if (response == null || !response.success() || response.data() == null) {
            log.warn("ML Studio predict returned empty response for model={}", modelName);
            return Optional.empty();
        }

        log.debug("ML Studio predict OK: requestId={}, latency={}ms",
            response.data().requestId(), response.data().latencyMs());
        return Optional.of(response.data());
    }

    /** 단건 예측 실패 시 Fallback */
    @Recover
    public Optional<MlPredictResponse> predictFallback(
            MlStudioException ex, String modelName, MlPredictRequest request) {
        log.warn("ML Studio predict fallback: model={}, error={}", modelName, ex.getMessage());
        return Optional.empty();
    }

    /**
     * 헬스체크 (GET /health)
     *
     * @return true if ML Studio is healthy
     */
    public boolean isHealthy() {
        try {
            var response = restClient.get()
                .uri("/health")
                .retrieve()
                .body(new ParameterizedTypeReference<MlApiResponse<Object>>() {});
            return response != null && response.success();
        } catch (Exception ex) {
            log.error("ML Studio health check failed: {}", ex.getMessage());
            return false;
        }
    }

    /**
     * 모델 목록 조회 (GET /models)
     */
    public List<MlModelSummaryResponse> listModels() {
        var response = restClient.get()
            .uri("/models")
            .retrieve()
            .body(new ParameterizedTypeReference<MlApiResponse<List<MlModelSummaryResponse>>>() {});
        return response != null && response.data() != null ? response.data() : List.of();
    }

    /**
     * 모델 버전 상세 조회 - feature_schema 포함 (GET /models/{name}/{version})
     */
    public Optional<MlModelVersionResponse> getModelVersion(String modelName, String version) {
        try {
            var response = restClient.get()
                .uri("/models/{modelName}/{version}", modelName, version)
                .retrieve()
                .body(new ParameterizedTypeReference<MlApiResponse<MlModelVersionResponse>>() {});
            return response != null ? Optional.ofNullable(response.data()) : Optional.empty();
        } catch (MlStudioNotFoundException ex) {
            return Optional.empty();
        }
    }

    /**
     * Feature Template 조회 (GET /feature-templates/{template_id})
     * 컬럼 매핑 검증 시 활용
     */
    public Optional<MlFeatureTemplateDto> getFeatureTemplate(String templateId) {
        try {
            var response = restClient.get()
                .uri("/feature-templates/{templateId}", templateId)
                .retrieve()
                .body(new ParameterizedTypeReference<MlApiResponse<MlFeatureTemplateDto>>() {});
            return response != null ? Optional.ofNullable(response.data()) : Optional.empty();
        } catch (Exception ex) {
            log.warn("Feature template not found: templateId={}", templateId);
            return Optional.empty();
        }
    }
}
```

---

### 4.5 예외 클래스

```java
package com.fdam.spring.client;

public class MlStudioException extends RuntimeException {
    private final int statusCode;
    public MlStudioException(String message, int statusCode) {
        super(message);
        this.statusCode = statusCode;
    }
    public int getStatusCode() { return statusCode; }
}

/** 422 Unprocessable Entity - feature 스키마 불일치 */
public class MlStudioFeatureException extends MlStudioException {
    public MlStudioFeatureException(String message) { super(message, 422); }
}

/** 404 Not Found - 모델 없음 */
public class MlStudioNotFoundException extends MlStudioException {
    public MlStudioNotFoundException(String message) { super(message, 404); }
}
```

---

### 4.6 AiPredictionService (비즈니스 레이어)

```java
package com.fdam.spring.service;

import com.fdam.spring.client.MlStudioPredictClient;
import com.fdam.spring.client.dto.MlPredictRequest;
import com.fdam.spring.client.dto.MlPredictResponse;
import com.fdam.spring.service.dto.MlPredictionResultDto;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import java.time.LocalDateTime;
import java.util.Map;
import java.util.Optional;

@Slf4j
@Service
@RequiredArgsConstructor
public class AiPredictionService {

    private final MlStudioPredictClient mlStudioClient;
    private final AiPredictionResultRepository predictionResultRepository;

    /**
     * 가맹점 매출 하락 예측 (실시간 단건)
     *
     * @param storeId    가맹점 ID
     * @param companyId  고객사 ID
     * @param brandId    브랜드 ID
     * @param features   feature key-value (store_ai_features_daily에서 조회한 값)
     * @return           예측 결과 DTO (실패 시 hasPrediction=false)
     */
    public MlPredictionResultDto predictSalesDrop(
            String storeId, String companyId, String brandId, Map<String, Object> features) {

        String modelName = "sales_drop_predictor";
        MlPredictRequest request = MlPredictRequest.of(features, "fdam-spring-realtime");

        Optional<MlPredictResponse> result = mlStudioClient.predict(modelName, request);

        if (result.isEmpty()) {
            return MlPredictionResultDto.of(storeId, companyId, brandId, modelName,
                "sales_drop_prediction", false, null, null, "ML_STUDIO_UNREACHABLE");
        }

        MlPredictResponse response = result.get();
        Integer prediction = response.prediction() != null ? response.prediction().intValue() : null;

        String displayMessage = MlPredictionResultDto.buildDisplayMessage(
            "sales_drop_prediction", true, prediction, response.probability());

        return MlPredictionResultDto.builder()
            .storeId(storeId)
            .companyId(companyId)
            .brandId(brandId)
            .modelName(modelName)
            .modelVersion(response.version())
            .modelTypeCode("sales_drop_prediction")
            .hasPrediction(true)
            .prediction(prediction)
            .probability(response.probability())
            .riskLevel(response.riskLevel())
            .displayMessage(displayMessage)
            .requestId(response.requestId())
            .predictedAt(LocalDateTime.now())
            .latencyMs(response.latencyMs())
            .build();
    }

    /**
     * 사입 의심 패턴 탐지 (비정상 구매 패턴 분석)
     *
     * ⚠️ 중요: prediction=1은 "본사 물류 구매 점검 필요" 신호.
     *         "사입 확정", "사입 적발" 표현 절대 사용 금지.
     */
    public MlPredictionResultDto detectProcurementRisk(
            String storeId, String companyId, String brandId, Map<String, Object> features) {

        String modelName = "procurement_risk_detector";
        MlPredictRequest request = MlPredictRequest.of(features, "fdam-spring-procurement");

        Optional<MlPredictResponse> result = mlStudioClient.predict(modelName, request);

        if (result.isEmpty()) {
            return MlPredictionResultDto.of(storeId, companyId, brandId, modelName,
                "procurement_risk", false, null, null, "ML_STUDIO_UNREACHABLE");
        }

        MlPredictResponse response = result.get();
        Integer prediction = response.prediction() != null ? response.prediction().intValue() : null;

        String displayMessage = MlPredictionResultDto.buildDisplayMessage(
            "procurement_risk", true, prediction, response.probability());

        return MlPredictionResultDto.builder()
            .storeId(storeId)
            .companyId(companyId)
            .brandId(brandId)
            .modelName(modelName)
            .modelVersion(response.version())
            .modelTypeCode("procurement_risk")
            .hasPrediction(true)
            .prediction(prediction)
            .probability(response.probability())
            .riskLevel(response.riskLevel())
            .displayMessage(displayMessage)
            .requestId(response.requestId())
            .predictedAt(LocalDateTime.now())
            .latencyMs(response.latencyMs())
            .build();
    }
}
```

---

### 4.7 WebClient 비동기 예시 (선택: 배치 처리 시)

```java
package com.fdam.spring.client;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import java.time.Duration;
import java.util.List;
import java.util.Map;

/**
 * WebClient 기반 비동기 예측 클라이언트
 * 사용 시점: 다수 가맹점 병렬 배치 예측 (MVC 스택에서는 RestClient 권장)
 */
@Component
public class MlStudioAsyncPredictClient {

    private final WebClient webClient;

    public MlStudioAsyncPredictClient(
            @Value("${fdam.ml-studio.base-url}") String baseUrl,
            @Value("${fdam.ml-studio.api-key}") String apiKey) {
        this.webClient = WebClient.builder()
            .baseUrl(baseUrl)
            .defaultHeader("X-API-Key", apiKey)
            .build();
    }

    /**
     * 여러 가맹점 병렬 예측 (Flux)
     * 예: 100개 가맹점 동시 예측 → 순차 대비 수십 배 빠름
     */
    public Flux<MlPredictResponse> predictAll(
            String modelName, List<Map<String, Object>> featuresList) {
        return Flux.fromIterable(featuresList)
            .flatMap(features -> predictAsync(modelName, features), 10) // 최대 10개 병렬
            .onErrorContinue((ex, features) ->
                log.warn("Prediction failed for features, skipping: {}", ex.getMessage()));
    }

    private Mono<MlPredictResponse> predictAsync(String modelName, Map<String, Object> features) {
        return webClient.post()
            .uri("/predict/{model_name}", modelName)
            .bodyValue(MlPredictRequest.of(features, "fdam-spring-async"))
            .retrieve()
            .bodyToMono(new ParameterizedTypeReference<MlApiResponse<MlPredictResponse>>() {})
            .timeout(Duration.ofSeconds(15))
            .map(MlApiResponse::data)
            .onErrorReturn(null);  // 실패 시 null 반환 (상위에서 필터링)
    }
}
```

---

## 5. Timeout / Retry 정책 요약

| 항목 | 단건 예측 | 배치 예측 |
|------|-----------|-----------|
| Connect Timeout | 3초 | 3초 |
| Read Timeout | 10초 | 60초 |
| Retry 횟수 | 최대 3회 | 최대 1회 |
| Retry 대기 | 500ms → 1000ms → 2000ms | 2000ms |
| Fallback | hasPrediction=false 반환 | 빈 결과로 처리 |

**Retry 비적용 케이스:**

| 상태 코드 | 이유 | 처리 |
|-----------|------|------|
| `422` | feature 스키마 불일치. 재시도 무의미 | 개발팀 알림, WARN 로그 |
| `401` | API Key 오류. 즉시 운영팀 알림 | ERROR 로그 + 슬랙 알림 |
| `404` | 모델 없음. 재시도 무의미 | WARN 로그, 모델 배포 확인 |

---

## 6. 오류 처리 정책

| 오류 유형 | 처리 방식 | 화면 표시 |
|-----------|-----------|-----------|
| Connection Refused / Timeout | Fallback 반환 | "AI 예측 준비 중" |
| 401 Unauthorized | 즉시 운영팀 알림 | "AI 서비스 점검 중" |
| 404 Not Found | WARN 로그, 모델 배포 확인 | "AI 예측 준비 중" |
| 422 Unprocessable | 개발팀 알림 (feature 매핑 오류) | "AI 예측 준비 중" |
| 500 Server Error | Retry 후 Fallback | "AI 예측 준비 중" |

**핵심 원칙**: AI 예측 실패가 프담 서비스를 중단시켜서는 안 된다.

---

## 7. 프담 DB 저장 설계

### 7.1 ai_prediction_result (예측 결과 저장)

```sql
CREATE TABLE ai_prediction_result (
    id              BIGINT          PRIMARY KEY AUTO_INCREMENT,

    -- 요청 추적
    request_id      VARCHAR(100)    NOT NULL COMMENT 'ML Studio request_id (req_YYYYMMDD_...)',

    -- 식별자
    company_id      VARCHAR(64)     NOT NULL,
    brand_id        VARCHAR(64)     NOT NULL,
    store_id        VARCHAR(64)     NOT NULL,

    -- 모델 정보
    model_type_code VARCHAR(100)    NOT NULL COMMENT 'sales_drop_prediction | procurement_risk 등',
    model_name      VARCHAR(200)    NOT NULL COMMENT '예: sales_drop_predictor',
    model_version   VARCHAR(20)     NOT NULL COMMENT '예: v1',

    -- 예측 결과
    prediction      DECIMAL(10, 6)  COMMENT '예측값 (분류: 0/1, 회귀: 실수)',
    prediction_label VARCHAR(50)    COMMENT '예측 레이블 문자열',
    probability     DECIMAL(10, 6)  COMMENT '분류 시 양성 확률 (0~1)',
    risk_level      VARCHAR(10)     COMMENT 'HIGH | MEDIUM | LOW | UNKNOWN',

    -- 입력 feature 해시 (원본 저장 대신 해시만)
    input_hash      VARCHAR(64)     COMMENT 'SHA-256 of input JSON (중복/재현 추적용)',

    -- 성능 메타
    latency_ms      DECIMAL(10, 2)  COMMENT 'ML Studio 응답 시간 (ms)',

    -- 배치/날짜 구분
    is_batch        TINYINT(1)      NOT NULL DEFAULT 0 COMMENT '0=실시간, 1=배치',
    base_date       DATE            COMMENT '예측 기준일 (배치 예측 시 필수)',

    -- 상태
    success         TINYINT(1)      NOT NULL DEFAULT 1 COMMENT '1=성공, 0=Fallback',
    fallback_reason VARCHAR(50)     COMMENT 'ML_STUDIO_UNREACHABLE | FEATURE_SCHEMA_MISMATCH 등',
    caller          VARCHAR(100)    COMMENT '호출자 (fdam-spring-batch 등)',

    created_at      DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,

    -- 인덱스
    INDEX idx_store_model_date (store_id, model_name, base_date),
    INDEX idx_request_id (request_id),
    INDEX idx_company_brand_date (company_id, brand_id, base_date),
    INDEX idx_risk_level_date (risk_level, base_date),
    INDEX idx_model_type_date (model_type_code, base_date),
    INDEX idx_success_date (success, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='ML Studio 예측 결과 저장 테이블';
```

**저장 정책:**

| 케이스 | 저장 여부 | 근거 |
|--------|-----------|------|
| 단건 예측 (실시간 화면 조회) | 선택적 (Redis 캐시 우선) | 매 조회마다 저장 시 DB 부하 |
| 일일 배치 예측 | **필수 저장** | 화면 표시, 이력 추적 |
| 위험 매장 탐지 결과 | **필수 저장** | 운영팀 액션 이력 관리 |

**권장 전략**: 실시간 단건 예측은 Redis 캐시 (TTL 1시간). 배치 예측 결과만 DB 저장.

---

### 7.2 prediction_call_log (호출 이력, 모니터링용)

```sql
CREATE TABLE prediction_call_log (
    id              BIGINT          PRIMARY KEY AUTO_INCREMENT,
    model_name      VARCHAR(200)    NOT NULL,
    caller          VARCHAR(100),
    success         TINYINT(1)      NOT NULL,
    fallback_reason VARCHAR(50),
    latency_ms      DECIMAL(10, 2),
    request_id      VARCHAR(100),
    created_at      DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_model_created (model_name, created_at),
    INDEX idx_success (success, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='ML Studio 호출 이력 (성공률/응답시간 모니터링)';
```

---

### 7.3 store_ai_features_daily (가맹점 feature 집계)

```sql
CREATE TABLE store_ai_features_daily (
    id                  BIGINT          PRIMARY KEY AUTO_INCREMENT,
    company_id          VARCHAR(64)     NOT NULL,
    brand_id            VARCHAR(64)     NOT NULL,
    store_id            VARCHAR(64)     NOT NULL,
    base_date           DATE            NOT NULL,

    -- 매출 feature (sales_drop_prediction 모델)
    pos_sales_amount    BIGINT          COMMENT 'POS 월 매출액 (원)',
    sales_30d           BIGINT          COMMENT '최근 30일 매출',
    sales_60d           BIGINT          COMMENT '최근 60일 매출',
    sales_growth_rate   DECIMAL(10, 4)  COMMENT '전월 대비 성장률',
    qscv_score          DECIMAL(5, 2)   COMMENT 'QSCV 총점',
    cs_count            INT             COMMENT 'CS 건수',
    delivery_ratio      DECIMAL(5, 4)   COMMENT '배달 비율',
    region              VARCHAR(20),
    store_type          VARCHAR(20),

    -- 사입 feature (procurement_risk 모델)
    logistics_purchase_amount  BIGINT   COMMENT '본사 물류 구매액',
    purchase_to_sales_ratio    DECIMAL(10, 4) COMMENT '구매/매출 비율',
    purchase_ratio_vs_brand_avg DECIMAL(10, 4),
    required_item_missing_count INT,
    main_item_purchase_qty     INT,
    main_item_sales_ratio      DECIMAL(10, 4),
    pos_sales_growth_rate      DECIMAL(10, 4),
    purchase_growth_rate       DECIMAL(10, 4),
    menu_sales_count           INT,
    expected_purchase_qty      BIGINT,
    purchase_gap_rate          DECIMAL(10, 4),

    created_at          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    UNIQUE KEY uq_store_date (store_id, base_date),
    INDEX idx_company_brand_date (company_id, brand_id, base_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

---

## 8. 프담 화면 연동 후보

### 8.1 기존 화면 연동 (Phase 6-C 우선 대상)

| 화면 | 연동 위치 | AI 정보 | 구현 난이도 |
|------|-----------|---------|------------|
| **가맹점 상세 화면** | 정보 패널 우측 | 매출 하락 위험도 | ⭐⭐ 중간 |
| **운영관리 대시보드** | 요약 카드/경고 배너 | 위험 가맹점 건수 | ⭐⭐⭐ 높음 |
| **매출분석 화면** | 차트 하단 | 다음 달 매출 하락 예측 | ⭐⭐⭐ 높음 |

### 8.2 신규 화면 후보 (Phase 6-E 이후)

| 화면명 | 설명 | 우선순위 |
|--------|------|----------|
| **AI 운영진단 화면** | 가맹점별 AI 진단 결과 종합 (매출/QSCV/사입) | Phase 6-E |
| **위험 매장 리스트** | 위험도 HIGH 가맹점 목록, 상태별 필터링 | Phase 6-E |
| **AI 예측 이력** | 특정 가맹점 예측 이력 타임라인 | Phase 6-F |
| **사입 의심 패턴 점검 화면** | 본사 물류 구매 이상 신호 가맹점 목록, 점검 상태 관리 | Phase 6-E |

> ⚠️ **사입 의심 패턴 점검 화면 명칭 주의**: "사입 적발 화면" "사입 확정 목록" 등의 표현 사용 금지.
> 화면 명칭 권장: "본사 물류 구매 점검 대상 관리", "구매 이상 신호 점검"

### 8.3 가맹점 상세 화면 AI 패널 예시

```
┌─────────────────────────────────────────────────┐
│  🤖 AI 진단 결과                    기준일: 2026-06 │
│                                                   │
│  매출 하락 위험    ██████░░░░  62%  ⚠️ HIGH        │
│  구매 패턴        ████░░░░░░  41%  ℹ️ 점검 권고    │
│                                                   │
│  ※ 예측 결과는 참고용입니다. 모델: v1             │
│  [상세 진단 보기]                                  │
└─────────────────────────────────────────────────┘
```

---

## 9. 보안 정책

### 9.1 API Key 관리

| 환경 | 관리 방식 |
|------|-----------|
| 로컬 개발 | `application-local.yml`, `.gitignore` 처리 |
| CI/CD | GitHub Actions Secret 또는 Jenkins Credential |
| 운영 서버 | Kubernetes Secret 또는 HashiCorp Vault |

**규칙:**
- 소스코드 하드코딩 절대 금지
- 90일마다 API Key 로테이션
- 로그에 API Key 원문 노출 금지 (마스킹 필수)
- API Key 노출 시 즉시 폐기 후 신규 발급

### 9.2 데이터 전송 원칙

```
전송 허용:
  - 집계된 수치 (sales_30d, qscv_score, purchase_to_sales_ratio 등)
  - 가맹점 ID, 지역, 매장 유형
  - 기준일자, 브랜드 ID

전송 금지:
  - 점주 개인정보 (이름, 연락처, 주민번호)
  - 가맹계약 세부 조건
  - 원시 거래 데이터 (개별 주문 내역)
  - 고객 개인정보
```

### 9.3 사용자 권한별 AI 결과 조회

| 역할 | 조회 가능 범위 |
|------|---------------|
| ROLE_SUPER_ADMIN | 전체 회사, 전체 가맹점 |
| ROLE_COMPANY_ADMIN | 자사 가맹점 전체 |
| ROLE_BRAND_MANAGER | 담당 브랜드 가맹점 |
| ROLE_STORE_MANAGER | 본인 가맹점만 |
| ROLE_VIEWER | AI 예측 결과 조회 불가 |

---

## 10. 첫 PoC 추천 기능

### 10.1 비교표 (Phase 6-H 이후 업데이트)

| 항목 | 매출 하락 예측 | 사입 의심 패턴 탐지 |
|------|---------------|---------------------|
| **비즈니스 임팩트** | ⭐⭐⭐ 매우 높음 | ⭐⭐ 높음 |
| **데이터 가용성** | ⭐⭐⭐ 높음 (매출 DB 충분) | ⭐⭐ 중간 (본사 물류 DB 연결 필요) |
| **현재 PoC 모델** | ✅ `sales_drop_predictor` 존재 | ✅ `procurement_risk_detector` (Phase 6-H) |
| **샘플 데이터** | ✅ sample_classification.csv | ✅ sample_procurement_risk.csv |
| **Spring 연동 복잡도** | ⭐ 낮음 | ⭐ 낮음 (동일 API) |
| **화면 표시 직관성** | ⭐⭐⭐ 높음 | ⭐⭐ 중간 (표현 주의 필요) |
| **오탐 허용도** | ⭐⭐⭐ 높음 | ⭐ 낮음 (오탐 시 분쟁 가능) |
| **필요 데이터** | 매출 DB + QSCV | 본사 물류 구매 DB + POS |

### 10.2 PoC 순위 결정

```
1순위: 매출 하락 예측 ✅ 강력 권장
  근거:
  - sales_drop_predictor 모델 이미 존재 (Phase 6-H 기준)
  - 필요 feature 모두 매출 DB에서 확보 가능
  - "다음 달 매출 하락 확률 62%" 표시가 직관적
  - 오탐 허용도 높아 초기 PoC에 적합
  - Spring 연동이 가장 단순 (JSON input, 이진 분류 결과)

2순위: 사입 의심 패턴 탐지
  근거:
  - procurement_risk_detector 모델 PoC 완료 (Phase 6-H)
  - 본사 물류 구매 DB 연결 필요 (데이터 준비 시간 추가)
  - ⚠️ 표현 규칙 엄수 필요 ("사입 확정" 절대 사용 금지)
  - 충분한 실제 데이터 검증 후 착수 권장

3순위: QSCV 리스크 예측
  근거: 데이터 준비는 중간 수준, QSCV 항목별 세부 점수 feature 필요
```

### 10.3 첫 PoC 진행 로드맵

```
Week 1~2: Spring Client 모듈 구축 (Phase 6-A)
  → RestClient Bean 설정
  → GET /health 호출 확인
  → POST /predict/sales_drop_predictor 단건 호출 성공
  → MlPredictResponseDto 파싱 확인

Week 3~4: Feature Table + 단건 연동 (Phase 6-B + 6-C)
  → store_ai_features_daily 테이블 생성
  → 10개 가맹점 30일치 샘플 데이터 적재
  → 가맹점 상세 화면에 AI 예측 결과 패널 표시

Week 5~6: 검증
  → 실제 데이터 vs 예측 결과 비교
  → 프담 운영팀 피드백 수집

Week 7~8: 배치 예측 연동 (Phase 6-D)
  → 전체 가맹점 일일 배치 예측
  → ai_prediction_result 저장
  → 위험 매장 알림

Week 9+: 화면 확장 + 모니터링 (Phase 6-E, 6-F)
```

---

## 11. Go/No-Go 기준 (PoC 검증 후 결정)

| 기준 | 목표값 | 측정 방법 |
|------|--------|-----------|
| 예측 정확도 (F1) | ≥ 0.70 | 실제 매출 하락 vs 예측 비교 (30일 추적) |
| API 평균 응답 시간 | ≤ 500ms | Spring 측 latency 로그 |
| Fallback 발생률 | ≤ 1% | ai_prediction_result 성공률 |
| 운영팀 만족도 | "유용하다" ≥ 70% | 사용자 피드백 설문 |

---

## 12. 위험 요소 및 대응

| 위험 요소 | 심각도 | 대응 방안 |
|-----------|--------|-----------|
| 실제 데이터 품질 부족 | 🔴 높음 | PoC에서 실제 데이터 100개 이상 검증 후 진행 |
| company_id / store_id 매핑 오류 | 🔴 높음 | 연동 전 ID 매핑 테이블 명세 합의 |
| feature 컬럼 불일치 | 🔴 높음 | GET /models/{name}/{version} feature_schema 기준 매핑 |
| 사입 결과 표현 오용 | 🔴 높음 | "사입 확정/적발" 표현 코드 리뷰에서 차단 |
| ML Studio 서비스 다운 | 🟡 중간 | Fallback 처리. "AI 예측 준비 중" 표시 |
| 회사별 모델 분리 필요 | 🟡 중간 | 초기 공통 모델, 데이터 충분 시 분리 검토 |
| 예측 결과 해석 오류 | 🟡 중간 | "예측 참고용" 안내 문구 명시 |
| 배치 처리 지연 | 🟢 낮음 | 배치 분할 (1000개씩), 타임아웃 조정 |

---

## 13. 다음 개발 단계 (실제 구현)

이 문서는 설계 명세만 포함한다. **실제 Spring 코드 구현은 별도 프담 백엔드 프로젝트에서 진행**한다.

| 단계 | 작업 | 담당 |
|------|------|------|
| Phase 6-A | Spring RestClient 모듈 구현 (`MlStudioClientConfig`, `MlStudioPredictClient`) | Spring 백엔드 팀 |
| Phase 6-A | DTO 클래스 구현 (이 문서의 DTO 설계 기반) | Spring 백엔드 팀 |
| Phase 6-A | WireMock 기반 단위 테스트 | Spring 백엔드 팀 |
| Phase 6-B | `store_ai_features_daily` 테이블 마이그레이션 | Spring 백엔드 팀 |
| Phase 6-B | feature 집계 배치 개발 | Spring 백엔드 팀 |
| Phase 6-C | `AiPredictionService` 구현 | Spring 백엔드 팀 |
| Phase 6-C | 가맹점 상세 화면 API 수정 | Spring 백엔드 팀 |
| Phase 6-C | 프론트 AI 예측 패널 구현 | 프담 프론트엔드 팀 |

---

## 부록

### A. FDAM ML Studio API URL

| 환경 | URL |
|------|-----|
| 로컬 개발 | `http://localhost:8000` |
| Docker Compose | `http://fdam-ml-studio:8000` |
| 운영 (예정) | `https://ml-studio.fdam.internal` |
| Swagger UI | `{BASE_URL}/docs` |

### B. 현재 사용 가능한 모델 (Phase 6-H 기준)

| model_name | task | 설명 | 상태 |
|------------|------|------|------|
| `sales_drop_predictor` | classification | 매출 하락 예측 (sample_classification.csv) | 샘플 데이터 기반 |
| `procurement_risk_detector` | classification | 사입 의심 패턴 탐지 (Phase 6-H PoC) | PoC 데이터 기반 |

> 실제 데이터 기반 모델은 프담 Spring 연동 PoC 이후 추가 학습 예정.

### C. Feature Template 목록 (Phase 6-H 기준)

| template_id | model_type_code | task | 필수 변수 수 |
|-------------|-----------------|------|------------|
| `procurement_risk_template` | procurement_risk | classification | 7개 |

### D. 사입 관련 표현 가이드

| 금지 표현 | 권장 표현 |
|-----------|-----------|
| 사입 확정 | 사입 의심 패턴 |
| 사입 적발 | 본사 물류 구매 점검 필요 |
| 불법 사입 | 비정상 구매 패턴 가능성 |
| 사입 위반 | 구매 이상 신호 감지 |
| 사입 탐지 | 사입 의심 패턴 탐지 |

---

*이 문서는 Phase 6-I 설계 완료 기준으로 작성되었습니다.*
*실제 구현 코드와 불일치 발생 시 실제 코드를 우선합니다.*
*최종 업데이트: Phase 6-H 완료 기준 (2026-06-06)*
