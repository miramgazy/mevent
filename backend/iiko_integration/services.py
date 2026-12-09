import logging
import math
from datetime import datetime
from decimal import Decimal, InvalidOperation
from django.db import transaction
from django.utils import timezone

from accounts.models import BanquetBooking, BookingItem, PrepaymentHistory
from .client import IikoCloudClient
from .models import IikoNomenclatureItem, IikoOrganizationConfig

logger = logging.getLogger(__name__)


def _to_decimal(value, default: Decimal = Decimal('0')) -> Decimal:
    if value is None or value == '':
        return default
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return default


def _parse_iiko_datetime(raw: str | None) -> datetime | None:
    if not raw:
        return None
    text = str(raw).strip()
    if text.endswith('Z'):
        text = text[:-1] + '+00:00'
    for fmt in (
        '%Y-%m-%d %H:%M:%S.%f',
        '%Y-%m-%d %H:%M:%S',
        '%Y-%m-%dT%H:%M:%S.%f',
        '%Y-%m-%dT%H:%M:%S',
    ):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        logger.warning("Unable to parse iiko datetime: %s", raw)
        return None


def _resolve_hall_and_section(config: IikoOrganizationConfig, table_ids: list[str]) -> tuple[str, set[str]]:
    if not table_ids:
        return '', set()

    table_id_set = {str(t) for t in table_ids if t}
    matched_sections: set[str] = set()
    hall_parts: list[str] = []

    for section in config.restaurant_sections_cache or []:
        sec_id = str(section.get('id') or '')
        sec_name = section.get('name') or ''
        matched_tables = []
        for tbl in section.get('tables', []):
            if str(tbl.get('id') or '') in table_id_set:
                matched_sections.add(sec_id)
                t_label = tbl.get('name') or (f"Стол {tbl.get('number')}" if tbl.get('number') is not None else '')
                if t_label:
                    matched_tables.append(t_label)
        if matched_tables:
            if sec_name:
                hall_parts.append(f"{sec_name}: {', '.join(matched_tables)}")
            else:
                hall_parts.append(', '.join(matched_tables))

    return '; '.join(hall_parts)[:255], matched_sections


def _is_banquet_event(reserve_data: dict, order_data: dict | None) -> bool:
    order_data = order_data or {}
    items = order_data.get('items') or []
    payments = order_data.get('payments') or []
    order_sum = _to_decimal(order_data.get('sum'), Decimal('0'))
    is_banquet_flag = bool(reserve_data.get('isBanquet'))
    order_type_name = ((order_data.get('orderType') or {}).get('name') or '').lower()
    event_type = (reserve_data.get('eventType') or '').lower()

    return (
        len(items) > 0
        or len(payments) > 0
        or order_sum > 0
        or is_banquet_flag
        or 'банкет' in order_type_name
        or 'banquet' in order_type_name
        or 'банкет' in event_type
        or 'banquet' in event_type
    )


def _map_status(reserve_data: dict, event_info: dict) -> str:
    if event_info.get('isDeleted') is True or reserve_data.get('isDeleted') is True:
        return 'cancelled'

    raw_status = str(
        reserve_data.get('status')
        or reserve_data.get('reserveState')
        or ''
    ).strip().lower()

    if raw_status in ('cancelled', 'canceled', 'deleted', 'rejected'):
        return 'cancelled'
    if raw_status in ('confirmed', 'started', 'closed', 'committed', 'finished'):
        return 'confirmed'
    return 'not_confirmed'


def _extract_client_info(reserve_data: dict) -> tuple[str, str, str | None]:
    customer = reserve_data.get('customer') or {}
    name_parts = [
        str(customer.get('name') or '').strip(),
        str(customer.get('surname') or '').strip(),
    ]
    client_name = ' '.join(p for p in name_parts if p) or 'Гость iiko'
    client_phone = str(reserve_data.get('phone') or customer.get('phone') or '').strip()[:20]
    client_email = (customer.get('email') or '').strip() or None
    return client_name, client_phone, client_email


