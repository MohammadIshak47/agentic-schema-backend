from django.urls import path

from apps.builder.views import (
    DashboardSummaryView,
    DeploySchemaView,
    GenerateSchemaView,
    RegenerateSchemaView,
    SchemaDetailView,
    SchemaListView,
    TableUpdateView,
)

urlpatterns = [
    path("conversations/generate/", GenerateSchemaView.as_view(), name="schema-generate"),
    path("schemas/", SchemaListView.as_view(), name="schema-list"),
    path("schemas/<uuid:schema_id>/", SchemaDetailView.as_view(), name="schema-detail"),
    path("schemas/<uuid:schema_id>/deploy/", DeploySchemaView.as_view(), name="schema-deploy"),
    path("schemas/<uuid:schema_id>/regenerate/", RegenerateSchemaView.as_view(), name="schema-regenerate"),
    path(
        "schemas/<uuid:schema_id>/tables/<uuid:table_id>/",
        TableUpdateView.as_view(),
        name="schema-table-update",
    ),
    path("dashboard/summary/", DashboardSummaryView.as_view(), name="dashboard-summary"),
]
