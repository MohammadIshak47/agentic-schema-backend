from django.contrib import admin

from apps.tenants.models import Tenant, TenantMembership


@admin.register(Tenant)
class TenantAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "status", "plan", "ai_credits_used", "ai_credits_limit", "created_at")
    list_filter = ("status", "plan")
    search_fields = ("name", "slug")


@admin.register(TenantMembership)
class TenantMembershipAdmin(admin.ModelAdmin):
    list_display = ("user", "tenant", "role", "created_at")
    list_filter = ("role",)
