import secrets
import uuid
from django.db import models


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
        default='https://api-ru.iiko.services',
        verbose_name='URL iikoCloud API',
    )
    api_login = models.CharField(
        max_length=255,
        blank=True,
        default='',
        verbose_name='API Login (ключ iikoCloud)',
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

    @property
    def has_api_login(self) -> bool:
        return bool(self.api_login)

    def masked_api_login(self) -> str:
        if not self.api_login:
            return ''
        if len(self.api_login) <= 8:
            return '****'
        return f"{self.api_login[:4]}••••{self.api_login[-4:]}"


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
