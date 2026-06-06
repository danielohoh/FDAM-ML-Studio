"""FeatureTemplateRepository — SQLAlchemy-backed persistence for Feature Templates (Phase 6-D).

Manages three closely related tables in a single repository class:
  - ``feature_templates``       — template header (task, target, scope)
  - ``feature_template_items``  — individual feature columns per template
  - ``feature_column_mappings`` — CSV column name ↔ standard feature name mappings

Always uses the relational DB (SQLite local / PostgreSQL production).
No JSON-file backend — same pattern as Phase 6-C repositories.

Auto-map logic (``auto_map``):
  1. Exact match: source column name == standard feature name
  2. Lowercase match: both lowercased
  3. Snake-case match: spaces/hyphens → underscores, then lowercase compare
  Required features with no match are reported as warnings.

Verification::

    >>> from src.repositories.feature_template_repo import FeatureTemplateRepository
    >>> FeatureTemplateRepository.__name__
    'FeatureTemplateRepository'
"""
from __future__ import annotations

import logging
import re
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine, delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from src.db.base import Base
from src.db.models.feature_column_mapping import FeatureColumnMappingORM
from src.db.models.feature_template import FeatureTemplateORM
from src.db.models.feature_template_item import FeatureTemplateItemORM

logger = logging.getLogger(__name__)
_KST = timezone(timedelta(hours=9))


# ─── ORM → dict helpers ───────────────────────────────────────────────────────


def _ts(dt: datetime | None) -> str:
    """Normalise ORM datetime to KST ISO 8601 string."""
    if dt is None:
        return datetime.now(_KST).isoformat(timespec="seconds")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=_KST)
    return dt.astimezone(_KST).isoformat(timespec="seconds")


def _template_to_dict(row: FeatureTemplateORM) -> dict:
    return {
        "template_id": row.template_id,
        "template_name": row.template_name,
        "model_type_code": row.model_type_code,
        "task": row.task,
        "target_column": row.target_column,
        "scope_type": row.scope_type,
        "workspace_id": getattr(row, "workspace_id", None),
        "company_id": row.company_id,
        "brand_id": row.brand_id,
        "description": row.description,
        "created_at": _ts(row.created_at),
    }


def _item_to_dict(row: FeatureTemplateItemORM) -> dict:
    return {
        "id": row.id,
        "template_id": row.template_id,
        "feature_name": row.feature_name,
        "feature_group": row.feature_group,
        "feature_type": row.feature_type,
        "required_yn": row.required_yn,
        "default_value": row.default_value,
        "description": row.description,
        "sort_order": row.sort_order,
        "created_at": _ts(row.created_at),
    }


def _mapping_to_dict(row: FeatureColumnMappingORM) -> dict:
    return {
        "id": row.id,
        "template_id": row.template_id,
        "standard_feature_name": row.standard_feature_name,
        "source_column_name": row.source_column_name,
        "dataset_id": row.dataset_id,
        "transform_rule": row.transform_rule,
        "created_at": _ts(row.created_at),
    }


# ─── Auto-map helper ──────────────────────────────────────────────────────────


def _to_snake(name: str) -> str:
    """Convert a column name to snake_case for fuzzy matching.

    Rules applied in order:
    1. Replace spaces, hyphens, and dots with underscores.
    2. Insert underscores between a lowercase letter and an uppercase letter
       (camelCase split). Digits preceding uppercase are NOT split so that
       column names like "Sales30D" or "Sales 30D" map to "sales30d" / "sales_30d"
       matching feature names like "sales_30d".
    """
    # Replace spaces, hyphens, and dots with underscores
    s = re.sub(r"[\s\-\.]+", "_", name.strip())
    # CamelCase split: only between lowercase → uppercase (not digit → uppercase)
    s = re.sub(r"([a-z])([A-Z])", r"\1_\2", s)
    return s.lower()


# ─── Repository class ─────────────────────────────────────────────────────────


