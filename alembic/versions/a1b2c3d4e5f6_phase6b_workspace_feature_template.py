"""Phase 6-B: Workspace / Company / Brand / Feature Template DB expansion.

Revision ID: a1b2c3d4e5f6
Revises: 84365ed6a786
Create Date: 2026-06-06

Summary
-------
This migration extends the FDAM ML Studio schema to support multi-tenant
(workspace / company / brand) model management and feature template
administration.

New tables (8):
  workspaces, companies, brands, model_types,
  feature_templates, feature_template_items,
  feature_column_mappings, brand_required_items

Existing tables — nullable columns added (backward-compatible):
  datasets:        workspace_id, company_id, brand_id,
                   dataset_type, model_type_code, template_id
  training_jobs:   workspace_id, company_id, brand_id,
                   model_type_code, template_id
  model_versions:  workspace_id, company_id, brand_id,
                   model_type_code, template_id, dataset_id
  prediction_logs: workspace_id, company_id, brand_id, model_type_code

Default workspace strategy (seed data)
---------------------------------------
The migration inserts seed rows for the "default" workspace, "demo_company",
"demo_brand", and five model_type master-code rows so that:
  1. Existing rows (which have NULL context columns) are implicitly in the
     "default" workspace — no back-fill UPDATE is applied because nullable
     columns suffice for the JSON-backend use-case.
  2. New records that omit workspace_id will be defaulted to "default" at
     the application layer (Phase 6-C).

Production unique index (PostgreSQL only)
------------------------------------------
The legacy intent was:
  CREATE UNIQUE INDEX uq_one_production_per_model
      ON model_versions (model_name) WHERE status = 'production';
That index was never actually created (confirmed: not in revision 84365ed6a786).

Phase 6-B introduces a wider scope:
  CREATE UNIQUE INDEX uq_production_per_brand
      ON model_versions (company_id, brand_id, model_type_code, model_name)
      WHERE status = 'production';

Because SQLite does not support WHERE clauses in CREATE UNIQUE INDEX through
the Alembic batch API, the new index is created via raw DDL only when the
dialect is PostgreSQL. The business rule continues to be enforced in
promote_to_production() at the application layer for all dialects.

Downgrade
----------
All new tables are dropped and all new columns are removed. Seed data rows
are also removed. The original four tables are left intact (safe rollback).
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f6"
down_revision: str = "84365ed6a786"
branch_labels = None
depends_on = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _is_postgresql() -> bool:
    """Return True when running against a PostgreSQL engine."""
    return op.get_bind().dialect.name == "postgresql"


# ---------------------------------------------------------------------------
# Upgrade
# ---------------------------------------------------------------------------

def upgrade() -> None:
    """Apply Phase 6-B schema changes."""

    # ── 1. CREATE TABLE workspaces ─────────────────────────────────────────
    op.create_table(
        "workspaces",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
                  autoincrement=True, nullable=False),
        sa.Column("workspace_id", sa.String(64), nullable=False),
        sa.Column("workspace_name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workspace_id"),
    )
    op.create_index("ix_workspaces_workspace_id", "workspaces", ["workspace_id"], unique=True)
    op.create_index("ix_workspaces_workspace_name", "workspaces", ["workspace_name"])
    op.create_index("ix_workspaces_created_at", "workspaces", ["created_at"])

    # ── 2. CREATE TABLE companies ──────────────────────────────────────────
    op.create_table(
        "companies",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
                  autoincrement=True, nullable=False),
        sa.Column("company_id", sa.String(64), nullable=False),
        sa.Column("workspace_id", sa.String(64), nullable=True),
        sa.Column("company_name", sa.String(255), nullable=False),
        sa.Column("business_type", sa.String(100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("company_id"),
    )
    op.create_index("ix_companies_company_id", "companies", ["company_id"], unique=True)
    op.create_index("ix_companies_workspace_id", "companies", ["workspace_id"])
    op.create_index("ix_companies_company_name", "companies", ["company_name"])
    op.create_index("ix_companies_created_at", "companies", ["created_at"])

    # ── 3. CREATE TABLE brands ─────────────────────────────────────────────
    op.create_table(
        "brands",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
                  autoincrement=True, nullable=False),
        sa.Column("brand_id", sa.String(64), nullable=False),
        sa.Column("company_id", sa.String(64), nullable=True),
        sa.Column("workspace_id", sa.String(64), nullable=True),
        sa.Column("brand_name", sa.String(255), nullable=False),
        sa.Column("industry_type", sa.String(100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("brand_id"),
    )
    op.create_index("ix_brands_brand_id", "brands", ["brand_id"], unique=True)
    op.create_index("ix_brands_company_id", "brands", ["company_id"])
    op.create_index("ix_brands_workspace_id", "brands", ["workspace_id"])
    op.create_index("ix_brands_brand_name", "brands", ["brand_name"])
    op.create_index("ix_brands_created_at", "brands", ["created_at"])

    # ── 4. CREATE TABLE model_types ────────────────────────────────────────
    op.create_table(
        "model_types",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
                  autoincrement=True, nullable=False),
        sa.Column("model_type_code", sa.String(100), nullable=False),
        sa.Column("model_type_name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("model_type_code"),
    )
    op.create_index("ix_model_types_model_type_code", "model_types",
                    ["model_type_code"], unique=True)
    op.create_index("ix_model_types_created_at", "model_types", ["created_at"])

    # ── 5. CREATE TABLE feature_templates ─────────────────────────────────
    op.create_table(
        "feature_templates",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
                  autoincrement=True, nullable=False),
        sa.Column("template_id", sa.String(64), nullable=False),
        sa.Column("model_type_code", sa.String(100), nullable=True),
        sa.Column("task", sa.String(20), nullable=False),
        sa.Column("target_column", sa.String(255), nullable=True),
        sa.Column("scope_type", sa.String(50), nullable=False, server_default="global"),
        sa.Column("company_id", sa.String(64), nullable=True),
        sa.Column("brand_id", sa.String(64), nullable=True),
        sa.Column("template_name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("template_id"),
    )
    op.create_index("ix_feature_templates_template_id", "feature_templates",
                    ["template_id"], unique=True)
    op.create_index("ix_feature_templates_model_type_code", "feature_templates",
                    ["model_type_code"])
    op.create_index("ix_feature_templates_scope_type", "feature_templates", ["scope_type"])
    op.create_index("ix_feature_templates_company_id", "feature_templates", ["company_id"])
    op.create_index("ix_feature_templates_brand_id", "feature_templates", ["brand_id"])
    op.create_index("ix_feature_templates_created_at", "feature_templates", ["created_at"])

    # ── 6. CREATE TABLE feature_template_items ─────────────────────────────
    op.create_table(
        "feature_template_items",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
                  autoincrement=True, nullable=False),
        sa.Column("template_id", sa.String(64), nullable=False),
        sa.Column("feature_name", sa.String(255), nullable=False),
        sa.Column("feature_group", sa.String(100), nullable=True),
        sa.Column("feature_type", sa.String(50), nullable=True),
        sa.Column("required_yn", sa.Boolean(), nullable=False,
                  server_default=sa.text("0")),
        sa.Column("default_value", sa.String(255), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False,
                  server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_feature_template_items_template_id", "feature_template_items",
                    ["template_id"])
    op.create_index("ix_feature_template_items_feature_name", "feature_template_items",
                    ["feature_name"])
    op.create_index("ix_feature_template_items_created_at", "feature_template_items",
                    ["created_at"])

    # ── 7. CREATE TABLE feature_column_mappings ────────────────────────────
    op.create_table(
        "feature_column_mappings",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
                  autoincrement=True, nullable=False),
        sa.Column("template_id", sa.String(64), nullable=False),
        sa.Column("dataset_id", sa.String(20), nullable=True),
        sa.Column("standard_feature_name", sa.String(255), nullable=False),
        sa.Column("source_column_name", sa.String(255), nullable=False),
        sa.Column("transform_rule", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_feature_column_mappings_template_id", "feature_column_mappings",
                    ["template_id"])
    op.create_index("ix_feature_column_mappings_dataset_id", "feature_column_mappings",
                    ["dataset_id"])
    op.create_index("ix_feature_column_mappings_created_at", "feature_column_mappings",
                    ["created_at"])

    # ── 8. CREATE TABLE brand_required_items ───────────────────────────────
    op.create_table(
        "brand_required_items",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
                  autoincrement=True, nullable=False),
        sa.Column("company_id", sa.String(64), nullable=False),
        sa.Column("brand_id", sa.String(64), nullable=False),
        sa.Column("item_code", sa.String(100), nullable=False),
        sa.Column("item_name", sa.String(255), nullable=False),
        sa.Column("item_role", sa.String(100), nullable=True),
        sa.Column("required_yn", sa.Boolean(), nullable=False,
                  server_default=sa.text("1")),
        sa.Column("unit", sa.String(50), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True),
                  server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_brand_required_items_brand_id", "brand_required_items", ["brand_id"])
    op.create_index("ix_brand_required_items_company_id", "brand_required_items", ["company_id"])
    op.create_index("ix_brand_required_items_company_brand", "brand_required_items",
                    ["company_id", "brand_id"])
    op.create_index("ix_brand_required_items_created_at", "brand_required_items", ["created_at"])

    # ── 9-14. ADD COLUMNS to datasets ─────────────────────────────────────
    with op.batch_alter_table("datasets") as batch_op:
        batch_op.add_column(sa.Column("workspace_id", sa.String(64), nullable=True))
        batch_op.add_column(sa.Column("company_id", sa.String(64), nullable=True))
        batch_op.add_column(sa.Column("brand_id", sa.String(64), nullable=True))
        batch_op.add_column(sa.Column("dataset_type", sa.String(50), nullable=True))
        batch_op.add_column(sa.Column("model_type_code", sa.String(100), nullable=True))
        batch_op.add_column(sa.Column("template_id", sa.String(64), nullable=True))
        batch_op.create_index("ix_datasets_workspace_id", ["workspace_id"])
        batch_op.create_index("ix_datasets_company_brand", ["company_id", "brand_id"])
        batch_op.create_index("ix_datasets_model_type_code", ["model_type_code"])

    # ── 15-19. ADD COLUMNS to training_jobs ───────────────────────────────
    with op.batch_alter_table("training_jobs") as batch_op:
        batch_op.add_column(sa.Column("workspace_id", sa.String(64), nullable=True))
        batch_op.add_column(sa.Column("company_id", sa.String(64), nullable=True))
        batch_op.add_column(sa.Column("brand_id", sa.String(64), nullable=True))
        batch_op.add_column(sa.Column("model_type_code", sa.String(100), nullable=True))
        batch_op.add_column(sa.Column("template_id", sa.String(64), nullable=True))
        batch_op.create_index("ix_training_jobs_workspace_id", ["workspace_id"])
        batch_op.create_index("ix_training_jobs_company_brand", ["company_id", "brand_id"])
        batch_op.create_index("ix_training_jobs_model_type_code", ["model_type_code"])

    # ── 20-25. ADD COLUMNS to model_versions ──────────────────────────────
    with op.batch_alter_table("model_versions") as batch_op:
        batch_op.add_column(sa.Column("workspace_id", sa.String(64), nullable=True))
        batch_op.add_column(sa.Column("company_id", sa.String(64), nullable=True))
        batch_op.add_column(sa.Column("brand_id", sa.String(64), nullable=True))
        batch_op.add_column(sa.Column("model_type_code", sa.String(100), nullable=True))
        batch_op.add_column(sa.Column("template_id", sa.String(64), nullable=True))
        batch_op.add_column(sa.Column("dataset_id", sa.String(20), nullable=True))
        batch_op.create_index("ix_model_versions_workspace_id", ["workspace_id"])
        batch_op.create_index("ix_model_versions_company_brand_type",
                               ["company_id", "brand_id", "model_type_code"])

    # ── 26-29. ADD COLUMNS to prediction_logs ─────────────────────────────
    with op.batch_alter_table("prediction_logs") as batch_op:
        batch_op.add_column(sa.Column("workspace_id", sa.String(64), nullable=True))
        batch_op.add_column(sa.Column("company_id", sa.String(64), nullable=True))
        batch_op.add_column(sa.Column("brand_id", sa.String(64), nullable=True))
        batch_op.add_column(sa.Column("model_type_code", sa.String(100), nullable=True))
        batch_op.create_index("ix_prediction_logs_workspace_id", ["workspace_id"])
        batch_op.create_index("ix_prediction_logs_company_brand", ["company_id", "brand_id"])

    # ── 30-34. Seed data ───────────────────────────────────────────────────
    # Insert default workspace, demo company, demo brand, and model_type
    # master-code records. These rows ensure the application always has a
    # valid "default" context to fall back to.
    #
    # NOTE: Existing rows in datasets/training_jobs/model_versions/
    # prediction_logs are NOT back-filled here. The nullable context columns
    # (workspace_id, company_id, brand_id) mean existing rows continue to
    # function without any UPDATE. The application layer (Phase 6-C) will
    # treat NULL as "default" workspace when returning API responses.
    op.execute(
        sa.text(
            "INSERT INTO workspaces (workspace_id, workspace_name) "
            "VALUES ('default', '기본 워크스페이스')"
        )
    )
    op.execute(
        sa.text(
            "INSERT INTO companies (company_id, workspace_id, company_name) "
            "VALUES ('demo_company', 'default', '데모 고객사')"
        )
    )
    op.execute(
        sa.text(
            "INSERT INTO brands (brand_id, company_id, workspace_id, brand_name) "
            "VALUES ('demo_brand', 'demo_company', 'default', '데모 브랜드')"
        )
    )
    # Model type master codes
    model_types = [
        ("sales_drop_prediction", "매출 하락 예측"),
        ("procurement_risk",      "사입 리스크 예측"),
        ("qscv_risk",             "QSCV 리스크 예측"),
        ("sales_forecast",        "매출 예측"),
        ("closure_risk",          "폐점 리스크 예측"),
    ]
    for code, name in model_types:
        op.execute(
            sa.text(
                f"INSERT INTO model_types (model_type_code, model_type_name) "
                f"VALUES ('{code}', '{name}')"
            )
        )

    # ── 35. Production unique index (PostgreSQL only) ──────────────────────
    # Defensive: drop the old single-column index if it was manually created
    # in any PostgreSQL environment (it was never included in the initial
    # migration but the code comment implied it would be).
    # Then create the new composite-scope index.
    #
    # SQLite does not support partial (WHERE-clause) indexes through the
    # Alembic batch API; the business rule is enforced in code instead.
    if _is_postgresql():
        op.execute(
            sa.text(
                "DROP INDEX IF EXISTS uq_one_production_per_model"
            )
        )
        op.execute(
            sa.text(
                "CREATE UNIQUE INDEX uq_production_per_brand "
                "ON model_versions (company_id, brand_id, model_type_code, model_name) "
                "WHERE status = 'production'"
            )
        )


# ---------------------------------------------------------------------------
# Downgrade
# ---------------------------------------------------------------------------

def downgrade() -> None:
    """Revert Phase 6-B schema changes."""

    # ── Drop partial unique index (PostgreSQL only) ────────────────────────
    if _is_postgresql():
        op.execute(sa.text("DROP INDEX IF EXISTS uq_production_per_brand"))
        # NOTE: uq_one_production_per_model is NOT restored here because it
        # never actually existed in any migrated database.

    # ── Remove columns from prediction_logs ───────────────────────────────
    with op.batch_alter_table("prediction_logs") as batch_op:
        batch_op.drop_index("ix_prediction_logs_company_brand")
        batch_op.drop_index("ix_prediction_logs_workspace_id")
        batch_op.drop_column("model_type_code")
        batch_op.drop_column("brand_id")
        batch_op.drop_column("company_id")
        batch_op.drop_column("workspace_id")

    # ── Remove columns from model_versions ────────────────────────────────
    with op.batch_alter_table("model_versions") as batch_op:
        batch_op.drop_index("ix_model_versions_company_brand_type")
        batch_op.drop_index("ix_model_versions_workspace_id")
        batch_op.drop_column("dataset_id")
        batch_op.drop_column("template_id")
        batch_op.drop_column("model_type_code")
        batch_op.drop_column("brand_id")
        batch_op.drop_column("company_id")
        batch_op.drop_column("workspace_id")

    # ── Remove columns from training_jobs ─────────────────────────────────
    with op.batch_alter_table("training_jobs") as batch_op:
        batch_op.drop_index("ix_training_jobs_model_type_code")
        batch_op.drop_index("ix_training_jobs_company_brand")
        batch_op.drop_index("ix_training_jobs_workspace_id")
        batch_op.drop_column("template_id")
        batch_op.drop_column("model_type_code")
        batch_op.drop_column("brand_id")
        batch_op.drop_column("company_id")
        batch_op.drop_column("workspace_id")

    # ── Remove columns from datasets ──────────────────────────────────────
    with op.batch_alter_table("datasets") as batch_op:
        batch_op.drop_index("ix_datasets_model_type_code")
        batch_op.drop_index("ix_datasets_company_brand")
        batch_op.drop_index("ix_datasets_workspace_id")
        batch_op.drop_column("template_id")
        batch_op.drop_column("model_type_code")
        batch_op.drop_column("dataset_type")
        batch_op.drop_column("brand_id")
        batch_op.drop_column("company_id")
        batch_op.drop_column("workspace_id")

    # ── Drop new tables (reverse dependency order) ─────────────────────────
    op.drop_table("brand_required_items")
    op.drop_table("feature_column_mappings")
    op.drop_table("feature_template_items")
    op.drop_table("feature_templates")
    op.drop_table("model_types")
    op.drop_table("brands")
    op.drop_table("companies")
    op.drop_table("workspaces")
