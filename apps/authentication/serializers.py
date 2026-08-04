from django.contrib.auth import authenticate
from rest_framework import serializers

from apps.tenants.serializers import TenantSerializer
from apps.users.serializers import UserSerializer


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        user = authenticate(
            request=self.context.get("request"),
            username=attrs["email"],
            password=attrs["password"],
        )
        if user is None:
            raise serializers.ValidationError("Invalid email or password.", code="authorization")
        if not user.is_active:
            raise serializers.ValidationError("This account has been deactivated.", code="authorization")

        attrs["user"] = user
        return attrs


class LoginResponseSerializer(serializers.Serializer):
    """Documents the login response shape (also used to build it explicitly
    in the view, so this mainly exists for drf-spectacular / API docs and
    as a single source of truth for the contract)."""

    access = serializers.CharField()
    refresh = serializers.CharField()
    user = UserSerializer()
    tenant = TenantSerializer(allow_null=True)


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class ProfileUpdateSerializer(serializers.Serializer):
    """Used for PATCH /auth/me/ — deliberately narrow (name only). Email
    changes and role changes go through separate, more guarded flows in a
    real system (email verification, admin-only role changes)."""

    full_name = serializers.CharField(max_length=255, required=False, allow_blank=True)


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, min_length=8, trim_whitespace=False)

    def validate_current_password(self, value):
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value


class SessionSerializer(serializers.Serializer):
    jti = serializers.CharField()
    created_at = serializers.DateTimeField()
    expires_at = serializers.DateTimeField()
