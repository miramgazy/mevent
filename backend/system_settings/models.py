from django.db import models
from .crypto import decrypt_secret, encrypt_secret, mask_secret


class SystemSettings(models.Model):
    """
    Singleton-таблица системных настроек (pk=1).
    Секретные поля (WABA Permanent Token, SMTP Password) хранятся в БД в зашифрованном виде (Fernet).
    Ключ расшифровки хранится только в переменной окружения SETTINGS_ENCRYPTION_KEY.
    """

    # --- WABA (Meta WhatsApp Business Cloud API) ---
    waba_enabled = models.BooleanField(default=False, verbose_name='WABA включён')
    waba_api_version = models.CharField(max_length=16, default='v22.0', verbose_name='Версия Meta Graph API')
    waba_access_token_encrypted = models.TextField(blank=True, default='', verbose_name='Зашифрованный Meta Access Token')
    waba_account_id = models.CharField(max_length=64, blank=True, default='', verbose_name='WhatsApp Business Account ID (WABA ID)')
    waba_selected_phone_id = models.CharField(max_length=64, blank=True, default='', verbose_name='Выбранный Phone Number ID')
    waba_selected_phone_display = models.CharField(max_length=64, blank=True, default='', verbose_name='Выбранный номер телефона')
    waba_selected_template_name = models.CharField(max_length=128, blank=True, default='', verbose_name='Шаблон по умолчанию')
    waba_selected_template_language = models.CharField(max_length=20, blank=True, default='ru', verbose_name='Язык шаблона')
    waba_phones_cache = models.JSONField(default=list, blank=True, verbose_name='Кэш телефонов WABA')
    waba_templates_cache = models.JSONField(default=list, blank=True, verbose_name='Кэш шаблонов WABA')
    waba_last_synced_at = models.DateTimeField(null=True, blank=True)
    waba_last_error = models.TextField(blank=True, default='')

    # --- Email (SMTP) ---
    email_enabled = models.BooleanField(default=False, verbose_name='Использовать SMTP-настройки из БД')
    email_host = models.CharField(max_length=255, blank=True, default='smtp.gmail.com', verbose_name='SMTP сервер')
    email_port = models.PositiveIntegerField(default=587, verbose_name='SMTP порт')
    email_use_tls = models.BooleanField(default=True, verbose_name='Использовать TLS')
    email_use_ssl = models.BooleanField(default=False, verbose_name='Использовать SSL')
    email_host_user = models.CharField(max_length=255, blank=True, default='', verbose_name='SMTP логин / Email')
    email_host_password_encrypted = models.TextField(blank=True, default='', verbose_name='Зашифрованный SMTP пароль')
    default_from_email = models.CharField(max_length=255, blank=True, default='', verbose_name='Email отправителя (From)')

    # --- iikoCloud API v2 (глобальные реквизиты приложения) ---
    iiko_api_login_encrypted = models.TextField(
        blank=True,
        default='',
        verbose_name='Зашифрованный iiko API Login (apiKey)',
    )
    iiko_app_id = models.CharField(
        max_length=64,
        blank=True,
        default='',
        verbose_name='iiko App ID (appId)',
    )
    iiko_client_secret_encrypted = models.TextField(
        blank=True,
        default='',
        verbose_name='Зашифрованный iiko Client Secret (clientSecret)',
    )

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Системные настройки'
        verbose_name_plural = 'Системные настройки'

    def __str__(self):
        return 'Системные настройки mEvent'

    @classmethod
    def get_solo(cls) -> 'SystemSettings':
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    # --- Helpers for encrypted secrets ---
    def set_waba_access_token(self, raw_token: str):
        self.waba_access_token_encrypted = encrypt_secret((raw_token or '').strip())

    def get_waba_access_token(self) -> str:
        return decrypt_secret(self.waba_access_token_encrypted)

    @property
    def has_waba_access_token(self) -> bool:
        return bool(self.waba_access_token_encrypted)

    def masked_waba_access_token(self) -> str:
        plain = self.get_waba_access_token()
        return mask_secret(plain) if plain else ('••••••••' if self.waba_access_token_encrypted else '')

    def set_email_host_password(self, raw_password: str):
        self.email_host_password_encrypted = encrypt_secret(raw_password or '')

    def get_email_host_password(self) -> str:
        return decrypt_secret(self.email_host_password_encrypted)

    @property
    def has_email_host_password(self) -> bool:
        return bool(self.email_host_password_encrypted)

    def masked_email_host_password(self) -> str:
        plain = self.get_email_host_password()
        return mask_secret(plain) if plain else ('••••••••' if self.email_host_password_encrypted else '')

    def set_iiko_api_login(self, raw_api_key: str):
        self.iiko_api_login_encrypted = encrypt_secret((raw_api_key or '').strip())

    def get_iiko_api_login(self) -> str:
        return decrypt_secret(self.iiko_api_login_encrypted)

    @property
    def has_iiko_api_login(self) -> bool:
        return bool(self.iiko_api_login_encrypted)

    def masked_iiko_api_login(self) -> str:
        plain = self.get_iiko_api_login()
        return mask_secret(plain) if plain else ('••••••••' if self.iiko_api_login_encrypted else '')

    def set_iiko_client_secret(self, raw_secret: str):
        self.iiko_client_secret_encrypted = encrypt_secret((raw_secret or '').strip())

    def get_iiko_client_secret(self) -> str:
        return decrypt_secret(self.iiko_client_secret_encrypted)

    @property
    def has_iiko_client_secret(self) -> bool:
        return bool(self.iiko_client_secret_encrypted)

    def masked_iiko_client_secret(self) -> str:
        plain = self.get_iiko_client_secret()
        return mask_secret(plain) if plain else ('••••••••' if self.iiko_client_secret_encrypted else '')
