from rest_framework import serializers

from apps.billing.models import Invoice


class InvoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Invoice
        fields = ["id", "plan", "amount_cents", "status", "period_start", "period_end", "created_at"]
        read_only_fields = fields


class PlanChangeSerializer(serializers.Serializer):
    plan = serializers.ChoiceField(choices=["free", "starter", "pro", "enterprise"])
