import logging
import re
from decimal import Decimal, InvalidOperation

from .models import SystemSettings
from .waba_client import MetaWabaClient, WabaApiError

logger = logging.getLogger(__name__)


BOOKING_PLACEHOLDERS = [
    {'key': 'client_name', 'label': 'Имя клиента', 'sample': 'Алибек Нурланов'},
    {'key': 'client_phone', 'label': 'Телефон клиента', 'sample': '+77081234567'},
    {'key': 'client_email', 'label': 'Email клиента', 'sample': 'client@example.com'},
    {'key': 'cafe_name', 'label': 'Название заведения', 'sample': 'Элегант Ресторан'},
    {'key': 'cafe_phone', 'label': 'Телефон заведения', 'sample': '+77001112233'},
    {'key': 'cafe_instagram', 'label': 'Instagram заведения', 'sample': '@elegant_hall'},
    {'key': 'cafe_address', 'label': 'Адрес заведения', 'sample': 'ул. Абая 10'},
    {'key': 'hall_name', 'label': 'Зал', 'sample': 'Банкетный зал Элегант'},
    {'key': 'table_info', 'label': 'Стол(ы)', 'sample': 'Стол №1'},
    {'key': 'event_name', 'label': 'Название мероприятия', 'sample': 'Юбилей'},
    {'key': 'date', 'label': 'Дата (ДД.ММ.ГГГГ)', 'sample': '20.12.2026'},
    {'key': 'time', 'label': 'Время (ЧЧ:ММ)', 'sample': '18:00'},
    {'key': 'duration_hours', 'label': 'Длительность (ч.)', 'sample': '4'},
    {'key': 'number_of_people', 'label': 'Кол-во гостей', 'sample': '120'},
    {'key': 'price_per_visitor', 'label': 'Цена за гостя', 'sample': '15 000'},
    {'key': 'total_price', 'label': 'Общая сумма (со скидкой)', 'sample': '1 800 000'},
    {'key': 'prepayment', 'label': 'Предоплата', 'sample': '300 000'},
    {'key': 'remaining_payment', 'label': 'Остаток к оплате', 'sample': '1 500 000'},
    {'key': 'confirmation_code', 'label': 'Код подтверждения (4 цифры)', 'sample': '4829'},
    {'key': 'booking_id', 'label': 'Номер заявки (#ID)', 'sample': '105'},
    {'key': 'static', 'label': 'Произвольный текст (вручную)', 'sample': ''},
]

PASSWORD_RESET_PLACEHOLDERS = [
    {'key': 'confirmation_code', 'label': 'Код сброса пароля (6 цифр)', 'sample': '739104'},
    {'key': 'username', 'label': 'Логин пользователя', 'sample': 'manager'},
    {'key': 'user_phone', 'label': 'Телефон пользователя', 'sample': '+77081234567'},
    {'key': 'user_email', 'label': 'Email пользователя', 'sample': 'manager@mevent.kz'},
    {'key': 'cafe_name', 'label': 'Название заведения', 'sample': 'Элегант Ресторан'},
    {'key': 'static', 'label': 'Произвольный текст (вручную)', 'sample': ''},
]


def normalize_phone_for_waba(raw_phone: str | None) -> str:
    digits = re.sub(r'\D+', '', str(raw_phone or ''))
    if not digits:
        return ''
    if len(digits) == 11 and digits.startswith('8'):
        digits = '7' + digits[1:]
    return digits


def _sanitize_meta_param(value: str | None, fallback: str = '—') -> str:
    """
    Meta WhatsApp Cloud API отклоняет пустые параметры, переносы строк, табуляцию
    и более 4 пробелов подряд внутри text-параметров шаблона.
    """
    text = str(value if value is not None else '')
    text = text.replace('\r', ' ').replace('\n', ' ').replace('\t', ' ')
    text = re.sub(r' {2,}', ' ', text).strip()
    if text:
        return text[:1000]
    fb = str(fallback or '').replace('\r', ' ').replace('\n', ' ').replace('\t', ' ')
    fb = re.sub(r' {2,}', ' ', fb).strip()
    return fb[:1000] if fb else '—'


def _format_money(val) -> str:
    if val is None or val == '':
        return ''
    try:
        dec = Decimal(str(val))
    except (InvalidOperation, ValueError, TypeError):
        return str(val)
    int_val = int(dec.quantize(Decimal('1')))
    return f"{int_val:,}".replace(',', ' ')


