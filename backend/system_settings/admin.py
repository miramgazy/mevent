from django.contrib import admin
from .models import SystemSettings


@admin.register(SystemSettings)
class SystemSettingsAdmin(admin.ModelAdmin):
    list_display = ('id', 'waba_enabled', 'waba_account_id', 'email_enabled', 'email_host', 'updated_at')
    exclude = ('waba_access_token_encrypted', 'email_host_password_encrypted')
