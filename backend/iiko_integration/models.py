from datetime import datetime, time, timedelta
import secrets
import uuid
from django.db import models
from django.utils import timezone

from system_settings.crypto import decrypt_secret, encrypt_secret, mask_secret


def generate_webhook_secret() -> str:
    return secrets.token_urlsafe(32)


class IikoOrganizationConfig(models.Model):
    IMPORT_MODE_CHOICES = [
        ('banquets_only', 'Только банкеты (с предзаказом)'),
        ('reserves_only', 'Только резервы (без предзаказа)'),
        ('all', 'Все (резервы и банкеты)'),
    ]

    cafe = models.OneToOneField(
        'accounts.Cafe',
        on_delete=models.CASCADE,
        related_name='iiko_config',
    )
    is_enabled = models.BooleanField(default=False, verbose_name='Модуль включён')
    api_base_url = models.URLField(
        max_length=255,
        default='https://api-ru.iiko.services/api/1',
        verbose_name='iiko API Base URL',
    )
    api_login = models.TextField(
        blank=True,
        default='',
        verbose_name='Зашифрованный iiko API Login (apiKey)',
    )
    app_id = models.CharField(
        max_length=64,
        blank=True,
        default='',
        verbose_name='iiko App ID (appId)',
    )
    client_secret_encrypted = models.TextField(
        blank=True,
        default='',
        verbose_name='Зашифрованный iiko Client Secret (clientSecret)',
    )
    iiko_organization_id = models.CharField(
        max_length=64,
        blank=True,
        default='',
        db_index=True,
        verbose_name='ID организации в iikoCloud',
    )
    iiko_organization_name = models.CharField(
        max_length=255,
        blank=True,
        default='',
        verbose_name='Название организации в iikoCloud',
    )
    terminal_group_id = models.CharField(
        max_length=64,
        blank=True,
        default='',
        verbose_name='ID терминальной группы',
    )
    terminal_group_ids = models.JSONField(
        default=list,
        blank=True,
        verbose_name='Выбранные терминальные группы (UUID)',
    )
    terminal_groups_cache = models.JSONField(
        default=list,
        blank=True,
        verbose_name='Кэш терминальных групп',
    )
    restaurant_section_ids = models.JSONField(
        default=list,
        blank=True,
        verbose_name='Выбранные залы (UUID)',
    )
    restaurant_sections_cache = models.JSONField(
        default=list,
        blank=True,
        verbose_name='Кэш залов и столов',
    )
    import_mode = models.CharField(
        max_length=20,
        choices=IMPORT_MODE_CHOICES,
        default='banquets_only',
        verbose_name='Режим импорта',
    )
    import_dishes = models.BooleanField(default=True, verbose_name='Импортировать блюда')
    import_prepayments = models.BooleanField(default=True, verbose_name='Импортировать предоплаты')
    allow_edit_imported = models.BooleanField(
        default=False,
        verbose_name='Разрешить редактирование импортированных заявок',
    )

    # Расписание автовыгрузки по периодам
    auto_sync_enabled = models.BooleanField(default=False, verbose_name='Автовыгрузка по расписанию')
    sync_interval_hours = models.PositiveSmallIntegerField(default=4, verbose_name='Интервал обновления (часов)')
    sync_window_start = models.TimeField(default=time(8, 0), verbose_name='Начало дневного окна')
    sync_window_end = models.TimeField(default=time(22, 0), verbose_name='Конец дневного окна')
    sync_days_ahead = models.PositiveSmallIntegerField(default=90, verbose_name='Период выгрузки вперёд (дней)')
    sync_days_back = models.PositiveSmallIntegerField(default=1, verbose_name='Перепроверка назад (дней)')
    sync_only_mapped_halls = models.BooleanField(
        default=False,
        verbose_name='Импортировать только привязанные залы',
    )
    next_sync_at = models.DateTimeField(null=True, blank=True, verbose_name='Следующая запланированная выгрузка')

    webhook_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    webhook_secret = models.CharField(max_length=64, default=generate_webhook_secret)
    webhook_registered_at = models.DateTimeField(null=True, blank=True)

    last_sync_at = models.DateTimeField(null=True, blank=True)
    last_webhook_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True, default='')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Настройка iikoCloud организации'
        verbose_name_plural = 'Настройки iikoCloud организаций'

    def __str__(self):
        status = 'вкл' if self.is_enabled else 'выкл'
        return f"iikoCloud: {self.cafe.name} ({status})"

    def set_api_login(self, raw_api_key: str):
        self.api_login = encrypt_secret((raw_api_key or '').strip())

    def get_api_login(self) -> str:
        raw = (self.api_login or '').strip()
        if not raw:
            return ''
        if raw.startswith('gAAAA'):
            decrypted = decrypt_secret(raw)
            if decrypted:
                return decrypted
        return raw

    @property
    def has_api_login(self) -> bool:
        return bool(self.api_login)

    def masked_api_login(self) -> str:
        plain = self.get_api_login()
        return mask_secret(plain) if plain else ('••••••••' if self.api_login else '')

    @property
    def has_app_id(self) -> bool:
        return bool((self.app_id or '').strip())

    def masked_app_id(self) -> str:
        plain = (self.app_id or '').strip()
        return mask_secret(plain) if plain else ''

    def set_client_secret(self, raw_secret: str):
        self.client_secret_encrypted = encrypt_secret((raw_secret or '').strip())

    def get_client_secret(self) -> str:
        return decrypt_secret(self.client_secret_encrypted)

    @property
    def has_client_secret(self) -> bool:
        return bool(self.client_secret_encrypted)

    def masked_client_secret(self) -> str:
        plain = self.get_client_secret()
        return mask_secret(plain) if plain else ('••••••••' if self.client_secret_encrypted else '')

    def get_effective_api_login(self) -> str:
        return self.get_api_login()

    def get_effective_app_id(self) -> str:
        return (self.app_id or '').strip()

    def get_effective_client_secret(self) -> str:
        return self.get_client_secret()

    def get_effective_terminal_group_ids(self) -> list[str]:
        ids = [str(x).strip() for x in (self.terminal_group_ids or []) if str(x).strip()]
        if ids:
            return ids
        if self.terminal_group_id and self.terminal_group_id.strip():
            return [self.terminal_group_id.strip()]
        return []

    @property
    def uses_v2_auth(self) -> bool:
        return bool(self.get_effective_app_id() and self.get_effective_client_secret())

    def build_client(self, api_login=None, api_base_url=None, app_id=None, client_secret=None):
        from .client import IikoCloudClient
        effective_api_login = (api_login or '').strip() or self.get_api_login()
        effective_base_url = (api_base_url or '').strip() or self.api_base_url
        effective_app_id = (app_id or '').strip() or self.get_effective_app_id()
        effective_secret = (client_secret or '').strip() or self.get_client_secret()
        return IikoCloudClient(
            api_login=effective_api_login,
            base_url=effective_base_url,
            app_id=effective_app_id,
            client_secret=effective_secret,
        )

    def is_within_sync_window(self, now=None) -> bool:
        current = timezone.localtime(now or timezone.now()).time()
        start = self.sync_window_start or time(8, 0)
        end = self.sync_window_end or time(22, 0)
        if start <= end:
            return start <= current <= end
        # Поддержка ночного окна (например, 22:00 - 06:00)
        return current >= start or current <= end

    def is_due_for_scheduled_sync(self, now=None) -> bool:
        if not self.is_enabled or not self.auto_sync_enabled:
            return False
        if not self.get_effective_api_login() or not self.iiko_organization_id:
            return False

        now_dt = now or timezone.now()
        if not self.is_within_sync_window(now_dt):
            return False

        if self.last_sync_at is None:
            return True

        interval = timedelta(hours=max(1, int(self.sync_interval_hours or 4)))
        # Небольшой допуск 2 минуты, чтобы тик раз в 15 мин не «промахивался»
        return (now_dt - self.last_sync_at) >= (interval - timedelta(minutes=2))

    def compute_next_sync_at(self, reference=None):
        if not self.is_enabled or not self.auto_sync_enabled:
            return None

        tz = timezone.get_current_timezone()
        base = timezone.localtime(reference or self.last_sync_at or timezone.now(), tz)
        interval = timedelta(hours=max(1, int(self.sync_interval_hours or 4)))
        candidate = base + interval if self.last_sync_at else base

        start = self.sync_window_start or time(8, 0)
        end = self.sync_window_end or time(22, 0)

        if start <= end:
            cand_time = candidate.time()
            if cand_time < start:
                candidate = timezone.make_aware(datetime.combine(candidate.date(), start), tz)
            elif cand_time > end:
                next_day = candidate.date() + timedelta(days=1)
                candidate = timezone.make_aware(datetime.combine(next_day, start), tz)
        return candidate


