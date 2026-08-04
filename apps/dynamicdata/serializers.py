from rest_framework import serializers

from apps.dynamicdata.models import DynamicRecord


class DynamicRecordSerializer(serializers.ModelSerializer):
    """Flattens `data` into the top-level JSON object the frontend expects
    (a "row" with arbitrary AI-defined columns), while keeping id/timestamps
    as real fields.
    """

    class Meta:
        model = DynamicRecord
        fields = ["id", "data", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def to_representation(self, instance):
        return {
            "id": str(instance.id),
            **instance.data,
            "createdAt": instance.created_at.isoformat(),
            "updatedAt": instance.updated_at.isoformat(),
        }

    def validate_data(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("Row data must be a JSON object.")
        return value
