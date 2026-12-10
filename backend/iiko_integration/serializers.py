from rest_framework import serializers
from .models import IikoOrganizationConfig, IikoSyncRun, IikoWebhookEvent


class IikoOrganizationConfigSerializer(serializers.ModelSerializer):
    api_login = serializers.CharField(write_only=True, required=False, allow_blank=True)
    has_api_login = serializers.BooleanField(read_only=True)
    masked_api_login = serializers.SerializerMethodField()
    client_secret = serializers.CharField(write_only=True, required=False, allow_blank=True)
    has_client_secret = serializers.BooleanField(read_only=True)
    masked_client_secret = serializers.SerializerMethodField()
    has_global_api_login = serializers.SerializerMethodField()
    has_global_app_credentials = serializers.SerializerMethodField()
    global_app_id = serializers.SerializerMethodField()
    uses_v2_auth = serializers.BooleanField(read_only=True)
    webhook_url = serializers.SerializerMethodField()
    import_mode_choices = serializers.SerializerMethodField()

    class Meta:
        model = IikoOrganizationConfig
        fields = [
            'id',
            'cafe',
            'is_enabled',
            'api_base_url',
            'api_login',
            'has_api_login',
            'masked_api_login',
            'app_id',
            'client_secret',
            'has_client_secret',
            'masked_client_secret',
            'has_global_api_login',
            'has_global_app_credentials',
            'global_app_id',
            'uses_v2_auth',
            'iiko_organization_id',
            'iiko_organization_name',
            'terminal_group_id',
            'restaurant_section_ids',
            'restaurant_sections_cache',
            'import_mode',
            'import_mode_choices',
            'import_dishes',
            'import_prepayments',
            'allow_edit_imported',
            'auto_sync_enabled',
            'sync_interval_hours',
            'sync_window_start',
            'sync_window_end',
            'sync_days_ahead',
            'sync_days_back',
            'sync_only_mapped_halls',
            'next_sync_at',
            'webhook_token',
            'webhook_secret',
            'webhook_url',
            'webhook_registered_at',
            'last_sync_at',
            'last_webhook_at',
            'last_error',
        ]
        read_only_fields = [
            'id',
            'cafe',
            'has_api_login',
            'masked_api_login',
            'has_client_secret',
            'masked_client_secret',
            'has_global_api_login',
            'has_global_app_credentials',
            'global_app_id',
            'uses_v2_auth',
            'webhook_token',
            'webhook_url',
            'webhook_registered_at',
            'last_sync_at',
            'next_sync_at',
            'last_webhook_at',
            'last_error',
        ]

    def get_masked_api_login(self, obj):
        return obj.masked_api_login()

    def get_masked_client_secret(self, obj):
        return obj.masked_client_secret()

    def get_has_global_api_login(self, _obj):
        from system_settings.models import SystemSettings
        return SystemSettings.get_solo().has_iiko_api_login

    def get_has_global_app_credentials(self, _obj):
        from system_settings.models import SystemSettings
        sys_cfg = SystemSettings.get_solo()
        return bool(sys_cfg.iiko_app_id and sys_cfg.has_iiko_client_secret)

    def get_global_app_id(self, _obj):
        from system_settings.models import SystemSettings
        return SystemSettings.get_solo().iiko_app_id or ''

    def get_webhook_url(self, obj):
        request = self.context.get('request')
        path = f"/api/iiko/webhook/{obj.webhook_token}/"
        if request is not None:
            return request.build_absolute_uri(path)
        return path

    def get_import_mode_choices(self, _obj):
        return [
            {'value': value, 'label': label}
            for value, label in IikoOrganizationConfig.IMPORT_MODE_CHOICES
        ]

    def update(self, instance, validated_data):
        api_login = validated_data.pop('api_login', None)
        if api_login:
            instance.api_login = api_login.strip()

        raw_client_secret = validated_data.pop('client_secret', None)
        if raw_client_secret:
            instance.set_client_secret(raw_client_secret)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        instance.next_sync_at = instance.compute_next_sync_at()
        instance.save()
        return instance


class IikoScheduleConfigSerializer(serializers.ModelSerializer):
    """
    Безопасный сериализатор расписания и опций выгрузки для менеджера (админа) заведения.
    НЕ отдаёт и НЕ позволяет менять api_login, api_base_url, webhook_secret и iiko_organization_id.
    """

    class Meta:
        model = IikoOrganizationConfig
        fields = [
            'is_enabled',
            'iiko_organization_name',
            'restaurant_section_ids',
            'restaurant_sections_cache',
            'import_mode',
            'import_dishes',
            'import_prepayments',
            'allow_edit_imported',
            'auto_sync_enabled',
            'sync_interval_hours',
            'sync_window_start',
            'sync_window_end',
            'sync_days_ahead',
            'sync_days_back',
            'sync_only_mapped_halls',
            'last_sync_at',
            'next_sync_at',
            'last_webhook_at',
            'last_error',
        ]
        read_only_fields = [
            'is_enabled',
            'iiko_organization_name',
            'restaurant_sections_cache',
            'last_sync_at',
            'next_sync_at',
            'last_webhook_at',
            'last_error',
        ]

    def validate_sync_interval_hours(self, value):
        if value < 1 or value > 24:
            raise serializers.ValidationError('Интервал должен быть от 1 до 24 часов.')
        return value

    def validate_sync_days_ahead(self, value):
        if value < 1 or value > 365:
            raise serializers.ValidationError('Период выгрузки вперёд должен быть от 1 до 365 дней.')
        return value

    def update(self, instance, validated_data):
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.next_sync_at = instance.compute_next_sync_at()
        instance.save()
        return instance


class IikoEditPolicySerializer(serializers.Serializer):
    allow_edit_imported = serializers.BooleanField()


class IikoWebhookEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = IikoWebhookEvent
        fields = [
            'id',
            'event_type',
            'correlation_id',
            'external_reserve_id',
            'status',
            'error_message',
            'received_at',
            'processed_at',
        ]


class IikoSyncRunSerializer(serializers.ModelSerializer):
    class Meta:
        model = IikoSyncRun
        fields = [
            'id',
            'trigger',
            'status',
            'date_from',
            'date_to',
            'found_count',
            'created_count',
            'updated_count',
            'cancelled_count',
            'ignored_count',
            'error_message',
            'started_at',
            'finished_at',
        ]
