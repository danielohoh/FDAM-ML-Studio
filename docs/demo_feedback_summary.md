# FDAM ML Studio — 사내 시연 결과 요약

> **문서 목적**: 사내 시연 결과 기록 및 다음 개발 방향 확정  
> **기준 버전**: MVP Phase 5-A  
> **작성일**: 2026-06-05

---

## 1. 시연 일자

- **시연 일자**: 2026-06-05
- **기준 환경**: Docker Compose (Phase 5-A)
- **시연 형태**: 사내 내부 시연

---

## 2. 시연 결과 요약

전체 흐름(Dataset 업로드 → Training → Model Registry → Prediction)이 Docker Compose 환경에서 **정상 동작** 확인됨.  
별도 수정 피드백 없이 현재 방향성대로 계속 진행하기로 결정.

---

## 3. 주요 확인 사항

| 항목 | 결과 | 비고 |
|------|------|------|
| Docker Compose 실행 | ✅ 정상 | `make up` → `(healthy)` 확인 |
| Dataset 업로드 | ✅ 정상 | CSV 업로드, 컬럼 스키마, 미리보기 정상 |
| Training Job 생성 | ✅ 정상 | 학습 실행 → `success` 배지 확인 |
| Model Registry 확인 | ✅ 정상 | production 배지, 버전 상세 모달 정상 |
| 단건 Prediction | ✅ 정상 | JSON 입력 → 예측값·확률·Latency 반환 |
| 배치 Prediction | ✅ 정상 | CSV 500행 처리, 결과 CSV 저장 경로 표시 |

---

## 4. 받은 피드백

- **별도 수정 피드백 없음**
- 현재 MVP 방향성과 구현 수준에 대해 이견 없이 진행 합의

---

## 5. 현재 판단

### MVP 방향성 유지

- 기존 JSON 파일 기반 저장소는 그대로 유지
- `STORAGE_BACKEND=json` 기본값 유지 → 기존 CLI / FastAPI / React / Docker Compose 동작에 영향 없음
- 새 기능 추가 없이 안정성 확보 우선

### PostgreSQL Phase 4-B 진행 가능

- Phase 4-A (ORM 모델, Alembic 마이그레이션, 세션 팩토리) 완료 상태
- 다음 단계(Phase 4-B~4-E)는 Repository 레이어를 하나씩 전환하는 방식으로 진행
- JSON 기반과 DB 기반이 `STORAGE_BACKEND` 환경변수 하나로 전환 가능한 구조 설계 완료

---

## 6. 다음 개발 순서

### Phase 4-B: Dataset Repository 전환

- `src/repositories/dataset_repo.py` — `DatasetRepository` Protocol 정의
- `src/repositories/json/dataset_json_repo.py` — 기존 JSON 코드 래핑
- `src/repositories/postgres/dataset_pg_repo.py` — SQLAlchemy 구현
- `src/repositories/__init__.py` — `get_dataset_repository()` 팩토리 (`STORAGE_BACKEND` 분기)
- `src/api/services/` 및 `src/cli/` Dataset 관련 코드 → 팩토리 사용으로 교체
- `STORAGE_BACKEND=json` / `postgres` 양쪽 테스트 통과 확인

### Phase 4-C: Training Job Repository 전환

- `TrainingJobRepository` Protocol + JSON / PG 구현
- `src/api/services/training_service.py` → 팩토리 사용
- `src/cli/train_cmd.py` → 팩토리 사용
- 테스트: `test_api_training.py` 양쪽 백엔드 통과

### Phase 4-D: Model Registry Repository 전환

- `ModelVersionRepository` Protocol + JSON / PG 구현
- `promote_to_production` 원자적 처리 (트랜잭션 필수)
- `src/api/routers/models.py`, `src/registry/model_saver.py` → 팩토리 사용
- 테스트: `test_api_models.py` 양쪽 백엔드 통과

### Phase 4-E: Prediction Log Repository 전환

- `PredictionLogRepository` Protocol + JSON / PG 구현
- `src/serving/prediction_logger.py` → 팩토리 사용
- 테스트: `test_api_predictions.py` 양쪽 백엔드 통과

### Phase 4-F: JSON → DB 마이그레이션 스크립트 (이후)

- `scripts/migrate_json_to_postgres.py` — 기존 JSON 데이터를 DB로 UPSERT
- 멱등성 보장 (여러 번 실행해도 중복 없음)

---

## 7. 주의사항

### 기존 JSON 기반 MVP는 유지

- Phase 4-B~4-E 진행 중에도 `STORAGE_BACKEND=json`으로 기존 전체 기능이 동작해야 함
- 각 Phase 완료 후 기존 테스트 스위트 전체 통과 확인 필수

### `STORAGE_BACKEND=json` 기본값 유지

- 환경변수 미설정 시 자동으로 JSON 백엔드 사용
- DB 전환은 `.env`에서 `STORAGE_BACKEND=postgres` + `DATABASE_URL` 설정으로만 활성화
- Docker Compose 기본 설정은 변경하지 않음

### 기능별로 하나씩 PostgreSQL 전환

- Dataset → Training → Model → PredictionLog 순서로 **한 번에 하나씩** 전환
- 각 전환 단계마다:
  1. JSON Repository 래퍼 작성 (기존 코드 무수정)
  2. PG Repository 작성
  3. 팩토리 함수로 분기
  4. 양쪽 백엔드 테스트 통과 확인
  5. 커밋

### 롤백 전략

- 언제든 `STORAGE_BACKEND=json` 환경변수 하나로 즉시 복귀 가능
- PG 전환 후 문제 발생 시 JSON 파일이 그대로 디스크에 존재하므로 데이터 손실 없음

---

## 현재 저장소 상태

```
Phase 4-A ✅  — SQLAlchemy ORM 모델, Alembic 마이그레이션, async 세션 팩토리
Phase 5-A ✅  — Docker Compose MVP (backend + frontend + healthchecks)
Phase 3   ✅  — React UI (Dashboard, Datasets, Training, Models, Predictions, Settings)
Phase 2   ✅  — FastAPI (health, datasets, training, models, predictions)
Phase 1   ✅  — CLI (train, predict, model lifecycle) + Serving + Registry
```

**다음 목표: Phase 4-B Dataset Repository 전환**

---

*작성일: 2026-06-05 · FDAM ML Studio MVP Phase 5-A*
