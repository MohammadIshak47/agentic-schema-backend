from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.billing.models import PLAN_CREDIT_LIMITS, PLAN_PRICING_CENTS, Invoice
from apps.billing.serializers import InvoiceSerializer, PlanChangeSerializer
from apps.tenants.mixins import TenantScopedMixin
from apps.tenants.serializers import TenantSerializer


class BillingOverviewView(TenantScopedMixin, APIView):
    """GET /api/v1/billing/overview/ -> plan, usage, and invoice history."""

    def get(self, request):
        tenant = request.tenant
        invoices = Invoice.objects.filter(tenant=tenant)[:12]
        return Response({
            "tenant": TenantSerializer(tenant).data,
            "planPriceCents": PLAN_PRICING_CENTS.get(tenant.plan, 0),
            "creditsUsagePercent": (
                round(tenant.ai_credits_used / tenant.ai_credits_limit * 100, 1)
                if tenant.ai_credits_limit else 0
            ),
            "invoices": InvoiceSerializer(invoices, many=True).data,
        })


class PlanChangeView(TenantScopedMixin, APIView):
    """POST /api/v1/billing/change-plan/ { plan } -> updated tenant.

    Direct plan-tier change — see the apps/billing/models.py docstring for
    why there's no payment step here.
    """

    def post(self, request):
        serializer = PlanChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_plan = serializer.validated_data["plan"]

        tenant = request.tenant
        tenant.plan = new_plan
        tenant.ai_credits_limit = PLAN_CREDIT_LIMITS[new_plan]
        tenant.save(update_fields=["plan", "ai_credits_limit"])

        today = timezone.now().date()
        Invoice.objects.create(
            tenant=tenant,
            plan=new_plan,
            amount_cents=PLAN_PRICING_CENTS[new_plan],
            status=Invoice.Status.PAID,
            period_start=today,
            period_end=today.replace(day=28) if today.day <= 28 else today,
        )

        return Response({"tenant": TenantSerializer(tenant).data})
