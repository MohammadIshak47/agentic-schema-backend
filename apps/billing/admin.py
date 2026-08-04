from django.contrib import admin

from apps.billing.models import Invoice


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ("tenant", "plan", "amount_cents", "status", "period_start", "period_end")
    list_filter = ("status", "plan")
