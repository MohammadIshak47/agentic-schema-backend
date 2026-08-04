from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/auth/", include("apps.authentication.urls")),
    path("api/v1/security/", include("apps.authentication.security_urls")),
    path("api/v1/tenants/", include("apps.tenants.urls")),
    path("api/v1/", include("apps.builder.urls")),
    path("api/v1/data/", include("apps.dynamicdata.urls")),
    path("api/v1/billing/", include("apps.billing.urls")),
    path("api/v1/settings/notifications/", include("apps.notifications.urls")),
]
