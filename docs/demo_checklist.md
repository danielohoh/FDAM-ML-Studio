# FDAM ML Studio — 시연 체크리스트

> **용도**: 시연자가 그대로 따라하면서 진행 상황을 체크하는 실행 가이드  
> **기준**: Docker Compose MVP (Phase 5-A) · 2026-06-04  
> **예상 소요 시간**: 약 15~20분 (학습 모델 선택에 따라 가변)

---

## 사전 준비 (시연 전날 또는 당일 오전)

### 환경 요구사항

- [ ] Docker Desktop 실행 중 확인 (상단 메뉴바 아이콘)
- [ ] 인터넷 연결 확인 (첫 빌드 시 이미지 다운로드 필요)
- [ ] 포트 `8000`, `5173` 미사용 확인

```bash
lsof -i :8000
lsof -i :5173
# 출력 없으면 OK
```

---

## 사전 실행 명령어

### 1단계: 서비스 기동

```bash
# 프로젝트 폴더로 이동
cd /path/to/FDAM_ML_Studio

# 서비스 실행 (이미지 이미 빌드된 경우 30초 내외)
make up

# 기동 확인
make status
```

**예상 출력:**
```
NAME               STATUS          PORTS
fdam-ml-api        Up (healthy)    0.0.0.0:8000->8000/tcp
fdam-ml-frontend   Up (healthy)    0.0.0.0:5173->80/tcp
```

> ⚠️ `(health: starting)` → 최대 30초 대기 후 `(healthy)` 로 전환됩니다.  
> `(unhealthy)` 상태면 → **오류 대응** 섹션 참고

### 2단계: 접속 확인

```bash
curl http://localhost:8000/health
# {"success":true,"data":{"status":"ok",...}} 확인

curl -I http://localhost:5173
# HTTP/1.1 200 OK 확인
```

---

## 접속 URL

| 서비스 | URL |
|--------|-----|
| **🖥️ Frontend (메인 UI)** | http://localhost:5173 |
| **📋 Swagger API 문서** | http://localhost:8000/docs |
| **❤️ Health Check** | http://localhost:8000/health |

---

## 시연 순서 체크리스트

---

### Step 0. 서버 기동 확인 *(화면 전환 전)*

- [ ] 터미널에서 `make status` 실행
- [ ] `fdam-ml-api`, `fdam-ml-frontend` 모두 `Up (healthy)` 상태 확인

**✅ 성공 기준**: 두 컨테이너 모두 `(healthy)` 표시

> 💬 멘트: *"오늘 시연은 Docker 한 줄로 실행된 환경입니다. 별도 Python 설치나 설정 없이 바로 동작합니다."*

---

### Step 1. 대시보드 확인

**URL**: http://localhost:5173

- [ ] 브라우저에서 http://localhost:5173 접속
- [ ] 상단 좌측에 "FDAM ML Studio" 로고 확인
- [ ] **서버 상태** 카드: "🟢 서버 연결 정상" 표시 확인
- [ ] 통계 카드 표시 확인 (데이터셋 수 / 학습 Job 수 / 모델 수)
- [ ] 사이드바 메뉴 항목 확인 (Dashboard, Datasets, Training, Models, Predictions, Settings)

**✅ 성공 기준**: 서버 상태가 "정상"으로 표시되고 통계 카드가 렌더링됨

> 💬 멘트: *"대시보드에서 전체 시스템 상태와 최근 활동을 한눈에 볼 수 있습니다."*

---

### Step 2. Settings에서 API 연결 확인

**URL**: http://localhost:5173/settings

- [ ] 사이드바 → **Settings** 클릭 (또는 URL 직접 입력)
- [ ] **API Base URL** 필드: `http://localhost:8000` 입력되어 있음 확인
- [ ] **API Key** 필드: 비워두기 (인증 비활성화 상태)
- [ ] **🔗 연결 테스트** 버튼 클릭
- [ ] "✅ 서버 연결 성공" 메시지 확인
- [ ] **저장** 버튼 클릭

**✅ 성공 기준**: "서버 연결 성공" 토스트 메시지 표시

> 💬 멘트: *"API URL과 Key를 여기서 설정하면 모든 화면에 자동으로 적용됩니다. 운영 환경에서는 API Key 인증도 지원합니다."*

---

### Step 3. Dataset 업로드

**URL**: http://localhost:5173/datasets