class IikoNomenclatureItem(models.Model):
    cafe = models.ForeignKey(
        'accounts.Cafe',
        on_delete=models.CASCADE,
        related_name='iiko_nomenclature',
    )
    product_id = models.CharField(max_length=64, db_index=True)
    name = models.CharField(max_length=255)
    price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['cafe', 'product_id'],
                name='unique_cafe_iiko_product_id',
            )
        ]
        verbose_name = 'Позиция номенклатуры iiko'
        verbose_name_plural = 'Номенклатура iiko'

    def __str__(self):
        return f"{self.name} ({self.cafe.name})"


class IikoWebhookEvent(models.Model):
    STATUS_CHOICES = [
        ('queued', 'В очереди'),
        ('processed', 'Обработано'),
        ('ignored', 'Пропущено'),
        ('failed', 'Ошибка'),
    ]

    cafe = models.ForeignKey(
        'accounts.Cafe',
        on_delete=models.CASCADE,
        related_name='iiko_webhook_events',
    )
    event_type = models.CharField(max_length=64, blank=True, default='')
    correlation_id = models.CharField(max_length=100, blank=True, default='')
    external_reserve_id = models.CharField(max_length=100, blank=True, default='', db_index=True)
    payload = models.JSONField(default=dict)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='queued', db_index=True)
    error_message = models.TextField(blank=True, default='')
    received_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-received_at']
        verbose_name = 'Событие вебхука iiko'
        verbose_name_plural = 'События вебхуков iiko'

    def __str__(self):
        return f"[{self.status}] {self.event_type or 'event'} ({self.cafe.name})"


class IikoSyncRun(models.Model):
    TRIGGER_CHOICES = [
        ('manual', 'Вручную'),
        ('scheduled', 'По расписанию'),
    ]
    STATUS_CHOICES = [
        ('running', 'Выполняется'),
        ('success', 'Успешно'),
        ('failed', 'Ошибка'),
    ]

    cafe = models.ForeignKey(
        'accounts.Cafe',
        on_delete=models.CASCADE,
        related_name='iiko_sync_runs',
    )
    trigger = models.CharField(max_length=20, choices=TRIGGER_CHOICES, default='manual')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='running')
    date_from = models.CharField(max_length=32, blank=True, default='')
    date_to = models.CharField(max_length=32, blank=True, default='')
    found_count = models.PositiveIntegerField(default=0)
    created_count = models.PositiveIntegerField(default=0)
    updated_count = models.PositiveIntegerField(default=0)
    cancelled_count = models.PositiveIntegerField(default=0)
    ignored_count = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True, default='')
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-started_at']
        verbose_name = 'Запуск синхронизации iiko'
        verbose_name_plural = 'Журнал синхронизаций iiko'

    def __str__(self):
        return f"[{self.status}] {self.cafe.name} ({self.trigger})"
