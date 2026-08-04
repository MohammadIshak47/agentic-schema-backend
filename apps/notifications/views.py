from rest_framework.generics import RetrieveUpdateAPIView

from apps.notifications.models import NotificationPreference
from apps.notifications.serializers import NotificationPreferenceSerializer


class NotificationPreferenceView(RetrieveUpdateAPIView):
    """GET/PATCH /api/v1/settings/notifications/

    Not tenant-scoped — notification preferences belong to the user
    account, not a specific workspace.
    """

    serializer_class = NotificationPreferenceSerializer

    def get_object(self):
        preference, _ = NotificationPreference.objects.get_or_create(user=self.request.user)
        return preference
