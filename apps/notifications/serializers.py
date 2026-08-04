from rest_framework import serializers

from apps.notifications.models import NotificationPreference


class NotificationPreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationPreference
        fields = [
            "email_schema_generated", "email_deployment_status", "email_billing_alerts",
            "email_product_updates", "inapp_schema_generated", "inapp_deployment_status",
        ]