- [ ] 사이드바 → **Datasets** 클릭
- [ ] **"＋ 새 데이터셋 업로드"** 버튼 클릭
- [ ] 파일 업로드 모달 확인
- [ ] `data/samples/sample_classification.csv` 드래그 & 드롭 (또는 클릭하여 선택)
- [ ] 정보 입력:
  - **데이터셋 이름**: `sales_classification`
  - **작업 유형**: `분류 (Classification)`
  - **타겟 컬럼**: `sales_drop_next_month`
- [ ] **업로드** 버튼 클릭
- [ ] 모달이 닫히고 데이터셋 카드가 목록에 추가됨 확인
- [ ] 카드 클릭 → **상세 정보 모달** 열기
  - [ ] **기본 정보 탭**: 컬럼 목록과 타입(수치형/범주형/날짜) 확인
  - [ ] **미리보기 탭**: 상위 10행 데이터 테이블 확인
- [ ] 모달 닫기

**✅ 성공 기준**: 데이터셋 카드 목록에 `sales_classification` 표시, 500행 × 10열 확인

> 💬 멘트: *"CSV만 올리면 컬럼 타입 분석, 결측치 비율 계산이 자동으로 됩니다. 데이터 미리보기로 실제 값도 바로 확인할 수 있습니다."*

---

### Step 4. Training Job 생성

**URL**: http://localhost:5173/training

- [ ] 사이드바 → **Training** 클릭
- [ ] **"새 학습 Job 생성"** 카드 확인
- [ ] 다음 옵션 설정:

  | 항목 | 값 | 비고 |
  |------|-----|------|
  | 데이터셋 | `sales_classification` | Step 3에서 업로드한 것 |
  | 모델 이름 | `sales_drop_predictor` | 직접 입력 |
  | 작업 유형 | 분류 (Classification) | 드롭다운 선택 |
  | 타겟 컬럼 | `sales_drop_next_month` | 직접 입력 |
  | 모델 선택 | `logistic_regression` | ⚡ 시연 시간 단축 (약 5초) |
  | 평가 지표 | `f1` | 기본값 유지 |
  | Promote | **ON** | 학습 후 production 즉시 등록 |

  > **⏱️ 시간 여유 있을 때**: 모델 선택을 `auto`로 하면 5개 후보 비교 (약 30~60초)

- [ ] **▶ 학습 시작** 버튼 클릭
- [ ] 버튼 위 로딩 스피너 표시 확인 (학습 진행 중)
- [ ] 학습 완료 → **결과 카드** 표시 확인:
  - [ ] 알고리즘명 (`logistic_regression`)
  - [ ] F1 / Accuracy 지표 표시
  - [ ] "🚀 production 승격됨" 표시
- [ ] **최근 학습 Job** 목록에서 `success` 초록 배지 확인
- [ ] Job 행 클릭 → 상세 모달에서 전체 지표 확인

**✅ 성공 기준**: 결과 카드에 F1 지표 표시, Job 목록에 `success` 배지

> 💬 멘트: *"학습 버튼 하나로 데이터 전처리 → 모델 학습 → 평가 → 버전 저장이 자동으로 진행됩니다."*

---

### Step 5. Model Registry에서 production 확인

**URL**: http://localhost:5173/models

- [ ] 사이드바 → **Models** 클릭
- [ ] 상단 요약 카드 확인:
  - [ ] **전체 모델**: 1개 이상
  - [ ] **Production**: 1개 이상
- [ ] `sales_drop_predictor` 카드에 **녹색 점(●)** 표시 확인
- [ ] 카드 클릭 → **버전 목록 모달** 열기
  - [ ] `v1` 행의 `production` 초록 배지 확인
  - [ ] 알고리즘, F1 지표 표시 확인
- [ ] `v1` 행 클릭 → **상세 모달** 열기
  - [ ] 기본 정보 (알고리즘, task, 생성일시) 확인
  - [ ] 성능 지표 (F1, Accuracy, Precision, Recall) 확인
  - [ ] 특성 정보 (수치형/범주형 피처 목록) 확인
- [ ] 모달 닫기

**✅ 성공 기준**: `v1`에 `production` 배지 표시, 상세 모달에 지표와 피처 정보 렌더링

> 💬 멘트: *"학습할 때마다 버전이 자동으로 올라갑니다. 더 좋은 모델이 나오면 버전을 올려 승격할 수 있고, 기존 버전은 staging으로 자동 변경됩니다."*

---

