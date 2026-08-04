from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken

from apps.tenants.models import Tenant, TenantMembership
from apps.tenants.serializers import TenantSerializer, TenantUpdateSerializer


class TenantViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Exposes only the tenants the authenticated user belongs to."""

    serializer_class = TenantSerializer

    def get_queryset(self):
        return Tenant.objects.filter(memberships__user=self.request.user).distinct()

    def get_serializer_class(self):
        if self.action in ("update", "partial_update"):
            return TenantUpdateSerializer
        return TenantSerializer

    @action(detail=True, methods=["post"])
    def switch(self, request, pk=None):
        """Issues a fresh access token and marks `tenant` as the user's
        active workspace. The frontend calls this from a tenant switcher
        for users who belong to more than one tenant."""
        membership = TenantMembership.objects.filter(user=request.user, tenant_id=pk).select_related("tenant").first()
        if membership is None:
            raise PermissionDenied("You do not have access to this tenant.")

        request.user.tenant = membership.tenant
        request.user.save(update_fields=["tenant"])

        access = RefreshToken.for_user(request.user).access_token
        return Response({
            "access": str(access),
            "tenant": TenantSerializer(membership.tenant).data,
        })
