from django.db import models
from django.contrib.auth.models import AbstractUser
from django.conf import settings
import uuid
from decimal import Decimal, ROUND_HALF_UP


def generate_organization_id():
    raw = str(uuid.uuid4())
    return f"{raw[:8]}-{raw[9:13]}-{raw[14:17]}"


class User(AbstractUser):
    ROLE_CHOICES = [
        ('client', 'Клиент'),
        ('assistant', 'Ассистент'),
        ('admin', 'Администратор'),
    ]

    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='client')
    phone_number = models.CharField(max_length=20, unique=True, null=True, blank=True)

    cafe = models.ForeignKey('Cafe', on_delete=models.SET_NULL, null=True, blank=True, related_name='staff')

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"


class Cafe(models.Model):
    STATUS_CHOICES = [
        ('active', 'Активно'),
        ('inactive', 'Неактивно'),
    ]
    name = models.CharField(max_length=255)
    address = models.CharField(max_length=500, blank=True, null=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='active')
    public_calendar = models.BooleanField(default=False, verbose_name="Публичный календарь")
    instagram_account = models.CharField(max_length=255, blank=True, null=True, verbose_name="Instagram аккаунт")
    logo_link = models.URLField(max_length=500, blank=True, null=True, verbose_name="Ссылка на логотип")
    phone_number = models.CharField(max_length=20, blank=True, null=True, verbose_name="Телефон")

    organization_id = models.CharField(
        max_length=20,
        unique=True,
        default=generate_organization_id,
    )

    def __str__(self):
        return f"{self.name} ({self.get_status_display()})"

    def get_public_url(self):
        if self.public_calendar:
            from django.utils.text import slugify
            from transliterate import translit
            name_latin = translit(self.name, 'ru', reversed=True)
            slug = slugify(name_latin)
            return f"/calendar/{slug}"
        return None


class CafeHall(models.Model):
    cafe = models.ForeignKey(Cafe, on_delete=models.CASCADE, related_name='halls')
    name = models.CharField(max_length=255, verbose_name="Название зала")
    capacity = models.PositiveIntegerField(null=True, blank=True, verbose_name="Вместимость")
    color = models.CharField(max_length=20, default='#4f46e5', verbose_name="Цвет в календаре")
    is_active = models.BooleanField(default=True, verbose_name="Активен")

    # Привязка к столу/секции в iikoFront (1 стол в iiko = 1 зал в Mevent)
    iiko_section_id = models.CharField(max_length=64, blank=True, default='')
    iiko_table_id = models.CharField(max_length=64, blank=True, default='', db_index=True)
    iiko_table_label = models.CharField(max_length=255, blank=True, default='')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['id']
        verbose_name = 'Зал заведения'
        verbose_name_plural = 'Залы заведений'
        constraints = [
            models.UniqueConstraint(
                fields=['cafe', 'iiko_table_id'],
                condition=models.Q(iiko_table_id__isnull=False) & ~models.Q(iiko_table_id=''),
                name='unique_cafe_iiko_table_hall',
            )
        ]

    def __str__(self):
        return f"{self.name} ({self.cafe.name})"


