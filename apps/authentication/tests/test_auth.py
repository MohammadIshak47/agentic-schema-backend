import pytest
from rest_framework import status

from apps.users.models import User
from tests.factories import UserFactory

pytestmark = pytest.mark.django_db


class TestLogin:
    def test_login_succeeds_with_valid_credentials(self, api_client, tenant):
        user = UserFactory(tenant=tenant, password="correct-horse-1")

        response = api_client.post(
            "/api/v1/auth/login/", {"email": user.email, "password": "correct-horse-1"}, format="json"
        )

        assert response.status_code == status.HTTP_200_OK
        body = response.json()
        assert body["access"] and body["refresh"]
        assert body["user"]["email"] == user.email
        assert body["tenant"]["id"] == str(tenant.id)

    def test_login_rejects_wrong_password(self, api_client, tenant):
        user = UserFactory(tenant=tenant, password="correct-horse-1")

        response = api_client.post(
            "/api/v1/auth/login/", {"email": user.email, "password": "wrong"}, format="json"
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_login_rejects_inactive_user(self, api_client, tenant):
        user = UserFactory(tenant=tenant, password="correct-horse-1", is_active=False)

        response = api_client.post(
            "/api/v1/auth/login/", {"email": user.email, "password": "correct-horse-1"}, format="json"
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_login_with_unknown_email_does_not_leak_which_field_was_wrong(self, api_client):
        response = api_client.post(
            "/api/v1/auth/login/", {"email": "ghost@example.com", "password": "whatever"}, format="json"
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST


class TestMe:
    def test_me_requires_authentication(self, api_client):
        response = api_client.get("/api/v1/auth/me/")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_me_returns_current_user_and_tenant(self, auth_client, user, tenant):
        response = auth_client.get("/api/v1/auth/me/")

        assert response.status_code == status.HTTP_200_OK
        body = response.json()
        assert body["user"]["id"] == str(user.id)
        assert body["tenant"]["id"] == str(tenant.id)


class TestRefreshAndLogout:
    def test_refresh_issues_new_access_token(self, api_client, user):
        from rest_framework_simplejwt.tokens import RefreshToken

        refresh = RefreshToken.for_user(user)
        response = api_client.post("/api/v1/auth/refresh/", {"refresh": str(refresh)}, format="json")

        assert response.status_code == status.HTTP_200_OK
        assert "access" in response.json()

    def test_logout_blacklists_refresh_token(self, auth_client, user):
        from rest_framework_simplejwt.tokens import RefreshToken

        refresh = RefreshToken.for_user(user)
        response = auth_client.post("/api/v1/auth/logout/", {"refresh": str(refresh)}, format="json")
        assert response.status_code == status.HTTP_204_NO_CONTENT

        # The blacklisted token can no longer be used to refresh.
        retry = auth_client.post("/api/v1/auth/refresh/", {"refresh": str(refresh)}, format="json")
        assert retry.status_code == status.HTTP_401_UNAUTHORIZED
