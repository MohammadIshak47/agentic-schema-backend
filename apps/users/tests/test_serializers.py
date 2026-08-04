import pytest

from apps.users.serializers import UserSerializer
from tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def test_user_serializer_exposes_the_fields_the_frontend_type_expects():
    user = UserFactory(full_name="Ada Lovelace")

    data = UserSerializer(user).data

    assert set(data.keys()) == {
        "id", "tenant_id", "email", "full_name", "role", "is_active", "last_login", "created_at",
    }
    assert data["full_name"] == "Ada Lovelace"
