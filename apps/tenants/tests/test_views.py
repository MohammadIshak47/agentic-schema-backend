import pytest
from rest_framework import status

from apps.tenants.models import TenantMembership
from tests.factories import TenantFactory, UserFactory

pytestmark = pytest.mark.django_db


class TestTenantList:
    def test_user_only_sees_tenants_they_belong_to(self, auth_client, tenant, other_tenant):
        response = auth_client.get("/api/v1/tenants/")

        assert response.status_code == status.HTTP_200_OK
        ids = {t["id"] for t in response.json()["results"]}
        assert ids == {str(tenant.id)}

    def test_unauthenticated_request_is_rejected(self, api_client):
        response = api_client.get("/api/v1/tenants/")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED


class TestTenantSwitch:
    def test_user_can_switch_to_a_tenant_they_belong_to(self, auth_client, user, other_tenant):
        TenantMembership.objects.create(user=user, tenant=other_tenant, role=TenantMembership.Role.EDITOR)

        response = auth_client.post(f"/api/v1/tenants/{other_tenant.id}/switch/")

        assert response.status_code == status.HTTP_200_OK
        body = response.json()
        assert body["tenant"]["id"] == str(other_tenant.id)
        assert body["access"]

        user.refresh_from_db()
        assert user.tenant_id == other_tenant.id

    def test_user_cannot_switch_to_a_tenant_they_do_not_belong_to(self, auth_client, other_tenant):
        response = auth_client.post(f"/api/v1/tenants/{other_tenant.id}/switch/")
        assert response.status_code == status.HTTP_403_FORBIDDEN
