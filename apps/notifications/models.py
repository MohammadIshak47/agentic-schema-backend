from django.db import models


class NotificationPreference(models.Model):
    """One row per user. Created lazily on first read (see the view) so we
    don't need a signal or a migration data-fixture for existing users."""

    user = models.OneToOneField("users.User", on_delete=models.CASCADE, related_name="notification_preference")

    email_schema_generated = models.BooleanField(default=True)
    email_deployment_status = models.BooleanField(default=True)
    email_billing_alerts = models.BooleanField(default=True)
    email_product_updates = models.BooleanField(default=False)
    inapp_schema_generated = models.BooleanField(default=True)
    inapp_deployment_status = models.BooleanField(default=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Notification prefs for {self.user.email}"
