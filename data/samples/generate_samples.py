"""Sample CSV fixture generator for FDAM ML Studio.

Generates three deterministic dummy CSV files (seed=42) saved with UTF-8 BOM
(encoding="utf-8-sig") so Excel opens them with correct Korean character display.

Files produced:
    sample_classification.csv   500 rows × 10 cols  ~15% positive, ~5% NaN
    sample_regression.csv       400 rows × 12 cols  continuous target, ~5% NaN
    sample_anomaly.csv          300 rows × 11 cols  ~5% anomaly, ~3% NaN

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


# ── Classification (500 rows × 10 cols) ───────────────────────────────────────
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


# ── Regression (400 rows × 12 cols) ───────────────────────────────────────────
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


# ── Anomaly (300 rows × 11 cols) ──────────────────────────────────────────────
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


# ── Main ───────────────────────────────────────────────────────────────────────
def main() -> None:
    rng = np.random.default_rng(SEED)

    specs = [
        ("sample_classification.csv", generate_classification(rng)),
        ("sample_regression.csv",     generate_regression(rng)),
        ("sample_anomaly.csv",         generate_anomaly(rng)),
    ]

    for filename, df in specs:
        out_path = OUT_DIR / filename
        df.to_csv(out_path, index=False, encoding=ENCODING)
        print(f"✓ {filename}: {df.shape[0]} rows × {df.shape[1]} cols  [{ENCODING}]")

    print("\nVerification:")
    for filename, _ in specs:
        path = OUT_DIR / filename
        # Verify BOM bytes
        bom = path.read_bytes()[:3]
        bom_ok = bom == b"\xef\xbb\xbf"
        df = pd.read_csv(path, encoding="utf-8-sig")
        if "region" in df.columns:
            regions = sorted(df["region"].dropna().unique().tolist())
            store_types = sorted(df["store_type"].dropna().unique().tolist())
            print(f"  {filename}: BOM={bom_ok} region={regions} store_type={store_types}")
        else:
            print(f"  {filename}: BOM={bom_ok}")


if __name__ == "__main__":
    main()
