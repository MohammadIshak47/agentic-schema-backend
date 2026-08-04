import pytest
from django.db import IntegrityError

from apps.tenants.models import TenantMembership
from tests.factories import TenantFactory, UserFactory

pytestmark = pytest.mark.django_db


def test_tenant_membership_is_unique_per_user_and_tenant():
    tenant = TenantFactory()
    user = UserFactory(tenant=tenant)  # UserFactory's post_generation hook already creates one membership

    with pytest.raises(IntegrityError):
        TenantMembership.objects.create(user=user, tenant=tenant)
