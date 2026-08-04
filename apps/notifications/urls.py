from django.urls import path

from apps.notifications.views import NotificationPreferenceView

urlpatterns = [
    path("", NotificationPreferenceView.as_view(), name="notification-preferences"),
]