### Step 6. 단건 Prediction

**URL**: http://localhost:5173/predictions

- [ ] 사이드바 → **Predictions** 클릭
- [ ] **모델 선택** 드롭다운: `sales_drop_predictor` 선택 (★ 표시 = production 있음)
- [ ] **버전**: "production 자동 사용" 유지
- [ ] **🔮 단건 예측** 탭 선택 확인
- [ ] **예시 JSON** 버튼 클릭 → 입력 필드 자동 완성 확인
- [ ] 아래 값으로 수정 (한국어 값이 정상 표시되는지 확인):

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

- [ ] **▶ 예측 실행** 클릭
- [ ] 결과 카드 확인:
  - [ ] **예측값**: `0` (정상) 또는 `1` (하락 예상)
  - [ ] **양성 확률**: 퍼센트 표시
  - [ ] **Latency**: ms 단위
  - [ ] **Request ID**: `req_XXXXXX` 형식
- [ ] 다른 값으로 재시도 (예: `qscv_score: 52`, `delivery_ratio: 0.1`)

**✅ 성공 기준**: 예측값·확률·Latency·Request ID 모두 결과 카드에 표시됨

> 💬 멘트: *"JSON 하나로 실시간 예측이 됩니다. Request ID로 예측 이력도 추적할 수 있습니다."*

---

### Step 7. 배치 Prediction

**URL**: http://localhost:5173/predictions (Step 6에서 이어서)

- [ ] **📊 배치 예측** 탭 클릭
- [ ] `data/samples/sample_classification.csv` 파일 업로드 (드래그 & 드롭)
- [ ] **결과 CSV 저장** 토글 **ON**
- [ ] **▶ 배치 예측 실행** 클릭
- [ ] 결과 확인:
  - [ ] **처리된 행 수**: 500건
  - [ ] **결과 CSV 저장 경로** 표시 (`outputs/predictions/...csv`)
  - [ ] **결과 미리보기 테이블**: 상위 5행, `prediction` 컬럼 하이라이트 확인

**✅ 성공 기준**: 500행 처리 완료, 결과 CSV 경로 표시, 미리보기 테이블 렌더링

> 💬 멘트: *"CSV 파일 통째로 올리면 500건도 한 번에 예측하고, 결과 CSV로 바로 받을 수 있습니다."*

---

## 시연 완료 후 정리

```bash
# 서비스 종료
make down

# 로그 확인 (필요 시)
make logs
```

---

## 오류 발생 시 대응 가이드

### 컨테이너가 `(unhealthy)` 상태일 때

```bash
# 로그 확인
docker logs fdam-ml-api --tail 50
docker logs fdam-ml-frontend --tail 20

# 재시작 시도
make down && make up
```

### 프론트엔드가 빈 화면으로 뜰 때

```bash
# nginx 설정 확인
docker exec fdam-ml-frontend nginx -t

# 재시작
docker compose restart fdam-ml-frontend
```

### Dataset 업로드 실패 (422 오류) 시

- **타겟 컬럼 이름** 오타 확인 (`sales_drop_next_month` 정확히 입력)
- CSV 파일이 `data/samples/sample_classification.csv`인지 확인
- 다른 인코딩 파일이면 UTF-8 BOM 파일인지 확인

### Training Job이 `failed` 상태일 때

```bash
# Job 상세에서 error_message 확인
curl http://localhost:8000/training/jobs | python3 -m json.tool | grep -A5 "failed"

# 백엔드 로그에서 원인 파악
docker logs fdam-ml-api --tail 100 | grep -i error
```

### 예측 결과가 안 나올 때

- Models 화면에서 `sales_drop_predictor`의 `v1`이 **production** 상태인지 확인
- production이 아니면 → 버전 목록에서 **🚀 승격** 버튼 클릭

---

## 빠른 진행 가이드 (5분 시연용)

시간이 부족할 때는 아래 순서로 핵심만 보여줍니다.

1. **Dashboard** → 서버 상태 확인 (30초)
2. **Dataset** → 파일 업로드 클릭 후 카드 생성 확인 (1분)
3. **Training** → `logistic_regression` 선택, 학습 실행 → 결과 카드 (1분)
4. **Models** → production 배지 확인 + 버전 상세 (1분)
5. **Predictions** → 단건 예측 JSON 입력 → 결과 (1분)

---

*작성일: 2026-06-04 · FDAM ML Studio MVP Phase 5-A*
