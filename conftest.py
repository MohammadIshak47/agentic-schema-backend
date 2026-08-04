import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from tests.factories import TenantFactory, UserFactory


@pytest.fixture
def tenant(db):
    return TenantFactory()


@pytest.fixture
def user(db, tenant):
    return UserFactory(tenant=tenant)


@pytest.fixture
def other_tenant(db):
    """A second tenant, used to assert cross-tenant data isolation."""
    return TenantFactory()


@pytest.fixture
def other_user(db, other_tenant):
    return UserFactory(tenant=other_tenant)


@pytest.fixture
def api_client():
    return APIClient()


def _authenticate(client, user, tenant):
    access = str(RefreshToken.for_user(user).access_token)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}", HTTP_X_TENANT_ID=str(tenant.id))
    return client


@pytest.fixture
def auth_client(api_client, user, tenant):
    """An APIClient authenticated as `user`, scoped to their own tenant."""
    return _authenticate(api_client, user, tenant)


@pytest.fixture
def other_auth_client(other_tenant, other_user):
    return _authenticate(APIClient(), other_user, other_tenant)
