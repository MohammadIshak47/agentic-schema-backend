"""
Tenant-scoping for DRF views.

Design decision: row-level multi-tenancy (shared tables, `tenant` FK on
every tenant-owned model) instead of schema-per-tenant. For a schema
builder SaaS where tenants are created/deleted frequently and the data
volume per tenant is modest, this is simpler to operate (one set of
migrations, no per-tenant schema management) and is portable across
Postgres and MySQL alike, at the cost of needing careful, consistent
query scoping — which is exactly what this mixin centralizes.

Every view that touches tenant-owned data should mix this in. It runs
tenant resolution *after* DRF's own authentication/permission checks
(via `super().initial()`), so `request.user` is already guaranteed to be
authenticated before we resolve which tenant they're acting as.
"""
from rest_framework.exceptions import PermissionDenied

from apps.tenants.models import TenantMembership


class TenantScopedMixin:
    """Resolves `request.tenant` from the `X-Tenant-ID` header, verifying
    the authenticated user actually has a membership on that tenant.
    Falls back to the user's default `tenant` if no header is sent.
    """

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        request.tenant = self._resolve_tenant(request)

    def _resolve_tenant(self, request):
        header_tenant_id = request.headers.get("X-Tenant-ID")
        user = request.user

        if header_tenant_id:
            membership = (
                TenantMembership.objects.select_related("tenant")
                .filter(user=user, tenant_id=header_tenant_id)
                .first()
            )
            if membership is None:
                raise PermissionDenied("You do not have access to this tenant.")
            return membership.tenant

        if user.tenant_id:
            return user.tenant

        raise PermissionDenied("No tenant context available for this request.")
