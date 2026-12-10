from rest_framework import serializers
from .models import SystemSettings


class SystemSettingsSerializer(serializers.ModelSerializer):
    waba_access_token = serializers.CharField(write_only=True, required=False, allow_blank=True)
    has_waba_access_token = serializers.BooleanField(read_only=True)
    masked_waba_access_token = serializers.SerializerMethodField()

    email_host_password = serializers.CharField(write_only=True, required=False, allow_blank=True)
    has_email_host_password = serializers.BooleanField(read_only=True)
    masked_email_host_password = serializers.SerializerMethodField()

    iiko_api_login = serializers.CharField(write_only=True, required=False, allow_blank=True)
    has_iiko_api_login = serializers.BooleanField(read_only=True)
    masked_iiko_api_login = serializers.SerializerMethodField()

    iiko_client_secret = serializers.CharField(write_only=True, required=False, allow_blank=True)
    has_iiko_client_secret = serializers.BooleanField(read_only=True)
    masked_iiko_client_secret = serializers.SerializerMethodField()

    class Meta:
        model = SystemSettings
        fields = [
            # WABA
            'waba_enabled',
            'waba_api_version',
            'waba_access_token',
            'has_waba_access_token',
            'masked_waba_access_token',
            'waba_account_id',
            'waba_selected_phone_id',
            'waba_selected_phone_display',
            'waba_selected_template_name',
            'waba_selected_template_language',
            'waba_phones_cache',
            'waba_templates_cache',
            'waba_last_synced_at',
            'waba_last_error',
            # Email
            'email_enabled',
            'email_host',
            'email_port',
            'email_use_tls',
            'email_use_ssl',
            'email_host_user',
            'email_host_password',
            'has_email_host_password',
            'masked_email_host_password',
            'default_from_email',
            # iikoCloud v2 app credentials
            'iiko_api_login',
            'has_iiko_api_login',
            'masked_iiko_api_login',
            'iiko_app_id',
            'iiko_client_secret',
            'has_iiko_client_secret',
            'masked_iiko_client_secret',
            'updated_at',
        ]
        read_only_fields = [
            'has_waba_access_token',
            'masked_waba_access_token',
            'has_email_host_password',
            'masked_email_host_password',
            'has_iiko_api_login',
            'masked_iiko_api_login',
            'has_iiko_client_secret',
            'masked_iiko_client_secret',
            'waba_phones_cache',
            'waba_templates_cache',
            'waba_last_synced_at',
            'waba_last_error',
            'updated_at',
        ]

    def get_masked_waba_access_token(self, obj):
        return obj.masked_waba_access_token()

    def get_masked_email_host_password(self, obj):
        return obj.masked_email_host_password()

    def get_masked_iiko_api_login(self, obj):
        return obj.masked_iiko_api_login()

    def get_masked_iiko_client_secret(self, obj):
        return obj.masked_iiko_client_secret()

    def validate(self, attrs):
        use_tls = attrs.get('email_use_tls', getattr(self.instance, 'email_use_tls', True))
        use_ssl = attrs.get('email_use_ssl', getattr(self.instance, 'email_use_ssl', False))
        if use_tls and use_ssl:
            raise serializers.ValidationError('TLS и SSL не могут быть включены одновременно.')
        return attrs

    def update(self, instance, validated_data):
        raw_waba_token = validated_data.pop('waba_access_token', None)
        raw_email_password = validated_data.pop('email_host_password', None)
        raw_iiko_api_login = validated_data.pop('iiko_api_login', None)
        raw_iiko_client_secret = validated_data.pop('iiko_client_secret', None)

        if raw_waba_token:
            instance.set_waba_access_token(raw_waba_token)
        if raw_email_password:
            instance.set_email_host_password(raw_email_password)
        if raw_iiko_api_login:
            instance.set_iiko_api_login(raw_iiko_api_login)
        if raw_iiko_client_secret:
            instance.set_iiko_client_secret(raw_iiko_client_secret)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        instance.save()
        return instance
