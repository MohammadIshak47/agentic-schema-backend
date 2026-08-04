from django.urls import path

from apps.billing.views import BillingOverviewView, PlanChangeView

urlpatterns = [
    path("overview/", BillingOverviewView.as_view(), name="billing-overview"),
    path("change-plan/", PlanChangeView.as_view(), name="billing-change-plan"),
]
