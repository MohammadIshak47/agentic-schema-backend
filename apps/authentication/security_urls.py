from django.urls import path

from apps.authentication.views import ChangePasswordView, SessionListView, SessionRevokeView

urlpatterns = [
    path("change-password/", ChangePasswordView.as_view(), name="security-change-password"),
    path("sessions/", SessionListView.as_view(), name="security-sessions"),
    path("sessions/<str:jti>/", SessionRevokeView.as_view(), name="security-session-revoke"),
]
