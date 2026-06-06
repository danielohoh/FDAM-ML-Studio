"""Phase 6-H PoC 픽스처 설정 스크립트.

이 스크립트는 사입 의심 패턴 탐지 PoC에 필요한
Feature Template과 Brand Required Items를 FDAM ML Studio API를 통해 생성합니다.

사전 조건:
    1. FastAPI 서버 실행 중 (uvicorn src.api.main:app --reload)
    2. 기본 환경 변수 설정 (.env 파일 또는 기본값 사용)

실행 방법:
    python scripts/setup_poc_fixtures.py
    python scripts/setup_poc_fixtures.py --base-url http://localhost:8000
    python scripts/setup_poc_fixtures.py --base-url http://localhost:8000 --api-key my-secret-key

결과:
    - Feature Template 생성: procurement_risk_template
    - Feature Template Items 생성: 16개 변수 항목
    - (참고용) Brand Required Items fixture 출력

주의사항:
    - 이미 존재하는 template은 건너뜁니다 (409 Conflict = 정상).
    - 사입 의심 탐지 결과는 "확정"이 아닌 "점검 필요 신호"입니다.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import requests

# ── Config ────────────────────────────────────────────────────────────────────
_BASE_URL = "http://localhost:8000"
_FIXTURE_PATH = Path(__file__).parent.parent / "data" / "fixtures" / "procurement_risk_template.json"


def _headers(api_key: str | None) -> dict[str, str]:
    h: dict[str, str] = {"Content-Type": "application/json"}
    if api_key:
        h["X-API-Key"] = api_key
    return h


def _post(url: str, payload: dict, headers: dict, label: str) -> dict | None:
    """POST request with friendly output. Returns response data or None on skip."""
    try:
        r = requests.post(url, json=payload, headers=headers, timeout=10)
    except requests.ConnectionError:
        print(f"  ❌  서버에 연결할 수 없습니다: {url.split('/')[2]}")
        print("     FastAPI 서버가 실행 중인지 확인하세요 (uvicorn src.api.main:app --reload)")
        sys.exit(1)

    if r.status_code in (200, 201):
        print(f"  ✅  {label} 생성 완료")
        return r.json().get("data")
    if r.status_code == 409:
        print(f"  ⏭   {label} 이미 존재합니다 (건너뜀)")
        return None
    print(f"  ⚠️   {label} 생성 실패 [{r.status_code}]: {r.text[:200]}")
    return None


def setup(base_url: str, api_key: str | None) -> None:
    """Create Feature Template and Feature Items via API."""
    h = _headers(api_key)
    fixture = json.loads(_FIXTURE_PATH.read_text(encoding="utf-8"))
    tmpl = fixture["feature_template"]
    items = fixture["feature_items"]
    brand_items = fixture["brand_required_items"]

    print("\n" + "─" * 60)
    print("  Phase 6-H PoC 픽스처 설정")
    print("─" * 60)
    print(f"  서버: {base_url}")
    print(f"  픽스처: {_FIXTURE_PATH.name}")
    print()

    # ── 1. Feature Template ────────────────────────────────────────────────
    print("1. Feature Template 생성")
    _post(
        f"{base_url}/feature-templates",
        tmpl,
        h,
        f"Feature Template [{tmpl['template_id']}]",
    )

    # ── 2. Feature Items ───────────────────────────────────────────────────
    print("\n2. Feature Items 생성 (16개)")
    tid = tmpl["template_id"]
    for item in items:
        _post(
            f"{base_url}/feature-templates/{tid}/items",
            item,
            h,
            f"  Item [{item['feature_name']}]",
        )

    # ── 3. Brand Required Items (참고 출력) ────────────────────────────────
    print("\n3. 브랜드 필수 품목 (brand_required_items) 참고 목록")
    print(f"   brand_id: {brand_items['brand_id']}")
    for it in brand_items["items"]:
        req = "필수" if it["required_yn"] else "선택"
        print(f"   [{req}] {it['item_code']}: {it['item_name']} ({it['unit']})")

    print()
    print("─" * 60)
    print("  설정 완료!")
    print()
    print("  이제 아래 순서로 PoC를 진행하세요:")
    print("  1. CSV 업로드: data/samples/sample_procurement_risk.csv")
    print("     template_id: procurement_risk_template")
    print()
    print("  2. 학습 Job 생성:")
    print("     dataset_id: (업로드 후 확인)")
    print("     model_name: procurement_risk_detector")
    print("     task: classification")
    print("     target: procurement_risk_label")
    print("     template_id: procurement_risk_template")
    print("     promote: true")
    print()
    print("  3. 예측 해석:")
    print("     prediction=0 → 정상 구매 패턴")
    print("     prediction=1 → 본사 물류 구매 점검 필요 (사입 의심 신호)")
    print("─" * 60)


def main() -> None:
    parser = argparse.ArgumentParser(description="Phase 6-H PoC 픽스처 설정")
    parser.add_argument(
        "--base-url",
        default=_BASE_URL,
        help=f"FastAPI 서버 URL (기본값: {_BASE_URL})",
    )
    parser.add_argument(
        "--api-key",
        default=None,
        help="X-API-Key 헤더 값 (ENABLE_API_AUTH=true일 때 필요)",
    )
    args = parser.parse_args()
    setup(args.base_url.rstrip("/"), args.api_key)


if __name__ == "__main__":
    main()