def build_booking_context(booking, confirmation_code: str) -> dict[str, str]:
    cafe = getattr(booking, 'cafe', None)
    hall = getattr(booking, 'hall', None)
    hall_name = ''
    if hall and getattr(hall, 'name', ''):
        hall_name = hall.name
    elif getattr(booking, 'section_name', ''):
        hall_name = booking.section_name
    elif getattr(booking, 'hall_info', ''):
        hall_name = booking.hall_info

    total_val = (
        booking.total_price_with_discount
        if getattr(booking, 'total_price_with_discount', None) is not None
        else getattr(booking, 'total_price', None)
    )

    date_str = booking.date.strftime('%d.%m.%Y') if getattr(booking, 'date', None) else ''
    time_str = booking.time.strftime('%H:%M') if getattr(booking, 'time', None) else ''

    return {
        'client_name': (getattr(booking, 'client_name', '') or '').strip(),
        'client_phone': (getattr(booking, 'client_phone', '') or '').strip(),
        'client_email': (getattr(booking, 'client_email', '') or '').strip(),
        'cafe_name': (getattr(cafe, 'name', '') or '').strip(),
        'cafe_phone': (getattr(cafe, 'phone_number', '') or '').strip(),
        'cafe_instagram': (getattr(cafe, 'instagram_account', '') or '').strip(),
        'cafe_address': (getattr(cafe, 'address', '') or '').strip(),
        'hall_name': hall_name.strip(),
        'table_info': (getattr(booking, 'table_info', '') or '').strip(),
        'event_name': (getattr(booking, 'event_name', '') or '').strip(),
        'date': date_str,
        'time': time_str,
        'duration_hours': str(getattr(booking, 'duration_hours', '') or ''),
        'number_of_people': str(getattr(booking, 'number_of_people', '') or ''),
        'price_per_visitor': _format_money(getattr(booking, 'price_per_visitor', None)),
        'total_price': _format_money(total_val),
        'prepayment': _format_money(getattr(booking, 'prepayment', None)),
        'remaining_payment': _format_money(getattr(booking, 'remaining_payment', None)),
        'confirmation_code': str(confirmation_code or '').strip(),
        'booking_id': str(getattr(booking, 'id', '') or ''),
    }


def build_password_reset_context(user, confirmation_code: str, phone_number: str = '') -> dict[str, str]:
    cafe = getattr(user, 'cafe', None)
    return {
        'confirmation_code': str(confirmation_code or '').strip(),
        'username': (getattr(user, 'username', '') or '').strip(),
        'user_phone': (phone_number or getattr(user, 'phone_number', '') or '').strip(),
        'user_email': (getattr(user, 'email', '') or '').strip(),
        'cafe_name': (getattr(cafe, 'name', '') or '').strip(),
    }


def build_sample_context(slot: str) -> dict[str, str]:
    items = PASSWORD_RESET_PLACEHOLDERS if slot == 'password_reset' else BOOKING_PLACEHOLDERS
    return {item['key']: item['sample'] for item in items if item['key'] != 'static'}


def _resolve_mapping_entry(entry: dict, context: dict[str, str]) -> str:
    source = str(entry.get('source') or '').strip()
    fallback = entry.get('fallback', '—')
    if source == 'static':
        return _sanitize_meta_param(entry.get('static_value', ''), fallback=fallback)
    raw_value = context.get(source, '')
    return _sanitize_meta_param(raw_value, fallback=fallback)


def build_meta_components(mappings: dict | None, context: dict[str, str]) -> list[dict]:
    """
    Преобразует сохранённый маппинг {'header': [...], 'body': [...], 'buttons': [...]}
    в массив components формата Meta WhatsApp Cloud API.
    """
    mappings = mappings if isinstance(mappings, dict) else {}
    components: list[dict] = []

    header_items = sorted(
        [x for x in (mappings.get('header') or []) if isinstance(x, dict)],
        key=lambda x: int(x.get('index', 0) or 0),
    )
    if header_items:
        components.append({
            'type': 'header',
            'parameters': [
                {'type': 'text', 'text': _resolve_mapping_entry(item, context)}
                for item in header_items
            ],
        })

    body_items = sorted(
        [x for x in (mappings.get('body') or []) if isinstance(x, dict)],
        key=lambda x: int(x.get('index', 0) or 0),
    )
    if body_items:
        components.append({
            'type': 'body',
            'parameters': [
                {'type': 'text', 'text': _resolve_mapping_entry(item, context)}
                for item in body_items
            ],
        })

    button_items = sorted(
        [x for x in (mappings.get('buttons') or []) if isinstance(x, dict)],
        key=lambda x: (int(x.get('index', 0) or 0), int(x.get('param_index', 1) or 1)),
    )
    for btn in button_items:
        sub_type = str(btn.get('sub_type') or 'url').strip().lower()
        btn_index = str(int(btn.get('index', 0) or 0))
        resolved_val = _resolve_mapping_entry(btn, context)
        if sub_type == 'copy_code':
            param = {'type': 'coupon_code', 'coupon_code': resolved_val}
        else:
            sub_type = 'url'
            param = {'type': 'text', 'text': resolved_val}
        components.append({
            'type': 'button',
            'sub_type': sub_type,
            'index': btn_index,
            'parameters': [param],
        })

    return components


