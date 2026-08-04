import pytest
from rest_framework import status

from apps.notifications.models import NotificationPreference

pytestmark = pytest.mark.django_db


class TestNotificationPreferences:
    def test_get_creates_defaults_on_first_access(self, auth_client, user):
        assert not NotificationPreference.objects.filter(user=user).exists()

        response = auth_client.get("/api/v1/settings/notifications/")

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["emailSchemaGenerated"] is True
        assert NotificationPreference.objects.filter(user=user).exists()

    def test_patch_updates_a_single_preference(self, auth_client, user):
        response = auth_client.patch(
            "/api/v1/settings/notifications/", {"emailProductUpdates": True}, format="json"
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["emailProductUpdates"] is True

        pref = NotificationPreference.objects.get(user=user)
        assert pref.email_product_updates is True

    def test_requires_authentication(self, api_client):
        response = api_client.get("/api/v1/settings/notifications/")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
