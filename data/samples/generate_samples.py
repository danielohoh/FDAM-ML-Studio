"""Sample CSV fixture generator for FDAM ML Studio.

Generates deterministic dummy CSV files (seed=42) saved with UTF-8 BOM
(encoding="utf-8-sig") so Excel opens them with correct Korean character display.

Files produced:
    sample_classification.csv   500 rows x 10 cols  ~15% positive, ~5% NaN
    sample_regression.csv       400 rows x 12 cols  continuous target, ~5% NaN
    sample_anomaly.csv          300 rows x 11 cols  ~5% anomaly, ~3% NaN
    sample_procurement_risk.csv 500 rows x 21 cols  ~14% positive, ~4% NaN

Run:
    python data/samples/generate_samples.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

# ── Constants ──────────────────────────────────────────────────────────────────
SEED = 42
OUT_DIR = Path(__file__).parent
ENCODING = "utf-8-sig"  # UTF-8 BOM — ensures Excel opens Korean text correctly

REGIONS = ["서울", "인천", "부산", "대전", "광주"]
STORE_TYPES = ["직영", "가맹", "특수"]


# ── Helpers ────────────────────────────────────────────────────────────────────
def _inject_nan(rng: np.random.Generator, series: pd.Series, rate: float) -> pd.Series:
    """Randomly set ~`rate` fraction of values to NaN."""
    mask = rng.random(len(series)) < rate
    result = series.astype(object)
    result[mask] = None
    return result


def _random_dates(rng: np.random.Generator, n: int) -> pd.Series:
    """Generate n random dates between 2024-01-01 and 2024-12-31."""
    base = pd.Timestamp("2024-01-01")
    offsets = rng.integers(0, 365, size=n)
    return pd.Series([
        (base + pd.Timedelta(days=int(d))).strftime("%Y-%m-%d")
        for d in offsets
    ])


# ── Classification (500 rows x 10 cols) ───────────────────────────────────────
def generate_classification(rng: np.random.Generator) -> pd.DataFrame:
    """Binary classification: predict next-month sales drop."""
    n = 500
    store_ids = [f"S{i:04d}" for i in range(1, n + 1)]
    sales_30d = rng.integers(10_000_000, 80_000_000, size=n).astype(float)
    sales_60d = rng.integers(10_000_000, 80_000_000, size=n).astype(float)
    qscv_score = np.round(rng.uniform(50.0, 100.0, size=n), 2)
    cs_count = rng.integers(0, 20, size=n).astype(float)
    delivery_ratio = np.round(rng.uniform(0.1, 1.0, size=n), 3)
    region = rng.choice(REGIONS, size=n)
    store_type = rng.choice(STORE_TYPES, size=n)
    base_date = _random_dates(rng, n)

    # ~15% positive target
    target_prob = (
        0.02
        + 0.30 * (qscv_score < 65).astype(float)
        + 0.20 * (delivery_ratio < 0.3).astype(float)
        + 0.10 * (cs_count > 15).astype(float)
    )
    target_prob = np.clip(target_prob, 0.0, 1.0)
    label = (rng.random(n) < target_prob).astype(int)

    df = pd.DataFrame({
        "store_id":               store_ids,
        "sales_30d":              sales_30d,
        "sales_60d":              sales_60d,
        "qscv_score":             qscv_score,
        "cs_count":               _inject_nan(rng, pd.Series(cs_count), 0.05),
        "delivery_ratio":         delivery_ratio,
        "region":                 region,
        "store_type":             store_type,
        "base_date":              base_date,
        "sales_drop_next_month":  label,
    })
    return df


# ── Regression (400 rows x 12 cols) ───────────────────────────────────────────
def generate_regression(rng: np.random.Generator) -> pd.DataFrame:
    """Regression: predict next-month sales value."""
    n = 400
    store_ids = [f"R{i:04d}" for i in range(1, n + 1)]
    sales_30d = rng.integers(10_000_000, 80_000_000, size=n).astype(float)
    sales_60d = rng.integers(10_000_000, 80_000_000, size=n).astype(float)
    sales_90d = rng.integers(10_000_000, 80_000_000, size=n).astype(float)
    qscv_score = np.round(rng.uniform(50.0, 100.0, size=n), 2)
    cs_count = rng.integers(0, 20, size=n).astype(float)
    floor_area = np.round(rng.uniform(30.0, 200.0, size=n), 1)
    staff_count = rng.integers(3, 30, size=n).astype(float)
    region = rng.choice(REGIONS, size=n)
    store_type = rng.choice(STORE_TYPES, size=n)
    base_date = _random_dates(rng, n)

    # Continuous target correlated with inputs
    noise = rng.normal(0, 5_000_000, size=n)
    next_month = (
        0.85 * sales_30d
        + 0.10 * sales_60d
        + 100_000 * qscv_score
        + noise
    ).clip(5_000_000, 120_000_000)
    next_month = np.round(next_month, 1)

    df = pd.DataFrame({
        "store_id":        store_ids,
        "sales_30d":       sales_30d,
        "sales_60d":       sales_60d,
        "sales_90d":       sales_90d,
        "qscv_score":      _inject_nan(rng, pd.Series(qscv_score), 0.05),
        "cs_count":        cs_count,
        "floor_area":      floor_area,
        "staff_count":     _inject_nan(rng, pd.Series(staff_count), 0.04),
        "region":          region,
        "store_type":      store_type,
        "base_date":       base_date,
        "next_month_sales": next_month,
    })
    return df


# ── Anomaly (300 rows x 11 cols) ──────────────────────────────────────────────
def generate_anomaly(rng: np.random.Generator) -> pd.DataFrame:
    """Anomaly detection: label=1 means anomalous store."""
    n = 300
    store_ids = [f"A{i:04d}" for i in range(1, n + 1)]
    sales_30d = rng.integers(10_000_000, 80_000_000, size=n).astype(float)
    purchase_amount = rng.integers(5_000_000, 60_000_000, size=n).astype(float)
    logistics_cost = rng.integers(500_000, 8_000_000, size=n).astype(float)
    sales_per_purchase = np.round(sales_30d / purchase_amount, 3)
    delivery_ratio = np.round(rng.uniform(0.1, 1.0, size=n), 3)
    qscv_score = np.round(rng.uniform(50.0, 100.0, size=n), 2)
    region = rng.choice(REGIONS, size=n)
    store_type = rng.choice(STORE_TYPES, size=n)
    base_date = _random_dates(rng, n)

    # ~5% anomaly: extreme sales-to-purchase ratio or very low qscv
    label = (
        (sales_per_purchase > sales_per_purchase.mean() + 2 * sales_per_purchase.std())
        | (qscv_score < 55)
    ).astype(int)

    df = pd.DataFrame({
        "store_id":                  store_ids,
        "sales_30d":                 _inject_nan(rng, pd.Series(sales_30d), 0.03),
        "purchase_amount":           _inject_nan(rng, pd.Series(purchase_amount), 0.03),
        "logistics_cost":            logistics_cost,
        "sales_per_purchase_ratio":  sales_per_purchase,
        "delivery_ratio":            delivery_ratio,
        "qscv_score":                qscv_score,
        "region":                    region,
        "store_type":                store_type,
        "base_date":                 base_date,
        "label":                     label,
    })
    return df


# ── Procurement Risk (500 rows x 21 cols) ─────────────────────────────────────
def generate_procurement_risk(rng: np.random.Generator) -> pd.DataFrame:
    """Classification: detect suspected procurement risk (사입 의심 패턴).

    Label=1 means "비정상 구매 패턴 가능성" (suspected off-channel procurement).
    Label=0 means "정상 구매 패턴".

    IMPORTANT: Labels are probabilistic signals, NOT definitive judgments.
    The model output is "본사 물류 구매 점검 필요", NOT "사입 적발".

    Columns:
        company_id              고객사 ID (chicken franchise HQ)
        brand_id                브랜드 ID
        store_id                가맹점 ID
        base_month              기준 월 (YYYY-MM)
        pos_sales_amount        POS 월 매출액 (원)
        logistics_purchase_amount  본사 물류 구매액 (원)
        purchase_to_sales_ratio    구매액 / 매출액 비율
        purchase_ratio_vs_brand_avg  브랜드 평균 대비 구매 비율
        required_item_missing_count  필수 품목 미구매 건수 (0-5)
        main_item_purchase_qty    주요 품목 (닭고기) 구매량 (박스)
        main_item_sales_ratio     주요 품목 판매 비율 (실제 메뉴 판매 기준)
        pos_sales_growth_rate     전월 대비 POS 매출 성장률
        purchase_growth_rate      전월 대비 구매 성장률
        menu_sales_count          메뉴 판매 건수
        expected_purchase_qty     예상 구매량 (POS 기반 역산)
        purchase_gap_rate         (실제 구매 - 예상 구매) / 예상 구매
        qscv_score                QSCV 종합 점수 (0-100)
        cs_count                  CS 건수 (불만 접수)
        region                    지역
        store_type                매장 유형
        procurement_risk_label    0=정상, 1=사입 의심 패턴
    """
    n = 500
    # ── Company / brand structure ─────────────────────────────────────────
    companies = ["C001_치킨본사A", "C002_치킨본사B"]
    brands = {
        "C001_치킨본사A": ["B001_A브랜드", "B002_B브랜드"],
        "C002_치킨본사B": ["B003_C브랜드", "B004_D브랜드"],
    }
    company_ids = rng.choice(companies, size=n)
    brand_ids = np.array([rng.choice(brands[c]) for c in company_ids])
    store_ids = [f"ST{i:04d}" for i in range(1, n + 1)]
    months = [f"2024-{m:02d}" for m in range(1, 13)]
    base_months = rng.choice(months, size=n)

    # ── Two populations: normal (~87%) and risk (~13%) ───────────────────
    # A store is "at risk" if it shows off-channel procurement patterns.
    n_risk = int(n * 0.13)          # ~65 stores show risk signals
    risk_mask = np.zeros(n, dtype=bool)
    risk_idx = rng.choice(n, size=n_risk, replace=False)
    risk_mask[risk_idx] = True

    # POS sales (both populations similar)
    pos_sales = rng.integers(20_000_000, 120_000_000, size=n).astype(float)

    # Logistics purchase amount:
    #   Normal: 30-45% of POS sales (typical range for chicken franchise)
    #   Risk:   10-20% of POS sales (much lower = suspected off-channel buying)
    purchase_ratio = np.where(
        risk_mask,
        rng.uniform(0.10, 0.20, size=n),   # suspiciously low
        rng.uniform(0.30, 0.48, size=n),   # normal range
    )
    logistics_purchase = np.round(pos_sales * purchase_ratio, 0)
    purchase_to_sales_ratio = np.round(purchase_ratio, 4)

    # Brand average ratio (~0.35 typical)
    brand_avg_ratio = np.full(n, 0.36) + rng.uniform(-0.02, 0.02, size=n)
    purchase_ratio_vs_brand_avg = np.round(
        (logistics_purchase / pos_sales) / brand_avg_ratio, 4
    )

    # Required item missing count:
    #   Normal: 0-1 (rarely miss a required item)
    #   Risk: 2-5 (frequently skip mandatory items like 닭고기, 튀김유)
    required_missing = np.where(
        risk_mask,
        rng.integers(2, 6, size=n),        # high missing count
        rng.choice([0, 0, 0, 1, 1], size=n, p=[0.55, 0.20, 0.12, 0.08, 0.05]),
    ).astype(int)

    # Main item (닭고기) purchase quantity:
    #   Normal: 100-300 boxes/month
    #   Risk: 20-80 boxes (not buying through official channel)
    main_purchase_qty = np.where(
        risk_mask,
        rng.integers(20, 80, size=n).astype(float),
        rng.integers(100, 300, size=n).astype(float),
    )

    # Main item sales ratio (how much of revenue comes from main menu):
    #   Normal: 0.55-0.85 (chicken accounts for most sales)
    #   Risk: 0.30-0.50 (lower - or we can't verify because purchase is low)
    main_item_sales_ratio = np.round(
        np.where(
            risk_mask,
            rng.uniform(0.25, 0.50, size=n),
            rng.uniform(0.55, 0.88, size=n),
        ), 4
    )

    # Growth rates (both similar, slight noise)
    pos_growth = np.round(rng.uniform(-0.18, 0.28, size=n), 4)
    purchase_growth = np.round(
        np.where(
            risk_mask,
            rng.uniform(-0.50, -0.10, size=n),  # purchase drops when going off-channel
            rng.uniform(-0.15, 0.25, size=n),
        ), 4
    )

    # Menu sales count
    menu_sales_count = rng.integers(800, 5000, size=n).astype(float)

    # Expected purchase (POS-derived estimate: ~0.36 x sales)
    expected_purchase = np.round(pos_sales * 0.36, 0)
    # Gap: (actual - expected) / expected
    #   Normal: -0.20 to +0.20 (within expected band)
    #   Risk: -0.60 to -0.30 (significantly below expected)
    purchase_gap = np.round(
        (logistics_purchase - expected_purchase) / expected_purchase, 4
    )

    # QSCV & CS (risk stores may have more CS complaints)
    qscv_score = np.round(
        np.where(
            risk_mask,
            rng.uniform(50.0, 78.0, size=n),
            rng.uniform(62.0, 100.0, size=n),
        ), 2
    )
    cs_count = np.where(
        risk_mask,
        rng.integers(8, 30, size=n).astype(float),
        rng.integers(0, 15, size=n).astype(float),
    )

    # Label: 1 = 사입 의심 패턴, 0 = 정상 구매 패턴
    # Risk stores get label=1 with high probability (~90%),
    # a few normal stores also flag (false positive signal, ~3%) for realism.
    label = np.zeros(n, dtype=int)
    label[risk_mask] = (rng.random(n_risk) < 0.90).astype(int)  # ~90% of risk → label=1
    normal_mask = ~risk_mask
    label[normal_mask] = (rng.random(int(normal_mask.sum())) < 0.03).astype(int)  # 3% false positive

    # ── Inject ~4% NaN into selected numeric columns ───────────────────────
    def inj(series: pd.Series) -> pd.Series:
        return _inject_nan(rng, series, 0.04)

    df = pd.DataFrame({
        "company_id":                  company_ids,
        "brand_id":                    brand_ids,
        "store_id":                    store_ids,
        "base_month":                  base_months,
        "pos_sales_amount":            inj(pd.Series(pos_sales)),
        "logistics_purchase_amount":   inj(pd.Series(logistics_purchase)),
        "purchase_to_sales_ratio":     purchase_to_sales_ratio,
        "purchase_ratio_vs_brand_avg": purchase_ratio_vs_brand_avg,
        "required_item_missing_count": required_missing,
        "main_item_purchase_qty":      main_purchase_qty,
        "main_item_sales_ratio":       inj(pd.Series(main_item_sales_ratio)),
        "pos_sales_growth_rate":       pos_growth,
        "purchase_growth_rate":        purchase_growth,
        "menu_sales_count":            menu_sales_count,
        "expected_purchase_qty":       expected_purchase,
        "purchase_gap_rate":           purchase_gap,
        "qscv_score":                  inj(pd.Series(qscv_score)),
        "cs_count":                    inj(pd.Series(cs_count)),
        "region":                      rng.choice(REGIONS, size=n),
        "store_type":                  rng.choice(STORE_TYPES, size=n),
        "procurement_risk_label":      label,
    })
    return df


# ── Main ───────────────────────────────────────────────────────────────────────
def main() -> None:
    rng = np.random.default_rng(SEED)

    specs = [
        ("sample_classification.csv",   generate_classification(rng)),
        ("sample_regression.csv",        generate_regression(rng)),
        ("sample_anomaly.csv",            generate_anomaly(rng)),
        ("sample_procurement_risk.csv",   generate_procurement_risk(rng)),
    ]

    for filename, df in specs:
        out_path = OUT_DIR / filename
        df.to_csv(out_path, index=False, encoding=ENCODING)
        print(f"✓ {filename}: {df.shape[0]} rows x {df.shape[1]} cols  [{ENCODING}]")

    print("\nVerification:")
    for filename, _ in specs:
        path = OUT_DIR / filename
        # Verify BOM bytes
        bom = path.read_bytes()[:3]
        bom_ok = bom == b"\xef\xbb\xbf"
        df = pd.read_csv(path, encoding="utf-8-sig")
        if "procurement_risk_label" in df.columns:
            pos_rate = df["procurement_risk_label"].mean()
            print(f"  {filename}: BOM={bom_ok} rows={len(df)} positive_rate={pos_rate:.1%}")
        elif "region" in df.columns:
            regions = sorted(df["region"].dropna().unique().tolist())
            store_types = sorted(df["store_type"].dropna().unique().tolist())
            print(f"  {filename}: BOM={bom_ok} region={regions} store_type={store_types}")
        else:
            print(f"  {filename}: BOM={bom_ok}")


if __name__ == "__main__":
    main()