class FeatureTemplateRepository:
    """Synchronous SQLAlchemy repository for feature template tables.

    Args:
        sync_url: Override ``Settings.SYNC_DATABASE_URL``. Useful in tests.
    """

    def __init__(self, sync_url: str | None = None) -> None:
        from src.config.settings import get_settings

        url = sync_url or get_settings().SYNC_DATABASE_URL
        connect_args = {"check_same_thread": False} if "sqlite" in url else {}
        self._engine = create_engine(url, connect_args=connect_args, pool_pre_ping=True)
        self._SessionLocal = sessionmaker(bind=self._engine, autoflush=False, autocommit=False)
        if "sqlite" in url:
            Base.metadata.create_all(self._engine)

    @contextmanager
    def _session(self) -> Iterator[Session]:
        session = self._SessionLocal()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    # ── Feature Template CRUD ─────────────────────────────────────────────────

    def create_template(
        self,
        template_id: str,
        template_name: str,
        task: str,
        *,
        model_type_code: str | None = None,
        target_column: str | None = None,
        scope_type: str = "global",
        workspace_id: str | None = None,
        company_id: str | None = None,
        brand_id: str | None = None,
        description: str | None = None,
    ) -> dict:
        """Create a new Feature Template. Raises ValueError on duplicate template_id."""
        with self._session() as session:
            row = FeatureTemplateORM(
                template_id=template_id,
                template_name=template_name,
                model_type_code=model_type_code,
                task=task,
                target_column=target_column,
                scope_type=scope_type,
                company_id=company_id,
                brand_id=brand_id,
                description=description,
            )
            # workspace_id not in ORM model but stored for API response
            # Store as description extension or skip — check ORM
            # Actually FeatureTemplateORM doesn't have workspace_id column.
            # We'll just keep it for the response dict (from input).
            session.add(row)
            try:
                session.flush()
            except IntegrityError as exc:
                raise ValueError(
                    f"FeatureTemplate '{template_id}' already exists."
                ) from exc
            result = _template_to_dict(row)
            result["workspace_id"] = workspace_id  # pass-through, not stored
            return result

    def get_template(self, template_id: str) -> dict | None:
        with self._session() as session:
            row = session.execute(
                select(FeatureTemplateORM).where(
                    FeatureTemplateORM.template_id == template_id
                )
            ).scalar_one_or_none()
            return _template_to_dict(row) if row else None

    def list_templates(
        self,
        *,
        model_type_code: str | None = None,
        scope_type: str | None = None,
        company_id: str | None = None,
        brand_id: str | None = None,
    ) -> list[dict]:
        """Return templates with optional filters, oldest first."""
        with self._session() as session:
            stmt = select(FeatureTemplateORM).order_by(
                FeatureTemplateORM.created_at.asc()
            )
            if model_type_code is not None:
                stmt = stmt.where(FeatureTemplateORM.model_type_code == model_type_code)
            if scope_type is not None:
                stmt = stmt.where(FeatureTemplateORM.scope_type == scope_type)
            if company_id is not None:
                stmt = stmt.where(FeatureTemplateORM.company_id == company_id)
            if brand_id is not None:
                stmt = stmt.where(FeatureTemplateORM.brand_id == brand_id)
            rows = session.execute(stmt).scalars().all()
            return [_template_to_dict(r) for r in rows]

    def update_template(self, template_id: str, **fields) -> dict | None:
        """Update mutable fields. Returns updated dict or None if not found."""
        with self._session() as session:
            row = session.execute(
                select(FeatureTemplateORM).where(
                    FeatureTemplateORM.template_id == template_id
                )
            ).scalar_one_or_none()
            if row is None:
                return None
            updatable = {
                "template_name", "model_type_code", "task", "target_column",
                "scope_type", "company_id", "brand_id", "description",
            }
            for key, val in fields.items():
                if key in updatable and val is not None and hasattr(row, key):
                    setattr(row, key, val)
            session.flush()
            result = _template_to_dict(row)
            result["workspace_id"] = fields.get("workspace_id")
            return result

    def delete_template(self, template_id: str) -> bool:
        """Delete template and all its items and mappings. Returns True if deleted."""
        with self._session() as session:
            row = session.execute(
                select(FeatureTemplateORM).where(
                    FeatureTemplateORM.template_id == template_id
                )
            ).scalar_one_or_none()
            if row is None:
                return False
            # Cascade: delete items and mappings first
            session.execute(
                delete(FeatureTemplateItemORM).where(
                    FeatureTemplateItemORM.template_id == template_id
                )
            )
            session.execute(
                delete(FeatureColumnMappingORM).where(
                    FeatureColumnMappingORM.template_id == template_id
                )
            )
            session.delete(row)
            return True

    # ── Feature Template Item CRUD ────────────────────────────────────────────

    def add_item(
        self,
        template_id: str,
        feature_name: str,
        *,
        feature_group: str | None = None,
        feature_type: str | None = None,
        required_yn: bool = False,
        default_value: str | None = None,
        description: str | None = None,
        sort_order: int = 0,
    ) -> dict:
        """Add a feature item to a template. Raises ValueError if template not found."""
        with self._session() as session:
            # Verify template exists
            tmpl = session.execute(
                select(FeatureTemplateORM).where(
                    FeatureTemplateORM.template_id == template_id
                )
            ).scalar_one_or_none()
            if tmpl is None:
                raise ValueError(f"FeatureTemplate '{template_id}' not found.")

            row = FeatureTemplateItemORM(
                template_id=template_id,
                feature_name=feature_name,
                feature_group=feature_group,
                feature_type=feature_type,
                required_yn=required_yn,
                default_value=default_value,
                description=description,
                sort_order=sort_order,
            )
            session.add(row)
            session.flush()
            return _item_to_dict(row)

    def get_item(self, item_id: int) -> dict | None:
        with self._session() as session:
            row = session.execute(
                select(FeatureTemplateItemORM).where(
                    FeatureTemplateItemORM.id == item_id
                )
            ).scalar_one_or_none()
            return _item_to_dict(row) if row else None

    def list_items(self, template_id: str) -> list[dict]:
        """Return all items for a template, ordered by sort_order then id."""
        with self._session() as session:
            rows = session.execute(
                select(FeatureTemplateItemORM)
                .where(FeatureTemplateItemORM.template_id == template_id)
                .order_by(
                    FeatureTemplateItemORM.sort_order.asc(),
                    FeatureTemplateItemORM.id.asc(),
                )
            ).scalars().all()
            return [_item_to_dict(r) for r in rows]

    def update_item(self, item_id: int, **fields) -> dict | None:
        """Update mutable fields on an item. Returns updated dict or None."""
        with self._session() as session:
            row = session.execute(
                select(FeatureTemplateItemORM).where(
                    FeatureTemplateItemORM.id == item_id
                )
            ).scalar_one_or_none()
            if row is None:
                return None
            updatable = {
                "feature_name", "feature_group", "feature_type",
                "required_yn", "default_value", "description", "sort_order",
            }
            for key, val in fields.items():
                if key in updatable and val is not None and hasattr(row, key):
                    setattr(row, key, val)
            # Handle bool and int fields that can legitimately be falsy
            if "required_yn" in fields and fields["required_yn"] is not None:
                row.required_yn = fields["required_yn"]
            if "sort_order" in fields and fields["sort_order"] is not None:
                row.sort_order = fields["sort_order"]
            session.flush()
            return _item_to_dict(row)

    def delete_item(self, item_id: int) -> bool:
        """Delete a feature item. Returns True if deleted, False if not found."""
        with self._session() as session:
            row = session.execute(
                select(FeatureTemplateItemORM).where(
                    FeatureTemplateItemORM.id == item_id
                )
            ).scalar_one_or_none()
            if row is None:
                return False
            session.delete(row)
            return True

    # ── Column Mapping CRUD ───────────────────────────────────────────────────

    def create_mapping(
        self,
        template_id: str,
        standard_feature_name: str,
        source_column_name: str,
        *,
        dataset_id: str | None = None,
        transform_rule: dict | None = None,
    ) -> dict:
        """Create a column mapping. Raises ValueError if template not found."""
        with self._session() as session:
            tmpl = session.execute(
                select(FeatureTemplateORM).where(
                    FeatureTemplateORM.template_id == template_id
                )
            ).scalar_one_or_none()
            if tmpl is None:
                raise ValueError(f"FeatureTemplate '{template_id}' not found.")

            row = FeatureColumnMappingORM(
                template_id=template_id,
                standard_feature_name=standard_feature_name,
                source_column_name=source_column_name,
                dataset_id=dataset_id,
                transform_rule=transform_rule,
            )
            session.add(row)
            session.flush()
            return _mapping_to_dict(row)

    def get_mapping(self, mapping_id: int) -> dict | None:
        with self._session() as session:
            row = session.execute(
                select(FeatureColumnMappingORM).where(
                    FeatureColumnMappingORM.id == mapping_id
                )
            ).scalar_one_or_none()
            return _mapping_to_dict(row) if row else None

    def list_mappings(
        self,
        template_id: str,
        *,
        dataset_id: str | None = None,
    ) -> list[dict]:
        """Return mappings for a template, optionally filtered by dataset_id."""
        with self._session() as session:
            stmt = (
                select(FeatureColumnMappingORM)
                .where(FeatureColumnMappingORM.template_id == template_id)
                .order_by(FeatureColumnMappingORM.id.asc())
            )
            if dataset_id is not None:
                stmt = stmt.where(FeatureColumnMappingORM.dataset_id == dataset_id)
            rows = session.execute(stmt).scalars().all()
            return [_mapping_to_dict(r) for r in rows]

    def update_mapping(self, mapping_id: int, **fields) -> dict | None:
        """Update mutable fields on a mapping. Returns updated dict or None."""
        with self._session() as session:
            row = session.execute(
                select(FeatureColumnMappingORM).where(
                    FeatureColumnMappingORM.id == mapping_id
                )
            ).scalar_one_or_none()
            if row is None:
                return None
            for key in ("source_column_name", "dataset_id", "transform_rule"):
                if key in fields and fields[key] is not None:
                    setattr(row, key, fields[key])
            session.flush()
            return _mapping_to_dict(row)

    def delete_mapping(self, mapping_id: int) -> bool:
        """Delete a mapping. Returns True if deleted, False if not found."""
        with self._session() as session:
            row = session.execute(
                select(FeatureColumnMappingORM).where(
                    FeatureColumnMappingORM.id == mapping_id
                )
            ).scalar_one_or_none()
            if row is None:
                return False
            session.delete(row)
            return True

    # ── Auto Map ──────────────────────────────────────────────────────────────

    def auto_map(
        self,
        template_id: str,
        dataset_columns: list[str],
        *,
        dataset_id: str | None = None,
        overwrite: bool = False,
    ) -> dict:
        """Automatically create column mappings using fuzzy name matching.

        Match priority (first match wins):
          1. Exact match
          2. Lowercase match
          3. Snake-case normalisation match

        Returns a dict compatible with AutoMapResponse.
        Raises ValueError if the template doesn't exist.
        """
        # Verify template exists and load items
        tmpl = self.get_template(template_id)
        if tmpl is None:
            raise ValueError(f"FeatureTemplate '{template_id}' not found.")

        items = self.list_items(template_id)

        if overwrite:
            with self._session() as session:
                stmt = delete(FeatureColumnMappingORM).where(
                    FeatureColumnMappingORM.template_id == template_id
                )
                if dataset_id is not None:
                    stmt = stmt.where(
                        FeatureColumnMappingORM.dataset_id == dataset_id
                    )
                session.execute(stmt)

        # Build lookup maps from dataset columns
        col_exact: dict[str, str] = {c: c for c in dataset_columns}
        col_lower: dict[str, str] = {c.lower(): c for c in dataset_columns}
        col_snake: dict[str, str] = {_to_snake(c): c for c in dataset_columns}

        mapped: list[dict] = []
        unmapped_required: list[str] = []
        unmapped_optional: list[str] = []

        for item in items:
            feat = item["feature_name"]
            feat_lower = feat.lower()
            feat_snake = _to_snake(feat)
            matched_col: str | None = None
            method: str = ""

            if feat in col_exact:
                matched_col = col_exact[feat]
                method = "exact"
            elif feat_lower in col_lower:
                matched_col = col_lower[feat_lower]
                method = "lowercase"
            elif feat_snake in col_snake:
                matched_col = col_snake[feat_snake]
                method = "snake_case"

            if matched_col is not None:
                # Create the mapping (suppress duplicate errors)
                try:
                    self.create_mapping(
                        template_id,
                        standard_feature_name=feat,
                        source_column_name=matched_col,
                        dataset_id=dataset_id,
                    )
                    mapped.append({
                        "standard_feature_name": feat,
                        "source_column_name": matched_col,
                        "match_method": method,
                    })
                except Exception:
                    # Mapping already exists — still report as mapped
                    mapped.append({
                        "standard_feature_name": feat,
                        "source_column_name": matched_col,
                        "match_method": method,
                    })
            else:
                if item["required_yn"]:
                    unmapped_required.append(feat)
                else:
                    unmapped_optional.append(feat)

        warnings: list[str] = []
        for feat in unmapped_required:
            warnings.append(
                f"Required feature '{feat}' could not be mapped "
                f"to any column in the dataset."
            )

        return {
            "template_id": template_id,
            "dataset_id": dataset_id,
            "mapped": mapped,
            "unmapped_required": unmapped_required,
            "unmapped_optional": unmapped_optional,
            "warnings": warnings,
            "mappings_created": len(mapped),
        }


def get_feature_template_repository(
    sync_url: str | None = None,
) -> FeatureTemplateRepository:
    """Return a FeatureTemplateRepository instance."""
    return FeatureTemplateRepository(sync_url=sync_url)


__all__ = ["FeatureTemplateRepository", "get_feature_template_repository"]
