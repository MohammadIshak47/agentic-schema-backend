from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.builder.models import Conversation, GeneratedSchema, GeneratedTable, Message
from apps.builder.serializers import (
    GenerateRequestSerializer,
    GeneratedSchemaListSerializer,
    GeneratedSchemaSerializer,
    GeneratedTableSerializer,
    TableUpdateSerializer,
)
from apps.builder.services import generate_schema_from_prompt
from apps.tenants.mixins import TenantScopedMixin


def _build_schema_from_blueprint(tenant, conversation, blueprint):
    """Persists a SchemaBlueprint (see services.py) as a GeneratedSchema +
    its GeneratedTables. Shared by both the initial generate endpoint and
    the regenerate endpoint so the two can never drift apart."""
    with transaction.atomic():
        schema = GeneratedSchema.objects.create(
            tenant=tenant,
            conversation=conversation,
            name=blueprint.name,
            description=blueprint.description,
            relationships=blueprint.relationships,
            total_indexes=sum(1 for t in blueprint.tables for c in t.columns if c.is_primary_key or c.is_foreign_key),
            validation_status=GeneratedSchema.ValidationStatus.VALID,
            ddl=[f"-- {t.name}" for t in blueprint.tables],
            api_spec={"tables": [t.name for t in blueprint.tables]},
        )
        GeneratedTable.objects.bulk_create([
            GeneratedTable(
                schema=schema,
                name=table.name,
                columns=[vars(c) for c in table.columns],
                has_primary_key=table.has_primary_key,
                has_indexes=table.has_indexes,
            )
            for table in blueprint.tables
        ])
    schema.refresh_from_db()
    return schema


class GenerateSchemaView(TenantScopedMixin, APIView):
    """POST /api/v1/conversations/generate/
    { prompt, conversationId? } -> { reply, schema, conversationId }
    """

    def post(self, request):
        serializer = GenerateRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        prompt = serializer.validated_data["prompt"]
        conversation_id = serializer.validated_data.get("conversation_id")

        conversation = self._get_or_create_conversation(request, conversation_id)
        Message.objects.create(conversation=conversation, role=Message.Role.USER, content=prompt)

        blueprint = generate_schema_from_prompt(prompt)
        schema = _build_schema_from_blueprint(request.tenant, conversation, blueprint)

        Message.objects.create(
            conversation=conversation,
            role=Message.Role.SCHEMA_AGENT,
            content=blueprint.reply,
            metadata={"confidence": 0.94},
        )

        return Response({
            "reply": blueprint.reply,
            "schema": GeneratedSchemaSerializer(schema).data,
            "conversationId": str(conversation.id),
        })

    def _get_or_create_conversation(self, request, conversation_id):
        if conversation_id:
            conversation = Conversation.objects.filter(id=conversation_id, tenant=request.tenant).first()
            if conversation is None:
                raise NotFound("Conversation not found.")
            return conversation
        return Conversation.objects.create(tenant=request.tenant, user=request.user)


class DeploySchemaView(TenantScopedMixin, APIView):
    """POST /api/v1/schemas/:id/deploy/ -> { status, apiSpec }"""

    def post(self, request, schema_id):
        schema = GeneratedSchema.objects.filter(id=schema_id, tenant=request.tenant).first()
        if schema is None:
            raise NotFound("Schema not found.")

        schema.status = GeneratedSchema.Status.DEPLOYED
        schema.deployed_at = timezone.now()
        schema.save(update_fields=["status", "deployed_at"])

        return Response(
            {"status": schema.status, "apiSpec": schema.api_spec},
            status=status.HTTP_200_OK,
        )


class RegenerateSchemaView(TenantScopedMixin, APIView):
    """POST /api/v1/schemas/:id/regenerate/ -> a brand-new GeneratedSchema
    built from the same conversation's original prompt.

    Backs the "Regenerate" button on the schema preview card. The old
    schema is left untouched (in case the new attempt is worse) — it's
    simply superseded by whichever one the user goes on to deploy.
    """

    def post(self, request, schema_id):
        schema = GeneratedSchema.objects.filter(id=schema_id, tenant=request.tenant).first()
        if schema is None:
            raise NotFound("Schema not found.")

        first_user_message = (
            Message.objects.filter(conversation=schema.conversation, role=Message.Role.USER)
            .order_by("timestamp")
            .first()
        )
        prompt = first_user_message.content if first_user_message else schema.description

        blueprint = generate_schema_from_prompt(prompt)
        new_schema = _build_schema_from_blueprint(request.tenant, schema.conversation, blueprint)

        return Response({"schema": GeneratedSchemaSerializer(new_schema).data})


class SchemaListView(TenantScopedMixin, ListAPIView):
    """GET /api/v1/schemas/ -> every schema generated for the active
    tenant, most recent first. Backs the Schema Editor's schema picker
    and the dashboard's "recent systems" panel.
    """

    serializer_class = GeneratedSchemaListSerializer

    def get_queryset(self):
        return GeneratedSchema.objects.filter(tenant=self.request.tenant).prefetch_related("tables")


class SchemaDetailView(TenantScopedMixin, APIView):
    """GET /api/v1/schemas/:id/ -> full schema with nested tables/columns."""

    def get(self, request, schema_id):
        schema = GeneratedSchema.objects.filter(id=schema_id, tenant=request.tenant).prefetch_related("tables").first()
        if schema is None:
            raise NotFound("Schema not found.")
        return Response(GeneratedSchemaSerializer(schema).data)


class TableUpdateView(TenantScopedMixin, APIView):
    """PATCH /api/v1/schemas/:schema_id/tables/:table_id/ { name?, columns? }

    Backs the Schema Editor's inline table-rename and column-editing UI.
    """

    def patch(self, request, schema_id, table_id):
        table = GeneratedTable.objects.filter(
            id=table_id, schema_id=schema_id, schema__tenant=request.tenant
        ).first()
        if table is None:
            raise NotFound("Table not found.")

        serializer = TableUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        update_fields = []
        if "name" in serializer.validated_data:
            table.name = serializer.validated_data["name"]
            update_fields.append("name")
        if "columns" in serializer.validated_data:
            table.columns = serializer.validated_data["columns"]
            table.has_primary_key = any(c.get("is_primary_key") for c in table.columns)
            update_fields.extend(["columns", "has_primary_key"])

        if update_fields:
            table.save(update_fields=update_fields)

        return Response(GeneratedTableSerializer(table).data)


class DashboardSummaryView(TenantScopedMixin, APIView):
    """GET /api/v1/dashboard/summary/ -> aggregate stats + recent systems
    for the active tenant. Backs the Dashboard page."""

    def get(self, request):
        schemas = GeneratedSchema.objects.filter(tenant=request.tenant).prefetch_related("tables")
        total_tables = sum(s.tables.count() for s in schemas)

        recent = [
            {
                "id": str(s.id),
                "name": s.name,
                "tables": s.tables.count(),
                "endpoints": s.tables.count() * 4,  # list/create/update/delete per table
                "status": s.status,
                "updatedAt": (s.deployed_at or s.created_at).isoformat(),
            }
            for s in schemas.order_by("-created_at")[:5]
        ]

        return Response({
            "totalSchemas": schemas.count(),
            "totalTables": total_tables,
            "deployedSchemas": schemas.filter(status=GeneratedSchema.Status.DEPLOYED).count(),
            "aiCreditsUsed": request.tenant.ai_credits_used,
            "aiCreditsLimit": request.tenant.ai_credits_limit,
            "recentSystems": recent,
        })
