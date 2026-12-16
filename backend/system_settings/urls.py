from django.urls import path
from .views import (
    EmailTestSendView,
    SystemSettingsView,
    WabaFetchPhonesView,
    WabaFetchTemplatesView,
    WabaSyncAllView,
    WabaTestSendView,
)

urlpatterns = [
    path('', SystemSettingsView.as_view(), name='system-settings'),
    path('waba/sync/', WabaSyncAllView.as_view(), name='waba-sync-all'),
    path('waba/phones/', WabaFetchPhonesView.as_view(), name='waba-fetch-phones'),
    path('waba/templates/', WabaFetchTemplatesView.as_view(), name='waba-fetch-templates'),
    path('waba/test/', WabaTestSendView.as_view(), name='waba-test-send'),
    path('email/test/', EmailTestSendView.as_view(), name='email-test-send'),
]
