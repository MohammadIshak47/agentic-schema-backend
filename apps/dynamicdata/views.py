from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ViewSet

from apps.builder.models import GeneratedSchema, GeneratedTable
from apps.dynamicdata.models import DynamicRecord
from apps.dynamicdata.pagination import DynamicRecordPagination
from apps.dynamicdata.serializers import DynamicRecordSerializer
from apps.tenants.mixins import TenantScopedMixin

# Fields the client may control on list requests; anything else in the
# querystring is ignored rather than erroring, so the frontend can pass
# extra UI state (e.g. a stale param) without breaking the request.
_ORDERABLE_FIELDS = {"created_at", "-created_at", "updated_at", "-updated_at"}


class DynamicTableViewSet(TenantScopedMixin, ViewSet):
    """
    Generic CRUD for AI-generated tables, addressed by name:

        GET    /api/v1/data/:table_name/
        POST   /api/v1/data/:table_name/
        PATCH  /api/v1/data/:table_name/:id/
        DELETE /api/v1/data/:table_name/:id/

    `table_name` is always resolved against the *tenant's own*
    GeneratedTable registry (see `_get_table`) — never used to build SQL
    identifiers directly, which is what keeps this safe against injection
    despite the table name coming from the URL.
    """

    pagination_class = DynamicRecordPagination

    def list(self, request, table_name=None):
        table = self._get_table(request, table_name)
        queryset = DynamicRecord.objects.filter(tenant=request.tenant, table=table)

        search = request.query_params.get("search", "").strip()
        if search:
            queryset = [r for r in queryset if self._matches_search(r, search)]
        else:
            queryset = list(queryset)

        ordering = request.query_params.get("ordering")
        if ordering in _ORDERABLE_FIELDS:
            field = ordering.lstrip("-")
            queryset.sort(key=lambda r: getattr(r, field), reverse=ordering.startswith("-"))

        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request)
        serializer = DynamicRecordSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def create(self, request, table_name=None):
        table = self._get_table(request, table_name)
        data = self._validated_row_payload(request.data)

        record = DynamicRecord.objects.create(tenant=request.tenant, table=table, data=data)
        return Response(DynamicRecordSerializer(record).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, table_name=None, pk=None):
        table = self._get_table(request, table_name)
        record = get_object_or_404(DynamicRecord, id=pk, tenant=request.tenant, table=table)

        updates = self._validated_row_payload(request.data)
        record.data = {**record.data, **updates}
        record.save(update_fields=["data", "updated_at"])
        return Response(DynamicRecordSerializer(record).data)

    def destroy(self, request, table_name=None, pk=None):
        table = self._get_table(request, table_name)
        record = get_object_or_404(DynamicRecord, id=pk, tenant=request.tenant, table=table)
        record.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @staticmethod
    def _get_table(request, table_name):
        return get_object_or_404(GeneratedTable, name=table_name, schema__tenant=request.tenant)

    @staticmethod
    def _validated_row_payload(payload):
        if not isinstance(payload, dict):
            raise ValidationError("Request body must be a JSON object of column values.")
        # `id`/`createdAt`/`updatedAt` are server-managed; silently drop
        # them if the client echoes a previously-fetched row back to us.
        return {k: v for k, v in payload.items() if k not in {"id", "created_at", "updated_at"}}

    @staticmethod
    def _matches_search(record, search):
        return search.lower() in str(record.data).lower()


class TableRegistryView(TenantScopedMixin, APIView):
    """GET /api/v1/data/ -> every table across the tenant's *deployed*
    schemas, with a live row count. Backs the Data Browser's table
    selector — draft (undeployed) schemas aren't included since there's
    no live API surface for them yet.
    """

    def get(self, request):
        tables = GeneratedTable.objects.filter(
            schema__tenant=request.tenant, schema__status=GeneratedSchema.Status.DEPLOYED
        ).select_related("schema")

        return Response([
            {
                "name": table.name,
                "schemaId": str(table.schema_id),
                "schemaName": table.schema.name,
                "columns": [{"name": c.get("name"), "type": c.get("type")} for c in table.columns],
                "columnCount": len(table.columns),
                "rowCount": table.records.count(),
            }
            for table in tables
        ])
