"""P3-011 – Unit tests for Membership, APIKey, UsageRecord, BillingSubscription ORM entities."""

import pytest
from sqlalchemy import inspect

from app.models.db_models import (
    APIKey,
    BillingSubscription,
    Membership,
    Organization,
    UsageRecord,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _col_names(model_class):
    mapper = inspect(model_class)
    return {col.key for col in mapper.mapper.column_attrs}


def _fk_targets(model_class):
    mapper = inspect(model_class)
    targets = set()
    for col in mapper.mapper.columns:
        for fk in col.foreign_keys:
            targets.add(fk.target_fullname)
    return targets


# ---------------------------------------------------------------------------
# Membership
# ---------------------------------------------------------------------------


class TestMembership:
    def test_required_columns_present(self):
        cols = _col_names(Membership)
        assert {"id", "org_id", "user_id", "role", "is_active"} <= cols

    def test_timestamp_columns_present(self):
        cols = _col_names(Membership)
        assert {"created_at", "updated_at"} <= cols

    def test_org_id_foreign_key_points_to_organizations(self):
        targets = _fk_targets(Membership)
        assert "organizations.id" in targets

    def test_default_role_is_member(self):
        table = Membership.__table__
        assert table.c.role.default.arg == "member"

    def test_default_is_active_true(self):
        table = Membership.__table__
        assert table.c.is_active.default.arg is True

    def test_unique_constraint_org_user(self):
        from sqlalchemy import inspect as sa_inspect
        table = Membership.__table__
        uq_names = {uc.name for uc in table.constraints if hasattr(uc, "columns")}
        assert "uq_membership_org_user" in uq_names


# ---------------------------------------------------------------------------
# APIKey
# ---------------------------------------------------------------------------


class TestAPIKey:
    def test_required_columns_present(self):
        cols = _col_names(APIKey)
        assert {
            "id",
            "org_id",
            "name",
            "key_prefix",
            "key_hash",
            "scopes",
            "is_active",
            "request_count",
        } <= cols

    def test_no_raw_secret_column(self):
        cols = _col_names(APIKey)
        assert "raw_secret" not in cols
        assert "secret" not in cols

    def test_org_id_foreign_key(self):
        assert "organizations.id" in _fk_targets(APIKey)

    def test_scopes_defaults_to_callable(self):
        table = APIKey.__table__
        assert table.c.scopes.default.is_callable

    def test_is_active_default_true(self):
        table = APIKey.__table__
        assert table.c.is_active.default.arg is True

    def test_request_count_defaults_to_zero(self):
        table = APIKey.__table__
        assert table.c.request_count.default.arg == 0

    def test_last_used_at_nullable(self):
        mapper = inspect(APIKey)
        col = mapper.mapper.columns["last_used_at"]
        assert col.nullable is True


# ---------------------------------------------------------------------------
# UsageRecord
# ---------------------------------------------------------------------------


class TestUsageRecord:
    def test_required_columns_present(self):
        cols = _col_names(UsageRecord)
        assert {
            "id", "org_id", "billing_period",
            "eval_runs", "test_cases_executed",
            "judge_calls", "storage_bytes",
            "api_requests", "llm_tokens_consumed",
        } <= cols

    def test_counters_default_to_zero(self):
        table = UsageRecord.__table__
        assert table.c.eval_runs.default.arg == 0
        assert table.c.test_cases_executed.default.arg == 0
        assert table.c.judge_calls.default.arg == 0
        assert table.c.storage_bytes.default.arg == 0
        assert table.c.api_requests.default.arg == 0
        assert table.c.llm_tokens_consumed.default.arg == 0

    def test_org_id_foreign_key(self):
        assert "organizations.id" in _fk_targets(UsageRecord)

    def test_unique_constraint_org_period(self):
        table = UsageRecord.__table__
        uq_names = {uc.name for uc in table.constraints if hasattr(uc, "columns")}
        assert "uq_usage_org_period" in uq_names


# ---------------------------------------------------------------------------
# BillingSubscription
# ---------------------------------------------------------------------------


class TestBillingSubscription:
    def test_required_columns_present(self):
        cols = _col_names(BillingSubscription)
        assert {"id", "org_id", "plan", "status", "plan_limits"} <= cols

    def test_default_plan_is_free(self):
        table = BillingSubscription.__table__
        assert table.c.plan.default.arg == "free"

    def test_default_status_is_active(self):
        table = BillingSubscription.__table__
        assert table.c.status.default.arg == "active"

    def test_no_raw_payment_credentials(self):
        cols = _col_names(BillingSubscription)
        assert "api_secret" not in cols
        assert "card_number" not in cols

    def test_external_ids_nullable(self):
        mapper = inspect(BillingSubscription)
        assert mapper.mapper.columns["external_subscription_id"].nullable is True
        assert mapper.mapper.columns["external_customer_id"].nullable is True

    def test_org_id_foreign_key(self):
        assert "organizations.id" in _fk_targets(BillingSubscription)

    def test_unique_constraint_org(self):
        table = BillingSubscription.__table__
        uq_names = {uc.name for uc in table.constraints if hasattr(uc, "columns")}
        assert "uq_billing_org" in uq_names


# ---------------------------------------------------------------------------
# Organization back-relationships
# ---------------------------------------------------------------------------


class TestOrganizationRelationships:
    def test_organization_has_memberships_relationship(self):
        assert hasattr(Organization, "memberships")

    def test_organization_has_api_keys_relationship(self):
        assert hasattr(Organization, "api_keys")

    def test_organization_has_usage_records_relationship(self):
        assert hasattr(Organization, "usage_records")

    def test_organization_has_billing_subscription_relationship(self):
        assert hasattr(Organization, "billing_subscription")
