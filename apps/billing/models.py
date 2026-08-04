"""
Billing.

No real payment processor is wired in (no Stripe keys were provided), so
`change_plan` below is a direct plan-tier change rather than a checkout
flow. The seam is deliberately narrow: `PlanChangeView.post()` is the one
place that would call out to Stripe/Paddle/etc. in a real deployment —
swap its body for a Checkout Session creation + webhook handler, and
everything else (Invoice history, usage display, the frontend Billing
tab) keeps working unchanged.
"""
import uuid

from django.db import models

PLAN_PRICING_CENTS = {
    "free": 0,
    "starter": 2900,
    "pro": 9900,
    "enterprise": 49900,
}

PLAN_CREDIT_LIMITS = {
    "free": 100,
    "starter": 1000,
    "pro": 10000,
    "enterprise": 100000,
}


class Invoice(models.Model):
    class Status(models.TextChoices):
        PAID = "paid", "Paid"
        PENDING = "pending", "Pending"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="invoices")
    plan = models.CharField(max_length=20)
    amount_cents = models.PositiveIntegerField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PAID)
    period_start = models.DateField()
    period_end = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-period_start"]

    def __str__(self):
        return f"{self.tenant.slug} — {self.period_start} ({self.status})"
