from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken, TokenError

from apps.authentication.serializers import (
    ChangePasswordSerializer,
    LoginSerializer,
    LogoutSerializer,
    ProfileUpdateSerializer,
    SessionSerializer,
)
from apps.tenants.serializers import TenantSerializer
from apps.users.serializers import UserSerializer


class LoginView(APIView):
    """POST /api/v1/auth/login/ -> { access, refresh, user, tenant }"""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]

        refresh = RefreshToken.for_user(user)

        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "user": UserSerializer(user).data,
                "tenant": TenantSerializer(user.tenant).data if user.tenant else None,
            },
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    """POST /api/v1/auth/logout/ { refresh } -> 204

    Blacklists the refresh token so it can no longer be used, even though
    the (still-valid-for-a-few-minutes) access token can't be revoked
    server-side — that's an inherent tradeoff of stateless JWTs, mitigated
    by the short ACCESS_TOKEN_LIFETIME configured in settings.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            token = RefreshToken(serializer.validated_data["refresh"])
            token.blacklist()
        except TokenError as exc:
            raise ValidationError({"refresh": "Invalid or already-expired token."}) from exc

        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    """GET /api/v1/auth/me/ -> { user, tenant }
    PATCH /api/v1/auth/me/ { fullName } -> { user, tenant }

    GET lets the frontend validate a persisted token on app boot and
    refresh its cached user/tenant snapshot. PATCH backs the Settings
    page's Profile tab.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(self._payload(request.user))

    def patch(self, request):
        serializer = ProfileUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        user = request.user
        if "full_name" in serializer.validated_data:
            user.full_name = serializer.validated_data["full_name"]
            user.save(update_fields=["full_name"])

        return Response(self._payload(user))

    @staticmethod
    def _payload(user):
        return {
            "user": UserSerializer(user).data,
            "tenant": TenantSerializer(user.tenant).data if user.tenant else None,
        }


class ChangePasswordView(APIView):
    """POST /api/v1/security/change-password/ { currentPassword, newPassword } -> 204"""

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)

        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class SessionListView(APIView):
    """GET /api/v1/security/sessions/ -> active (non-blacklisted) refresh
    tokens for the user, i.e. devices/browsers currently logged in.
    """

    def get(self, request):
        blacklisted_ids = BlacklistedToken.objects.filter(
            token__user=request.user
        ).values_list("token_id", flat=True)

        tokens = (
            OutstandingToken.objects.filter(user=request.user)
            .exclude(id__in=blacklisted_ids)
            .order_by("-created_at")
        )
        return Response(SessionSerializer(tokens, many=True).data)


class SessionRevokeView(APIView):
    """DELETE /api/v1/security/sessions/:jti/ -> 204

    Blacklists that refresh token, signing the corresponding device/browser
    out the next time its access token expires.
    """

    def delete(self, request, jti):
        token = OutstandingToken.objects.filter(user=request.user, jti=jti).first()
        if token is None:
            raise NotFound("Session not found.")

        BlacklistedToken.objects.get_or_create(token=token)
        return Response(status=status.HTTP_204_NO_CONTENT)
