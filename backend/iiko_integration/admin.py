from django.contrib import admin
from .models import IikoOrganizationConfig, IikoNomenclatureItem, IikoWebhookEvent, IikoSyncRun


@admin.register(IikoOrganizationConfig)
class IikoOrganizationConfigAdmin(admin.ModelAdmin):
    list_display = (
        'cafe',
        'is_enabled',
        'auto_sync_enabled',
        'sync_interval_hours',
        'import_mode',
        'allow_edit_imported',
        'last_sync_at',
        'next_sync_at',
    )
    list_filter = ('is_enabled', 'auto_sync_enabled', 'import_mode', 'allow_edit_imported')
    search_fields = ('cafe__name', 'iiko_organization_id', 'iiko_organization_name')
    readonly_fields = (
        'webhook_token',
        'webhook_registered_at',
        'last_sync_at',
        'next_sync_at',
        'last_webhook_at',
        'created_at',
        'updated_at',
    )


@admin.register(IikoNomenclatureItem)
class IikoNomenclatureItemAdmin(admin.ModelAdmin):
    list_display = ('name', 'product_id', 'cafe', 'price', 'updated_at')
    list_filter = ('cafe',)
    search_fields = ('name', 'product_id')


@admin.register(IikoWebhookEvent)
class IikoWebhookEventAdmin(admin.ModelAdmin):
    list_display = ('id', 'cafe', 'event_type', 'external_reserve_id', 'status', 'received_at', 'processed_at')
    list_filter = ('cafe', 'status', 'event_type')
    search_fields = ('external_reserve_id', 'correlation_id', 'error_message')
    readonly_fields = ('received_at', 'processed_at')


@admin.register(IikoSyncRun)
class IikoSyncRunAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'cafe', 'trigger', 'status', 'found_count',
        'created_count', 'updated_count', 'cancelled_count', 'started_at', 'finished_at',
    )
    list_filter = ('cafe', 'trigger', 'status')
    readonly_fields = ('started_at', 'finished_at')