def sync_nomenclature_for_cafe(config: IikoOrganizationConfig) -> int:
    if not config.api_login or not config.iiko_organization_id:
        return 0

    client = IikoCloudClient(api_login=config.api_login, base_url=config.api_base_url)
    products = client.get_nomenclature(config.iiko_organization_id)

    count = 0
    with transaction.atomic():
        for prod in products:
            product_id = str(prod.get('id') or '').strip()
            name = str(prod.get('name') or '').strip()
            if not product_id or not name:
                continue

            price = None
            size_prices = prod.get('sizePrices') or []
            if size_prices:
                first_price = (size_prices[0].get('price') or {}).get('currentPrice')
                if first_price is not None:
                    price = _to_decimal(first_price)

            IikoNomenclatureItem.objects.update_or_create(
                cafe=config.cafe,
                product_id=product_id,
                defaults={'name': name[:255], 'price': price},
            )
            count += 1

    return count


def sync_reserve_payload(
    config: IikoOrganizationConfig,
    event_info: dict,
) -> tuple[str, str, BanquetBooking | None]:
    """
    Идемпотентно синхронизирует один объект eventInfo (из вебхука ReserveUpdate или status_by_id)
    в BanquetBooking, BookingItem и PrepaymentHistory.
    Возвращает кортеж (status, message, booking_or_none), где status ∈ {'processed', 'ignored'}.
    """
    if not config.is_enabled:
        return 'ignored', 'Модуль iikoCloud выключен для данного кафе.', None

    reserve_data = event_info.get('reserve') or event_info
    external_id = str(event_info.get('id') or reserve_data.get('id') or '').strip()
    if not external_id:
        return 'ignored', 'В событии отсутствует идентификатор резерва (id).', None

    existing = BanquetBooking.objects.filter(cafe=config.cafe, external_id=external_id).first()

    # Проверка фильтра выбранных залов
    table_ids = reserve_data.get('tableIds') or []
    hall_info, matched_sections = _resolve_hall_and_section(config, table_ids)
    selected_sections = {str(s) for s in (config.restaurant_section_ids or []) if s}
    if selected_sections and matched_sections and not (selected_sections & matched_sections) and existing is None:
        return 'ignored', 'Резерв относится к залу, не выбранному в настройках импорта.', None

    # Проверка режима импорта (банкеты / резервы / все)
    order_data = reserve_data.get('order') if isinstance(reserve_data.get('order'), dict) else None
    is_banquet = _is_banquet_event(reserve_data, order_data)

    if existing is None:
        if config.import_mode == 'banquets_only' and not is_banquet:
            return 'ignored', 'Пропущено: обычный резерв без предзаказа (режим «Только банкеты»).', None
        if config.import_mode == 'reserves_only' and is_banquet:
            return 'ignored', 'Пропущено: банкет с предзаказом (режим «Только резервы»).', None

    start_dt = _parse_iiko_datetime(reserve_data.get('estimatedStartTime'))
    if start_dt is None:
        if existing is None:
            return 'ignored', 'В событии отсутствует корректное estimatedStartTime.', None
        booking_date = existing.date
        booking_time = existing.time
    else:
        booking_date = start_dt.date()
        booking_time = start_dt.time().replace(microsecond=0)

    duration_minutes = reserve_data.get('durationInMinutes') or reserve_data.get('duration') or 120
    try:
        duration_hours = max(1, int(math.ceil(int(duration_minutes) / 60)))
    except (ValueError, TypeError):
        duration_hours = 2

    guests_raw = reserve_data.get('guestsCount')
    if guests_raw is None and order_data:
        guests_raw = (order_data.get('guestsInfo') or order_data.get('guests') or {}).get('count')
    try:
        number_of_people = max(1, int(guests_raw or 1))
    except (ValueError, TypeError):
        number_of_people = 1

    client_name, client_phone, client_email = _extract_client_info(reserve_data)
    event_status = _map_status(reserve_data, event_info)
    event_name = (
        reserve_data.get('eventType')
        or ((order_data or {}).get('orderType') or {}).get('name')
        or ('Банкет (iiko)' if is_banquet else 'Резерв (iiko)')
    )[:255]

    comment_parts = []
    if reserve_data.get('comment'):
        comment_parts.append(str(reserve_data['comment']).strip())
    customer_comment = ((reserve_data.get('customer') or {}).get('comment') or '').strip()
    if customer_comment and customer_comment not in comment_parts:
        comment_parts.append(customer_comment)
    client_comment = '\n'.join(comment_parts) or (existing.client_comment if existing else '')

    # Расчёт сумм по заказу iiko
    order_sum = None
    discount_amount = Decimal('0')
    total_price = existing.total_price if existing else Decimal('0')
    total_price_with_discount = existing.total_price_with_discount if existing else Decimal('0')

    parsed_items = []
    if order_data:
        nomenclature_map = dict(
            IikoNomenclatureItem.objects.filter(cafe=config.cafe).values_list('product_id', 'name')
        )
        items_sum = Decimal('0')
        for raw_item in order_data.get('items') or []:
            deleted_info = raw_item.get('deleted')
            amount = _to_decimal(raw_item.get('amount'), Decimal('0'))
            deleted_amount = _to_decimal((deleted_info or {}).get('amount'), Decimal('0')) if isinstance(deleted_info, dict) else Decimal('0')
            net_amount = amount - deleted_amount
            if net_amount <= 0 or str(raw_item.get('status') or '').lower() == 'deleted':
                continue

            product_obj = raw_item.get('product') if isinstance(raw_item.get('product'), dict) else {}
            product_id = str(raw_item.get('productId') or product_obj.get('id') or '').strip()
            item_name = (
                product_obj.get('name')
                or raw_item.get('name')
                or nomenclature_map.get(product_id)
                or (f"Блюдо ({product_id[:8]})" if product_id else 'Позиция меню')
            )
            price = _to_decimal(raw_item.get('price'), Decimal('0'))
            item_total = _to_decimal(
                raw_item.get('sum') if raw_item.get('sum') is not None else raw_item.get('cost'),
                price * net_amount,
            )
            items_sum += item_total

            modifiers_clean = []
            for mod in raw_item.get('modifiers') or []:
                mod_prod = mod.get('product') if isinstance(mod.get('product'), dict) else {}
                mod_id = str(mod.get('productId') or mod_prod.get('id') or '').strip()
                mod_name = mod_prod.get('name') or mod.get('name') or nomenclature_map.get(mod_id) or mod_id
                if mod_name:
                    modifiers_clean.append({
                        'name': str(mod_name),
                        'amount': float(_to_decimal(mod.get('amount'), Decimal('1'))),
                        'price': float(_to_decimal(mod.get('price'), Decimal('0'))),
                    })

            parsed_items.append({
                'external_item_id': str(raw_item.get('id') or '').strip() or None,
                'external_product_id': product_id or None,
                'name': str(item_name)[:255],
                'quantity': net_amount,
                'price': price,
                'total_sum': item_total,
                'comment': str(raw_item.get('comment') or '').strip(),
                'modifiers': modifiers_clean,
            })

        if order_data.get('sum') is not None:
            order_sum = _to_decimal(order_data.get('sum'), Decimal('0'))
        elif items_sum > 0:
            order_sum = items_sum

        for disc in order_data.get('discounts') or []:
            discount_amount += _to_decimal(disc.get('sum'), Decimal('0'))

        if order_sum is not None:
            if discount_amount > 0:
                total_price = order_sum + discount_amount
                total_price_with_discount = order_sum
            elif items_sum > order_sum:
                total_price = items_sum
                discount_amount = items_sum - order_sum
                total_price_with_discount = order_sum
            else:
                total_price = order_sum
                total_price_with_discount = order_sum

    with transaction.atomic():
        defaults = {
            'source': 'iiko',
            'hall_info': hall_info or (existing.hall_info if existing else ''),
            'client_name': client_name,
            'client_phone': client_phone,
            'client_email': client_email,
            'date': booking_date,
            'time': booking_time,
            'duration_hours': duration_hours,
            'number_of_people': number_of_people,
            'event_name': event_name,
            'event_status': event_status,
            'client_comment': client_comment,
            'total_price': total_price,
            'discount_type': 'fixed',
            'discount': discount_amount,
            'total_price_with_discount': total_price_with_discount,
        }

        booking, _created = BanquetBooking.objects.update_or_create(
            cafe=config.cafe,
            external_id=external_id,
            defaults=defaults,
        )

        # Синхронизация блюд
        if config.import_dishes and order_data is not None:
            booking.items.all().delete()
            if parsed_items:
                BookingItem.objects.bulk_create([
                    BookingItem(booking=booking, **item_data)
                    for item_data in parsed_items
                ])

        # Синхронизация предоплат
        if config.import_prepayments and order_data is not None:
            raw_payments = order_data.get('payments') or []
            active_ext_ids: list[str] = []

            for idx, payment in enumerate(raw_payments):
                pay_sum = _to_decimal(payment.get('sum'), Decimal('0'))
                if pay_sum <= 0:
                    continue
                # Импортируем предоплаты (isPrepay=True) либо все зафиксированные оплаты заказа, если isPrepay не передан
                if payment.get('isPrepay') is False:
                    continue

                pay_type_obj = payment.get('paymentType') if isinstance(payment.get('paymentType'), dict) else {}
                payment_type = str(
                    pay_type_obj.get('name')
                    or payment.get('paymentTypeKind')
                    or pay_type_obj.get('kind')
                    or 'iiko'
                )[:100]
                ext_pay_id = str(payment.get('id') or '').strip() or f"iiko-{external_id}-{idx}-{payment_type}-{pay_sum}"
                active_ext_ids.append(ext_pay_id)

                PrepaymentHistory.objects.update_or_create(
                    booking=booking,
                    external_payment_id=ext_pay_id,
                    defaults={
                        'amount': pay_sum,
                        'payment_type': payment_type,
                        'comment': 'Импортировано из iikoCloud',
                    },
                )

            # Удаляем отменённые в iiko предоплаты, не трогая ручные записи Mevent
            booking.prepayment_history.filter(
                external_payment_id__isnull=False
            ).exclude(external_payment_id='').exclude(
                external_payment_id__in=active_ext_ids
            ).delete()

            if active_ext_ids or booking.prepayment_history.exists():
                booking.update_prepayment_from_history()
            elif order_data.get('processedPaymentsSum') is not None:
                booking.prepayment = _to_decimal(order_data.get('processedPaymentsSum'), Decimal('0'))
                booking.save()

    return 'processed', 'Синхронизация выполнена успешно.', booking


