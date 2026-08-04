import pytest
from rest_framework import status

from apps.billing.models import Invoice

pytestmark = pytest.mark.django_db


class TestBillingOverview:
    def test_overview_returns_plan_usage_and_invoices(self, auth_client, tenant):
        Invoice.objects.create(
            tenant=tenant, plan="pro", amount_cents=9900, status=Invoice.Status.PAID,
            period_start="2026-06-01", period_end="2026-06-28",
        )

        response = auth_client.get("/api/v1/billing/overview/")

        assert response.status_code == status.HTTP_200_OK
        body = response.json()
        assert body["tenant"]["id"] == str(tenant.id)
        assert len(body["invoices"]) == 1
        assert "creditsUsagePercent" in body

    def test_overview_requires_authentication(self, api_client):
        response = api_client.get("/api/v1/billing/overview/")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_overview_does_not_leak_another_tenants_invoices(self, auth_client, other_tenant):
        Invoice.objects.create(
            tenant=other_tenant, plan="pro", amount_cents=9900, status=Invoice.Status.PAID,
            period_start="2026-06-01", period_end="2026-06-28",
        )
        response = auth_client.get("/api/v1/billing/overview/")
        assert response.json()["invoices"] == []


class TestPlanChange:
    def test_change_plan_updates_tenant_and_creates_invoice(self, auth_client, tenant):
        response = auth_client.post("/api/v1/billing/change-plan/", {"plan": "enterprise"}, format="json")

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["tenant"]["plan"] == "enterprise"

        tenant.refresh_from_db()
        assert tenant.plan == "enterprise"
        assert tenant.ai_credits_limit == 100000
        assert Invoice.objects.filter(tenant=tenant, plan="enterprise").exists()

    def test_change_plan_rejects_an_unknown_plan(self, auth_client):
        response = auth_client.post("/api/v1/billing/change-plan/", {"plan": "ultra"}, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST
