from django.urls import path
from .views import (
    IikoBookingCheckStatusView,
    IikoBookingPushOptionsView,
    IikoBookingPushView,
    IikoCafeConfigView,
    IikoCafeScheduleView,
    IikoDiscoverView,
    IikoEditPolicyView,
    IikoManualSyncView,
    IikoModuleStatusView,
    IikoRefreshSectionsView,
    IikoRegisterWebhookView,
    IikoSyncRunsListView,
    IikoWebhookEventsListView,
    IikoWebhookReceiverView,
)

urlpatterns = [
    path('status/', IikoModuleStatusView.as_view(), name='iiko-module-status'),
    path('cafes/<int:cafe_id>/config/', IikoCafeConfigView.as_view(), name='iiko-cafe-config'),
    path('cafes/<int:cafe_id>/schedule/', IikoCafeScheduleView.as_view(), name='iiko-cafe-schedule'),
    path('cafes/<int:cafe_id>/discover/', IikoDiscoverView.as_view(), name='iiko-cafe-discover'),
    path('cafes/<int:cafe_id>/refresh-sections/', IikoRefreshSectionsView.as_view(), name='iiko-refresh-sections'),
    path('cafes/<int:cafe_id>/register-webhook/', IikoRegisterWebhookView.as_view(), name='iiko-register-webhook'),
    path('cafes/<int:cafe_id>/sync/', IikoManualSyncView.as_view(), name='iiko-manual-sync'),
    path('cafes/<int:cafe_id>/sync-runs/', IikoSyncRunsListView.as_view(), name='iiko-sync-runs'),
    path('cafes/<int:cafe_id>/events/', IikoWebhookEventsListView.as_view(), name='iiko-webhook-events'),
    path('cafes/<int:cafe_id>/edit-policy/', IikoEditPolicyView.as_view(), name='iiko-edit-policy'),
    path('bookings/<int:booking_id>/push-options/', IikoBookingPushOptionsView.as_view(), name='iiko-booking-push-options'),
    path('bookings/<int:booking_id>/push/', IikoBookingPushView.as_view(), name='iiko-booking-push'),
    path('bookings/<int:booking_id>/check-status/', IikoBookingCheckStatusView.as_view(), name='iiko-booking-check-status'),
    path('webhook/<uuid:webhook_token>/', IikoWebhookReceiverView.as_view(), name='iiko-webhook-receiver'),
]
