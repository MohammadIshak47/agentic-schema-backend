import pytest
from rest_framework import status

from tests.factories import GeneratedTableFactory

pytestmark = pytest.mark.django_db


class TestTenantScopedMixin:
    """Exercised through a real tenant-scoped endpoint (dynamicdata) since
    the mixin's job is entirely about how it affects request.tenant
    resolution within DRF's dispatch cycle — a unit test against the
    mixin in isolation would just re-implement DRF's request plumbing.
    """

    def test_x_tenant_id_header_for_a_tenant_the_user_does_not_belong_to_is_rejected(
        self, auth_client, other_tenant
    ):
        GeneratedTableFactory(schema__tenant=other_tenant, name="products")

        response = auth_client.get("/api/v1/data/products/", HTTP_X_TENANT_ID=str(other_tenant.id))

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_membership_grants_access_via_header_even_when_not_the_default_tenant(
        self, auth_client, user, other_tenant
    ):
        from apps.tenants.models import TenantMembership

        TenantMembership.objects.create(user=user, tenant=other_tenant, role=TenantMembership.Role.VIEWER)
        GeneratedTableFactory(schema__tenant=other_tenant, name="products")

        response = auth_client.get("/api/v1/data/products/", HTTP_X_TENANT_ID=str(other_tenant.id))

        assert response.status_code == status.HTTP_200_OK
