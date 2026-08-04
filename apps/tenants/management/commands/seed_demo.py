import datetime

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.billing.models import PLAN_PRICING_CENTS, Invoice
from apps.builder.models import Conversation, GeneratedSchema, GeneratedTable
from apps.builder.services import generate_schema_from_prompt
from apps.builder.views import _build_schema_from_blueprint
from apps.dynamicdata.models import DynamicRecord
from apps.notifications.models import NotificationPreference
from apps.tenants.models import Tenant, TenantMembership
from apps.users.models import User


class Command(BaseCommand):
    help = "Seeds a demo tenant, user, deployed schema, sample data, and billing history."

    def add_arguments(self, parser):
        parser.add_argument("--email", default="demo@agenticschema.dev")
        parser.add_argument("--password", default="demo-password-123")

    @transaction.atomic
    def handle(self, *args, **options):
        email = options["email"]
        password = options["password"]

        tenant, _ = Tenant.objects.get_or_create(
            slug="demo",
            defaults={"name": "Demo Workspace", "schema_name": "demo", "plan": Tenant.Plan.PRO,
                      "ai_credits_used": 128, "ai_credits_limit": 10000},
        )

        user, created = User.objects.get_or_create(
            email=email,
            defaults={"full_name": "Demo User", "role": User.Role.ADMIN, "tenant": tenant, "is_staff": True},
        )
        if created:
            user.set_password(password)
            user.save()

        TenantMembership.objects.get_or_create(user=user, tenant=tenant, defaults={"role": TenantMembership.Role.ADMIN})
        NotificationPreference.objects.get_or_create(user=user)

        if not GeneratedSchema.objects.filter(tenant=tenant).exists():
            conversation = Conversation.objects.create(tenant=tenant, user=user)
            blueprint = generate_schema_from_prompt("I need an e-commerce store with products and orders")
            schema = _build_schema_from_blueprint(tenant, conversation, blueprint)
            schema.status = GeneratedSchema.Status.DEPLOYED
            schema.deployed_at = timezone.now()
            schema.save(update_fields=["status", "deployed_at"])

            products_table = GeneratedTable.objects.get(schema=schema, name="products")
            for name, price, stock in [
                ("Margherita Pizza", 1299, 45), ("Pepperoni Pizza", 1499, 32), ("Garlic Bread", 599, 78),
            ]:
                DynamicRecord.objects.create(
                    tenant=tenant, table=products_table,
                    data={"name": name, "price_cents": price, "stock": stock},
                )

        if not Invoice.objects.filter(tenant=tenant).exists():
            today = timezone.now().date()
            for months_ago in (2, 1, 0):
                period = today.replace(day=1) - datetime.timedelta(days=months_ago * 30)
                Invoice.objects.create(
                    tenant=tenant, plan=tenant.plan, amount_cents=PLAN_PRICING_CENTS[tenant.plan],
                    status=Invoice.Status.PAID, period_start=period.replace(day=1),
                    period_end=period.replace(day=28),
                )

        self.stdout.write(self.style.SUCCESS(f"Demo tenant: {tenant.slug} ({tenant.id})"))
        self.stdout.write(self.style.SUCCESS(f"Demo login: {email} / {password}"))