class BanquetBooking(models.Model):
    SOURCE_CHOICES = [
        ('manual', 'Вручную'),
        ('iiko', 'iikoCloud'),
    ]

    cafe = models.ForeignKey(Cafe, on_delete=models.CASCADE, related_name='bookings')
    hall = models.ForeignKey(
        CafeHall,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='bookings',
        verbose_name="Зал",
    )
    assistant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='bookings',
    )

    source = models.CharField(max_length=20, choices=SOURCE_CHOICES, default='manual', db_index=True)
    external_id = models.CharField(max_length=100, null=True, blank=True, db_index=True)
    external_number = models.CharField(max_length=100, blank=True, default='', verbose_name="Внешний номер (iiko)")
    hall_info = models.CharField(max_length=255, null=True, blank=True, verbose_name="Зал / Столы")
    section_name = models.CharField(max_length=255, blank=True, default='', verbose_name="Зал (секция iiko)")
    table_info = models.CharField(max_length=255, blank=True, default='', verbose_name="Столы")
    table_ids = models.JSONField(default=list, blank=True, verbose_name="ID столов iiko")
    iiko_status = models.CharField(max_length=50, blank=True, default='', verbose_name="Статус в iiko")
    cancel_reason = models.CharField(max_length=255, blank=True, default='', verbose_name="Причина отмены (iiko)")
    guests_coming_time = models.DateTimeField(null=True, blank=True, verbose_name="Время прихода гостей")
    should_remind = models.BooleanField(default=False, verbose_name="Напоминать (iiko)")
    iiko_raw_data = models.JSONField(default=dict, blank=True, verbose_name="Исходные данные iiko")

    client_name = models.CharField(max_length=255)
    client_phone = models.CharField(max_length=20, blank=True, default='')
    client_email = models.EmailField(null=True, blank=True)

    date = models.DateField()
    time = models.TimeField()
    duration_hours = models.PositiveIntegerField(default=2)
    number_of_people = models.PositiveIntegerField(default=1)

    price_per_visitor = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    total_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    prepayment = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0'))
    remaining_payment = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    discount_type = models.CharField(
        max_length=10,
        choices=[('percent', 'Процент'), ('fixed', 'Фиксированная')],
        default='percent',
    )
    discount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0'))
    total_price_with_discount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)

    confirmation_code = models.CharField(max_length=4, null=True, blank=True)

    event_name = models.CharField(max_length=255, null=True, blank=True, verbose_name="Название мероприятия")
    EVENT_STATUS_CHOICES = [
        ('confirmed', 'Подтверждено'),
        ('not_confirmed', 'Не подтверждено'),
        ('cancelled', 'Отменено'),
    ]
    event_status = models.CharField(
        max_length=20,
        choices=EVENT_STATUS_CHOICES,
        default='not_confirmed',
        verbose_name="Статус мероприятия",
    )

    client_comment = models.TextField(null=True, blank=True, verbose_name="Комментарий клиента")

    created_at = models.DateTimeField(auto_now_add=True)
    modified_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['cafe', 'external_id'],
                condition=models.Q(external_id__isnull=False) & ~models.Q(external_id=''),
                name='unique_cafe_external_booking_id',
            )
        ]

    def save(self, *args, **kwargs):
        if self.hall_id and self.hall:
            self.hall_info = self.hall.name
        elif self.section_name and self.table_info and not self.hall_info:
            self.hall_info = f"{self.section_name}: {self.table_info}"[:255]
        elif self.section_name and not self.hall_info:
            self.hall_info = self.section_name[:255]
        elif self.table_info and not self.hall_info:
            self.hall_info = self.table_info[:255]

        prepayment = Decimal(self.prepayment or 0)
        discount = Decimal(self.discount or 0)

        if self.number_of_people and self.price_per_visitor is not None:
            self.total_price = Decimal(self.number_of_people) * Decimal(self.price_per_visitor)
            if self.discount_type == 'percent':
                discount_amount = (self.total_price * discount / Decimal('100')).quantize(
                    Decimal('1'), rounding=ROUND_HALF_UP
                )
            else:
                discount_amount = discount
            self.total_price_with_discount = max(Decimal('0'), self.total_price - discount_amount)
            self.remaining_payment = max(Decimal('0'), self.total_price_with_discount - prepayment)
        elif self.total_price is not None:
            total_price = Decimal(self.total_price)
            if self.total_price_with_discount is None:
                if self.discount_type == 'percent':
                    discount_amount = (total_price * discount / Decimal('100')).quantize(
                        Decimal('1'), rounding=ROUND_HALF_UP
                    )
                else:
                    discount_amount = discount
                self.total_price_with_discount = max(Decimal('0'), total_price - discount_amount)
            self.remaining_payment = max(Decimal('0'), Decimal(self.total_price_with_discount) - prepayment)

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.client_name} — {self.date} {self.time} ({self.cafe.name})"

    def is_editable(self) -> bool:
        if self.source != 'iiko':
            return True
        config = getattr(self.cafe, 'iiko_config', None)
        if config is None:
            return True
        return bool(config.allow_edit_imported)

    def update_prepayment_from_history(self):
        total = self.prepayment_history.aggregate(total=models.Sum('amount'))['total'] or Decimal('0')
        self.prepayment = total
        self.save()


class BookingItem(models.Model):
    booking = models.ForeignKey(BanquetBooking, on_delete=models.CASCADE, related_name='items')
    external_item_id = models.CharField(max_length=100, null=True, blank=True, db_index=True)
    external_product_id = models.CharField(max_length=100, null=True, blank=True)
    name = models.CharField(max_length=255)
    quantity = models.DecimalField(max_digits=10, decimal_places=3, default=Decimal('1'))
    price = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0'))
    total_sum = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0'))
    comment = models.TextField(blank=True, default='')
    modifiers = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f"{self.name} x {self.quantity} ({self.total_sum})"


class PasswordResetAttempt(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='password_reset_attempts')
    phone_number = models.CharField(max_length=20)
    confirmation_code = models.CharField(max_length=6)
    attempts_count = models.IntegerField(default=1)
    is_used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        ordering = ['-created_at']


class PrepaymentHistory(models.Model):
    booking = models.ForeignKey(BanquetBooking, on_delete=models.CASCADE, related_name='prepayment_history')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    assistant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    comment = models.TextField(blank=True, default='')
    external_payment_id = models.CharField(max_length=100, null=True, blank=True, db_index=True)
    payment_type = models.CharField(max_length=100, blank=True, default='')

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['booking', 'external_payment_id'],
                condition=models.Q(external_payment_id__isnull=False) & ~models.Q(external_payment_id=''),
                name='unique_booking_external_payment_id',
            )
        ]

    def __str__(self):
        return f"{self.booking} | +{self.amount} | {self.created_at:%d.%m.%Y %H:%M}"
