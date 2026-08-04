from rest_framework import serializers

from apps.builder.models import Conversation, GeneratedSchema, GeneratedTable, Message


class MessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Message
        fields = ["id", "role", "content", "metadata", "timestamp"]
        read_only_fields = fields


class GeneratedTableSerializer(serializers.ModelSerializer):
    # The frontend renders a column *count* on the schema preview card;
    # the full column definitions (name/type/nullable/FK) are exposed
    # separately for the Schema Editor page, which needs to edit them.
    columns = serializers.SerializerMethodField()
    column_definitions = serializers.JSONField(source="columns")

    class Meta:
        model = GeneratedTable
        fields = ["id", "name", "columns", "column_definitions", "has_primary_key", "has_indexes"]
        read_only_fields = ["id", "columns", "has_primary_key", "has_indexes"]

    def get_columns(self, obj) -> int:
        return len(obj.columns)


class GeneratedSchemaSerializer(serializers.ModelSerializer):
    tables = GeneratedTableSerializer(many=True, read_only=True)

    class Meta:
        model = GeneratedSchema
        fields = [
            "id", "name", "description", "tables", "relationships", "total_indexes",
            "validation_status", "warnings", "ddl", "api_spec", "status",
            "created_at", "deployed_at",
        ]
        read_only_fields = fields


class GeneratedSchemaListSerializer(serializers.ModelSerializer):
    """Lighter-weight than GeneratedSchemaSerializer — a table *count*
    rather than the full nested table/column payload, for the schema list
    view and dashboard's "recent systems" panel."""

    table_count = serializers.IntegerField(source="tables.count", read_only=True)

    class Meta:
        model = GeneratedSchema
        fields = ["id", "name", "table_count", "relationships", "total_indexes", "status", "created_at", "deployed_at"]
        read_only_fields = fields


class TableUpdateSerializer(serializers.Serializer):
    name = serializers.SlugField(max_length=255, required=False)
    columns = serializers.JSONField(required=False)

    def validate_columns(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError("columns must be a list.")
        return value


class GenerateRequestSerializer(serializers.Serializer):
    prompt = serializers.CharField(max_length=4000, trim_whitespace=True)
    conversation_id = serializers.UUIDField(required=False, allow_null=True)

    def validate_prompt(self, value):
        if not value.strip():
            raise serializers.ValidationError("Prompt cannot be empty.")
        return value
