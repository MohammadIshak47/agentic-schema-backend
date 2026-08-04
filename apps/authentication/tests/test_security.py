import pytest
from rest_framework import status
from rest_framework_simplejwt.tokens import RefreshToken

from tests.factories import UserFactory

pytestmark = pytest.mark.django_db


class TestProfileUpdate:
    def test_patch_me_updates_full_name(self, auth_client, user):
        response = auth_client.patch("/api/v1/auth/me/", {"fullName": "New Name"}, format="json")

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["user"]["fullName"] == "New Name"

        user.refresh_from_db()
        assert user.full_name == "New Name"


class TestChangePassword:
    def test_change_password_with_correct_current_password(self, auth_client, user):
        user.set_password("old-password-123")
        user.save()

        response = auth_client.post(
            "/api/v1/security/change-password/",
            {"currentPassword": "old-password-123", "newPassword": "brand-new-password-456"},
            format="json",
        )

        assert response.status_code == status.HTTP_204_NO_CONTENT
        user.refresh_from_db()
        assert user.check_password("brand-new-password-456")

    def test_change_password_rejects_wrong_current_password(self, auth_client, user):
        user.set_password("old-password-123")
        user.save()

        response = auth_client.post(
            "/api/v1/security/change-password/",
            {"currentPassword": "totally-wrong", "newPassword": "brand-new-password-456"},
            format="json",
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        user.refresh_from_db()
        assert user.check_password("old-password-123")

    def test_change_password_rejects_a_too_short_new_password(self, auth_client, user):
        user.set_password("old-password-123")
        user.save()

        response = auth_client.post(
            "/api/v1/security/change-password/",
            {"currentPassword": "old-password-123", "newPassword": "short"},
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST


class TestSessions:
    def test_list_sessions_excludes_blacklisted_tokens(self, auth_client, user):
        active = RefreshToken.for_user(user)
        revoked = RefreshToken.for_user(user)
        revoked.blacklist()

        response = auth_client.get("/api/v1/security/sessions/")

        assert response.status_code == status.HTTP_200_OK
        jtis = {s["jti"] for s in response.json()}
        assert active["jti"] in jtis
        assert revoked["jti"] not in jtis

    def test_revoke_session_blacklists_it(self, auth_client, user):
        token = RefreshToken.for_user(user)

        response = auth_client.delete(f"/api/v1/security/sessions/{token['jti']}/")
        assert response.status_code == status.HTTP_204_NO_CONTENT

        retry = auth_client.get("/api/v1/security/sessions/")
        jtis = {s["jti"] for s in retry.json()}
        assert token["jti"] not in jtis

    def test_cannot_revoke_another_users_session(self, auth_client, other_user):
        foreign_token = RefreshToken.for_user(other_user)

        response = auth_client.delete(f"/api/v1/security/sessions/{foreign_token['jti']}/")
        assert response.status_code == status.HTTP_404_NOT_FOUND
