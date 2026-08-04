from rest_framework import serializers

from apps.users.models import User


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "id", "tenant_id", "email", "full_name", "role",
            "is_active", "last_login", "created_at",
        ]
        read_only_fields = fields