def _send_configured_waba_slot(
    cfg: SystemSettings,
    to_phone: str,
    template_name: str,
    language_code: str,
    mappings: dict | None,
    context: dict[str, str],
) -> dict:
    if not cfg.waba_enabled:
        raise WabaApiError('Отправка через Meta WABA выключена в системных настройках.')
    token = cfg.get_waba_access_token()
    if not token:
        raise WabaApiError('Не настроен Meta Access Token в системных настройках.')
    if not cfg.waba_selected_phone_id:
        raise WabaApiError('Не выбран номер телефона отправителя WABA в системных настройках.')
    if not template_name:
        raise WabaApiError('Не выбран шаблон WhatsApp для этого типа уведомления в системных настройках.')

    clean_phone = normalize_phone_for_waba(to_phone)
    if len(clean_phone) < 10:
        raise WabaApiError('Некорректный номер телефона получателя для WhatsApp.')

    components = build_meta_components(mappings, context)
    client = MetaWabaClient(access_token=token, api_version=cfg.waba_api_version or 'v22.0')
    logger.info(
        "Sending Meta WABA template '%s' (%s) to %s (components=%d)",
        template_name,
        language_code,
        clean_phone,
        len(components),
    )
    return client.send_template_message(
        phone_number_id=cfg.waba_selected_phone_id,
        to_phone=clean_phone,
        template_name=template_name,
        language_code=language_code or 'ru',
        components=components,
    )


def send_booking_confirmation_via_waba(booking, confirmation_code: str) -> dict:
    cfg = SystemSettings.get_solo()
    context = build_booking_context(booking, confirmation_code)
    return _send_configured_waba_slot(
        cfg=cfg,
        to_phone=booking.client_phone,
        template_name=cfg.waba_selected_template_name,
        language_code=cfg.waba_selected_template_language,
        mappings=cfg.waba_template_mappings,
        context=context,
    )


def send_password_reset_via_waba(user, phone_number: str, confirmation_code: str) -> dict:
    cfg = SystemSettings.get_solo()
    context = build_password_reset_context(user, confirmation_code, phone_number=phone_number)
    return _send_configured_waba_slot(
        cfg=cfg,
        to_phone=phone_number or getattr(user, 'phone_number', ''),
        template_name=cfg.waba_reset_template_name,
        language_code=cfg.waba_reset_template_language,
        mappings=cfg.waba_reset_template_mappings,
        context=context,
    )


def send_waba_test_template(
    cfg: SystemSettings,
    slot: str,
    to_phone: str,
    template_name: str | None = None,
    language_code: str | None = None,
    mappings: dict | None = None,
    phone_number_id: str | None = None,
) -> dict:
    token = cfg.get_waba_access_token()
    if not token:
        raise WabaApiError('Не настроен Meta Access Token в системных настройках.')

    effective_phone_id = (phone_number_id or cfg.waba_selected_phone_id or '').strip()
    if not effective_phone_id:
        raise WabaApiError('Выберите номер телефона отправителя WABA.')

    if slot == 'password_reset':
        eff_name = (template_name or cfg.waba_reset_template_name or '').strip()
        eff_lang = (language_code or cfg.waba_reset_template_language or 'ru').strip()
        eff_map = mappings if mappings is not None else (cfg.waba_reset_template_mappings or {})
    else:
        eff_name = (template_name or cfg.waba_selected_template_name or '').strip()
        eff_lang = (language_code or cfg.waba_selected_template_language or 'ru').strip()
        eff_map = mappings if mappings is not None else (cfg.waba_template_mappings or {})

    if not eff_name:
        raise WabaApiError('Выберите шаблон сообщения для тестовой отправки.')

    clean_phone = normalize_phone_for_waba(to_phone)
    if len(clean_phone) < 10:
        raise WabaApiError('Укажите корректный номер телефона получателя (например, +77081234567).')

    context = build_sample_context(slot)
    components = build_meta_components(eff_map, context)
    client = MetaWabaClient(access_token=token, api_version=cfg.waba_api_version or 'v22.0')
    return client.send_template_message(
        phone_number_id=effective_phone_id,
        to_phone=clean_phone,
        template_name=eff_name,
        language_code=eff_lang,
        components=components,
    )
