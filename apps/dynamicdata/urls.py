from django.urls import path

from apps.dynamicdata.views import DynamicTableViewSet, TableRegistryView

urlpatterns = [
    path("", TableRegistryView.as_view(), name="dynamic-table-registry"),
    path(
        "<str:table_name>/",
        DynamicTableViewSet.as_view({"get": "list", "post": "create"}),
        name="dynamic-table-list",
    ),
    path(
        "<str:table_name>/<uuid:pk>/",
        DynamicTableViewSet.as_view({"patch": "partial_update", "delete": "destroy"}),
        name="dynamic-table-detail",
    ),
]
