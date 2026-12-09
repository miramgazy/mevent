from rest_framework import serializers
from .models import IikoOrganizationConfig, IikoWebhookEvent


class IikoOrganizationConfigSerializer(serializers.ModelSerializer):
    api_login = serializers.CharField(write_only=True, required=False, allow_blank=True)
    has_api_login = serializers.BooleanField(read_only=True)
    masked_api_login = serializers.SerializerMethodField()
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
            'webhook_token',
            'webhook_url',
            'webhook_registered_at',
            'last_sync_at',
            'last_webhook_at',
            'last_error',
        ]

    def get_masked_api_login(self, obj):
        return obj.masked_api_login()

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
        # Не перезаписываем существующий api_login пустой строкой при обычном сохранении формы
        api_login = validated_data.pop('api_login', None)
        if api_login:
            instance.api_login = api_login.strip()

        for attr, value in validated_data.items():
            setattr(instance, attr, value)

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
