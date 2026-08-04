from rest_framework import serializers

from apps.tenants.models import Tenant


class TenantSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tenant
        fields = [
            "id", "name", "slug", "schema_name", "status", "plan",
            "config", "ai_credits_used", "ai_credits_limit",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "schema_name", "ai_credits_used", "created_at", "updated_at"]


class TenantUpdateSerializer(serializers.ModelSerializer):
    """Deliberately narrower than TenantSerializer: only the fields a
    tenant admin should be able to self-service edit."""

    class Meta:
        model = Tenant
        fields = ["name", "config"]
