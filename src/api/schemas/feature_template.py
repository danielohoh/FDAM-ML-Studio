"""Pydantic schemas for the Feature Template API (Phase 6-D).

Covers three related resources:
  - FeatureTemplate       — defines feature set, task, and target for a model type
  - FeatureTemplateItem   — individual feature columns within a template
  - FeatureColumnMapping  — maps source CSV column names to standard feature names
"""
from __future__ import annotations

from pydantic import BaseModel, Field

# ─── Feature Template ─────────────────────────────────────────────────────────


class FeatureTemplateCreate(BaseModel):
    """Request body for POST /feature-templates."""

    template_id: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description=(
            "Unique template identifier. "
            "Example: 'tmpl_sales_drop_global_v1'."
        ),
    )
    template_name: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Display name. Example: '매출 하락 예측 템플릿'.",
    )
    model_type_code: str | None = Field(
        None,
        max_length=100,
        description="Model type this template targets. Example: 'sales_drop_prediction'.",
    )
    task: str = Field(
        ...,
        description="ML task: 'classification' | 'regression' | 'anomaly'.",
    )
    target_column: str | None = Field(
        None,
        max_length=255,
        description="Target column name. NULL for anomaly detection.",
    )
    scope_type: str = Field(
        "global",
        description="Scope: 'global' | 'company' | 'brand' | 'industry'.",
    )
    workspace_id: str | None = Field(None, max_length=64)
    company_id: str | None = Field(
        None,
        max_length=64,
        description="Required when scope_type='company'.",
    )
    brand_id: str | None = Field(
        None,
        max_length=64,
        description="Required when scope_type='brand'.",
    )
    description: str | None = Field(
        None,
        description="Optional description of what this template covers.",
    )


class FeatureTemplateUpdate(BaseModel):
    """Request body for PUT /feature-templates/{template_id}."""

    template_name: str | None = Field(None, min_length=1, max_length=255)
    model_type_code: str | None = Field(None, max_length=100)
    task: str | None = None
    target_column: str | None = None
    scope_type: str | None = None
    workspace_id: str | None = Field(None, max_length=64)
    company_id: str | None = Field(None, max_length=64)
    brand_id: str | None = Field(None, max_length=64)
    description: str | None = None


class FeatureTemplateResponse(BaseModel):
    """Response payload for Feature Template endpoints."""

    template_id: str
    template_name: str
    model_type_code: str | None
    task: str
    target_column: str | None
    scope_type: str
    workspace_id: str | None
    company_id: str | None
    brand_id: str | None
    description: str | None
    created_at: str


# ─── Feature Template Item ────────────────────────────────────────────────────


class FeatureTemplateItemCreate(BaseModel):
    """Request body for POST /feature-templates/{template_id}/items."""

    feature_name: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Column name in the training CSV. Example: 'sales_30d'.",
    )
    feature_group: str | None = Field(
        None,
        max_length=100,
        description="Logical group. Example: 'sales', 'qscv', 'store_profile'.",
    )
    feature_type: str | None = Field(
        None,
        max_length=50,
        description="Type hint: 'numeric' | 'categorical' | 'exclude' | 'target'.",
    )
    required_yn: bool = Field(
        False,
        description="Whether this feature must be present in the CSV.",
    )
    default_value: str | None = Field(
        None,
        description="Default fill value if feature is missing (stored as string).",
    )
    description: str | None = None
    sort_order: int = Field(0, description="Display order within the template.")


class FeatureTemplateItemUpdate(BaseModel):
    """Request body for PUT /feature-templates/{template_id}/items/{item_id}."""

    feature_name: str | None = Field(None, min_length=1, max_length=255)
    feature_group: str | None = Field(None, max_length=100)
    feature_type: str | None = Field(None, max_length=50)
    required_yn: bool | None = None
    default_value: str | None = None
    description: str | None = None
    sort_order: int | None = None


class FeatureTemplateItemResponse(BaseModel):
    """Response payload for Feature Template Item endpoints."""

    id: int
    template_id: str
    feature_name: str
    feature_group: str | None
    feature_type: str | None
    required_yn: bool
    default_value: str | None
    description: str | None
    sort_order: int
    created_at: str


# ─── Column Mapping ───────────────────────────────────────────────────────────


class FeatureColumnMappingCreate(BaseModel):
    """Request body for POST /feature-templates/{template_id}/mappings."""

    standard_feature_name: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Feature name as defined in the template. Example: 'sales_30d'.",
    )
    source_column_name: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Column name in the source CSV. Example: 'monthly_revenue_30d'.",
    )
    dataset_id: str | None = Field(
        None,
        description=(
            "Dataset this mapping applies to. "
            "NULL = applies to all datasets using this template."
        ),
    )
    transform_rule: dict | None = Field(
        None,
        description=(
            "Optional transform in JSON. "
            "Example: {\"op\": \"divide\", \"by\": 1000}."
        ),
    )


class FeatureColumnMappingUpdate(BaseModel):
    """Request body for PUT /feature-templates/{template_id}/mappings/{mapping_id}."""

    source_column_name: str | None = Field(None, min_length=1, max_length=255)
    dataset_id: str | None = None
    transform_rule: dict | None = None


class FeatureColumnMappingResponse(BaseModel):
    """Response payload for Column Mapping endpoints."""

    id: int
    template_id: str
    standard_feature_name: str
    source_column_name: str
    dataset_id: str | None
    transform_rule: dict | None
    created_at: str


# ─── Auto Map ─────────────────────────────────────────────────────────────────


class AutoMapRequest(BaseModel):
    """Request body for POST /feature-templates/{template_id}/auto-map."""

    dataset_columns: list[str] = Field(
        ...,
        description="List of column names present in the source CSV.",
    )
    dataset_id: str | None = Field(
        None,
        description="Dataset ID to associate with created mappings (optional).",
    )
    overwrite: bool = Field(
        False,
        description=(
            "When True, delete existing mappings for this template+dataset "
            "before creating new ones."
        ),
    )


class AutoMapResult(BaseModel):
    """One auto-mapped entry."""

    standard_feature_name: str
    source_column_name: str
    match_method: str  # "exact" | "lowercase" | "snake_case"


class AutoMapResponse(BaseModel):
    """Response payload for POST /feature-templates/{template_id}/auto-map."""

    template_id: str
    dataset_id: str | None
    mapped: list[AutoMapResult]
    unmapped_required: list[str]
    unmapped_optional: list[str]
    warnings: list[str]
    mappings_created: int


__all__ = [
    "AutoMapRequest",
    "AutoMapResponse",
    "AutoMapResult",
    "FeatureColumnMappingCreate",
    "FeatureColumnMappingResponse",
    "FeatureColumnMappingUpdate",
    "FeatureTemplateCreate",
    "FeatureTemplateItemCreate",
    "FeatureTemplateItemResponse",
    "FeatureTemplateItemUpdate",
    "FeatureTemplateResponse",
    "FeatureTemplateUpdate",
]
