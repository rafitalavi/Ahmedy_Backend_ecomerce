from rest_framework import urlpatterns

from django.urls import path
from .views import NotificationListView, NotificationDetailView ,NotificationSettingsView

urlpatterns = [
    path('settings/', NotificationSettingsView.as_view(), name='notification-settings'),
    path('', NotificationListView.as_view(), name='notification-list'),
    path('<uuid:notification_id>/', NotificationDetailView.as_view(), name='notification-detail'),
]