def sync_upcoming_reserves_for_cafe(
    config: IikoOrganizationConfig,
    date_from: str,
    date_to: str,
) -> dict:
    """
    Запрашивает текущие/будущие резервы по выбранным залам (или всем доступным залам)
    через /api/1/reserve/restaurant_sections_workload и дотягивает детали через /api/1/reserve/status_by_id.
    """
    client = IikoCloudClient(api_login=config.api_login, base_url=config.api_base_url)

    section_ids = list(config.restaurant_section_ids or [])
    if not section_ids:
        section_ids = [s.get('id') for s in (config.restaurant_sections_cache or []) if s.get('id')]

    if not section_ids and config.terminal_group_id:
        sections = client.get_available_restaurant_sections([config.terminal_group_id])
        config.restaurant_sections_cache = sections
        config.save(update_fields=['restaurant_sections_cache'])
        section_ids = [s.get('id') for s in sections if s.get('id')]

    if not section_ids:
        return {'found': 0, 'processed': 0, 'ignored': 0, 'nomenclature_count': 0}

    nomenclature_count = sync_nomenclature_for_cafe(config)

    workload = client.get_sections_workload(section_ids, date_from, date_to)
    reserve_ids: list[str] = []
    for item in workload.get('reserves', []) or []:
        rid = item.get('id')
        if rid and rid not in reserve_ids:
            reserve_ids.append(str(rid))

    # Поддержка альтернативной вложенной структуры workload
    for sec_wl in workload.get('restaurantSectionsWorkloads', []) or []:
        for res in sec_wl.get('reserves', []) or []:
            rid = res.get('id')
            if rid and rid not in reserve_ids:
                reserve_ids.append(str(rid))

    processed = 0
    ignored = 0
    if reserve_ids and config.iiko_organization_id:
        # iikoCloud принимает батчи до 100 ID за раз
        for i in range(0, len(reserve_ids), 100):
            chunk = reserve_ids[i:i + 100]
            detailed = client.get_reserves_by_ids(config.iiko_organization_id, chunk)
            for reserve_info in detailed:
                status_str, _msg, _booking = sync_reserve_payload(config, reserve_info)
                if status_str == 'processed':
                    processed += 1
                else:
                    ignored += 1

    config.last_sync_at = timezone.now()
    config.last_error = ''
    config.save(update_fields=['last_sync_at', 'last_error'])

    return {
        'found': len(reserve_ids),
        'processed': processed,
        'ignored': ignored,
        'nomenclature_count': nomenclature_count,
    }
