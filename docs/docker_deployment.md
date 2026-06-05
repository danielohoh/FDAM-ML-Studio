# Docker Deployment Guide — FDAM ML Studio (Phase 5-B)

> **대상**: 사내 배포 담당자, 운영팀  
> **작성일**: 2026-06-05  
> **전제조건**: Docker ≥ 24 / Docker Compose v2 (Colima 또는 Docker Desktop)

---

## 목차

1. [배포 모드 개요](#1-배포-모드-개요)
2. [JSON 모드 (기본, 개발용)](#2-json-모드-기본-개발용)
3. [PostgreSQL + nginx 모드 (운영 후보)](#3-postgresql--nginx-모드-운영-후보)
4. [환경변수 참조](#4-환경변수-참조)
5. [DB 마이그레이션](#5-db-마이그레이션)
6. [데이터 백업 / 롤백](#6-데이터-백업--롤백)
7. [nginx 라우팅 구조](#7-nginx-라우팅-구조)
8. [보안 체크리스트](#8-보안-체크리스트)
9. [트러블슈팅](#9-트러블슈팅)

---

## 1. 배포 모드 개요

FDAM ML Studio는 두 가지 배포 모드를 지원합니다.

| 항목 | JSON 모드 (기본) | PostgreSQL + nginx 모드 |
|------|----------------|------------------------|
| 실행 | `make up` | `make up-prod` |
| 스토리지 | JSON/JSONL 파일 | PostgreSQL 16 |
| 진입점 | 포트 8000 (API), 5173 (UI) | 포트 80 (nginx) |
| 동시성 | 파일 기반 (낮음) | DB 트랜잭션 (높음) |
| 권장 환경 | 로컬 개발, 단독 사용자 | 사내 테스트 서버, 멀티유저 |

---

## 2. JSON 모드 (기본, 개발용)

### 구성

```
[Browser] ──→ [http://localhost:8000] fdam-ml-api   (FastAPI)
[Browser] ──→ [http://localhost:5173] fdam-ml-frontend (nginx+React)
             [localhost:5433]         fdam-postgres  (항상 시작, 선택적 사용)
```

### 시작

```bash
# 처음 실행 (이미지 빌드 포함)
make up

# 이후 재실행
make up
```

### 접속 URL

| 서비스 | URL |
|--------|-----|
| Frontend | http://localhost:5173 |
| Backend API | http://localhost:8000 |
| Swagger UI | http://localhost:8000/docs |
| Health | http://localhost:8000/health |
| PostgreSQL | localhost:5433 (내부 전용, 직접 접속 가능) |

---

## 3. PostgreSQL + nginx 모드 (운영 후보)

### 구성

```
[Browser] ──→ [http://localhost:80] fdam-nginx (reverse proxy)
                      │
                      ├── /api/*   →  fdam-ml-api:8000  (FastAPI + PostgreSQL)
                      ├── /health  →  fdam-ml-api:8000/health
                      ├── /docs    →  fdam-ml-api:8000/docs
                      └── /*       →  fdam-ml-frontend:80 (React SPA)
```

### 시작 (최초)

```bash
# 1. 환경변수 설정
cp .env.example .env
# .env에서 다음을 수정:
#   POSTGRES_PASSWORD=<강력한_비밀번호>
#   FDAM_ML_API_KEY=<API_키>
#   ENABLE_API_AUTH=true

# 2. 서비스 시작 (이미지 빌드 포함)
make up-prod

# 3. DB 스키마 생성 (최초 1회만)
make migrate

# 4. (선택) 기존 JSON 데이터 이전
make import-json
```

### 재시작 (이후)

```bash
make up-prod   # 이미지 재빌드 + 재시작
# 또는
docker compose -f docker-compose.yml -f docker-compose.prod.yml restart
```

### 접속 URL

| 서비스 | URL |
|--------|-----|
| Frontend | http://localhost |
| API (via nginx) | http://localhost/api/ |
| Swagger UI | http://localhost/docs |
| Health | http://localhost/health |

### VITE_API_BASE_URL 설정

운영 모드에서 프론트엔드의 API URL은 `http://localhost/api`입니다.  
`.env`에서 설정 후 이미지를 반드시 재빌드해야 합니다:

```bash
# .env에 설정
VITE_API_BASE_URL=http://localhost/api

# 이미지 재빌드 후 재시작
make build-prod
make up-prod
```

---

## 4. 환경변수 참조

`.env.example`에서 복사 후 수정합니다.

| 변수 | 기본값 | 설명 |
|------|--------|------|
| `STORAGE_BACKEND` | `json` | `json` 또는 `postgres` |
| `POSTGRES_USER` | `fdam` | PostgreSQL 사용자명 |
| `POSTGRES_PASSWORD` | `fdam_dev_password` | **운영 시 반드시 변경** |
| `POSTGRES_DB` | `fdam_ml` | 데이터베이스 이름 |
| `POSTGRES_HOST_PORT` | `5433` | 호스트에서 접속할 포트 |
| `DATABASE_URL` | SQLite | Alembic + FastAPI async 연결 URL |
| `SYNC_DATABASE_URL` | SQLite | Repository layer sync 연결 URL |
| `ENABLE_API_AUTH` | `false` | `true` 시 X-API-Key 인증 요구 |
| `FDAM_ML_API_KEY` | `dev-secret-key` | **운영 시 반드시 변경** |
| `CORS_ORIGINS` | localhost 목록 | 허용할 CORS origin (쉼표 구분) |
| `VITE_API_BASE_URL` | `http://localhost:8000` | 빌드 시 번들에 포함 |
| `HTTP_PORT` | `80` | nginx가 노출할 호스트 포트 |

---

## 5. DB 마이그레이션

### 최초 설정 (운영 모드 첫 실행)

```bash
# 서비스 시작 후
make migrate
# 내부적으로 실행: docker compose exec fdam-ml-api python -m alembic upgrade head
```

### 수동 실행 (로컬 개발)

```bash
# 로컬에서 직접 실행 (가상환경 활성화 필요)
source .venv/bin/activate

# SQLite (로컬 개발)
python -m alembic upgrade head

# PostgreSQL (로컬 → Docker postgres 연결)
DATABASE_URL="postgresql+asyncpg://fdam:fdam_dev_password@localhost:5433/fdam_ml" \
python -m alembic upgrade head
```

### 롤백

```bash
# 이전 리비전으로 롤백
docker compose exec fdam-ml-api python -m alembic downgrade -1

# 특정 리비전으로
docker compose exec fdam-ml-api python -m alembic downgrade <revision_id>
```

---

## 6. 데이터 백업 / 롤백

### PostgreSQL 백업

```bash
# DB 덤프 생성
docker exec fdam-postgres \
    pg_dump -U fdam fdam_ml > backup_$(date +%Y%m%d).sql

# 복원
docker exec -i fdam-postgres \
    psql -U fdam fdam_ml < backup_20260605.sql
```

### JSON 파일 백업

```bash
cp -r metadata/ metadata_backup_$(date +%Y%m%d)/
```

### PostgreSQL → JSON 롤백

```bash
# DB 내용을 JSON으로 export (로컬 실행)
SYNC_DATABASE_URL="postgresql+psycopg2://fdam:fdam_dev_password@localhost:5433/fdam_ml" \
python scripts/export_postgres_to_json.py --output-dir metadata/

# .env에서 STORAGE_BACKEND=json으로 변경 후 재시작
make down && make up
```

---

## 7. nginx 라우팅 구조

`nginx/nginx.conf` 기준:

```
GET /api/datasets          → fdam-ml-api:8000/datasets      (/api/ 제거)
GET /api/training/jobs     → fdam-ml-api:8000/training/jobs
POST /api/predict/model_v1 → fdam-ml-api:8000/predict/model_v1

GET /health                → fdam-ml-api:8000/health
GET /docs                  → fdam-ml-api:8000/docs
GET /openapi.json          → fdam-ml-api:8000/openapi.json

GET /                      → fdam-ml-frontend:80/      (React SPA)
GET /datasets              → fdam-ml-frontend:80/datasets  (SPA 라우팅)
```

> **중요**: `/api/` 접두사는 nginx 레이어에서만 존재합니다.  
> FastAPI는 여전히 `/datasets`, `/training/jobs` 등 기존 경로로 동작합니다.  
> 기존 curl 테스트는 포트 8000으로 직접 접근하면 그대로 사용 가능합니다.

---

## 8. 보안 체크리스트

운영 배포 전 반드시 확인:

- [ ] `POSTGRES_PASSWORD` → 추측하기 어려운 강력한 비밀번호로 변경
- [ ] `FDAM_ML_API_KEY` → 무작위 생성 키로 변경 (`openssl rand -hex 32`)
- [ ] `ENABLE_API_AUTH=true` → API 인증 활성화
- [ ] `CORS_ORIGINS` → 실제 서비스 도메인만 허용
- [ ] PostgreSQL 포트 (`5433`) → 방화벽에서 외부 접근 차단
- [ ] `.env` 파일 → git commit 금지 (`.gitignore`에 포함됨)
- [ ] `VITE_API_BASE_URL` → 실제 API 도메인으로 설정 후 이미지 재빌드
- [ ] 인증서 → HTTPS 적용 시 nginx에 TLS 설정 추가 필요

### API Key 생성 예시

```bash
openssl rand -hex 32
# 예: a3f8c2e19d741b0f5e7c6d4a2b3e8f91...
```

---

## 9. 트러블슈팅

### PostgreSQL 연결 실패

```bash
# 컨테이너 상태 확인
docker compose ps fdam-postgres

# 로그 확인
docker compose logs fdam-postgres

# 직접 접속 테스트
psql -h localhost -p 5433 -U fdam -d fdam_ml
```

### API 시작 실패 (Alembic 미실행)

```
sqlalchemy.exc.ProgrammingError: relation "datasets" does not exist
```

→ `make migrate` 실행 필요

### nginx 502 Bad Gateway

→ `fdam-ml-api` 또는 `fdam-ml-frontend` 헬스체크 실패 상태  
→ `make logs` 또는 `docker compose ps`로 상태 확인

### Frontend API 호출 실패 (Mixed Content / CORS)

→ `VITE_API_BASE_URL`이 잘못 설정됨  
→ `.env` 수정 후 `make build-prod && make up-prod` 실행

### Docker Compose 버전 이슈

```bash
docker compose version   # v2.x 이상 필요
docker --version         # 24.x 이상 권장
```

---

*최종 수정: 2026-06-05 · FDAM ML Studio Phase 5-B*
