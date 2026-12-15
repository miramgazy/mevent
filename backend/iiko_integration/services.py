import logging
import math
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from django.db import transaction
from django.utils import timezone

from accounts.models import BanquetBooking, BookingItem, CafeHall, PrepaymentHistory
from .client import IikoApiError, IikoCloudClient
from .models import IikoNomenclatureItem, IikoOrganizationConfig, IikoSyncRun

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


def _resolve_hall_and_section(
    config: IikoOrganizationConfig,
    table_ids: list[str],
    explicit_section_id: str = '',
) -> tuple[str, str, str, set[str]]:
    table_id_set = {str(t).strip().lower() for t in (table_ids or []) if str(t or '').strip()}
    explicit_sec_lower = str(explicit_section_id or '').strip().lower()
    matched_sections: set[str] = set()
    if explicit_section_id:
        matched_sections.add(str(explicit_section_id).strip())

    hall_parts: list[str] = []
    section_names: list[str] = []
    table_labels: list[str] = []

    for section in config.restaurant_sections_cache or []:
        sec_id = str(section.get('id') or '').strip()
        sec_name = (section.get('name') or '').strip()
        matched_tables = []
        for tbl in section.get('tables', []) or []:
            tbl_id = str(tbl.get('id') or '').strip().lower()
            tbl_pos_id = str(tbl.get('posId') or '').strip().lower()
            if (tbl_id and tbl_id in table_id_set) or (tbl_pos_id and tbl_pos_id in table_id_set):
                if sec_id:
                    matched_sections.add(sec_id)
                num = tbl.get('number')
                raw_name = (tbl.get('name') or '').strip()
                if raw_name and num is not None and str(num) not in raw_name:
                    t_label = f"{raw_name} (№{num})"
                elif raw_name:
                    t_label = raw_name
                elif num is not None:
                    t_label = f"Стол №{num}"
                else:
                    t_label = ''
                if t_label:
                    matched_tables.append(t_label)
                    if t_label not in table_labels:
                        table_labels.append(t_label)
        if matched_tables:
            if sec_name and sec_name not in section_names:
                section_names.append(sec_name)
            if sec_name:
                hall_parts.append(f"{sec_name}: {', '.join(matched_tables)}")
            else:
                hall_parts.append(', '.join(matched_tables))
        elif explicit_sec_lower and sec_id.lower() == explicit_sec_lower and sec_name:
            if sec_name not in section_names:
                section_names.append(sec_name)
            hall_parts.append(sec_name)

    return (
        '; '.join(hall_parts)[:255],
        ', '.join(section_names)[:255],
        ', '.join(table_labels)[:255],
        matched_sections,
    )


def _resolve_mapped_hall(
    config: IikoOrganizationConfig,
    table_ids: list[str],
    matched_sections: set[str],
) -> CafeHall | None:
    clean_table_ids = {str(t).strip().lower() for t in (table_ids or []) if str(t or '').strip()}
    clean_sections = {str(s).strip().lower() for s in (matched_sections or set()) if str(s or '').strip()}
    active_halls = list(CafeHall.objects.filter(cafe=config.cafe, is_active=True))

    if clean_table_ids:
        for hall in active_halls:
            if hall.iiko_table_id and hall.iiko_table_id.strip().lower() in clean_table_ids:
                return hall

    if clean_sections:
        for hall in active_halls:
            if (
                hall.iiko_section_id
                and hall.iiko_section_id.strip().lower() in clean_sections
                and not (hall.iiko_table_id or '').strip()
            ):
                return hall

    return None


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
    if not config.get_effective_api_login() or not config.iiko_organization_id:
        return 0

    client = config.build_client()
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
    в BanquetBooking, BookingItem и PrepaymentHistory с учётом маппинга залов CafeHall.
    Возвращает кортеж (status, message, booking_or_none), где status ∈ {'processed', 'ignored'}.
    """
    if not config.is_enabled:
        return 'ignored', 'Модуль iikoCloud выключен для данного кафе.', None

    reserve_data = event_info.get('reserve') or event_info
    external_id = str(event_info.get('id') or reserve_data.get('id') or '').strip()
    if not external_id:
        return 'ignored', 'В событии отсутствует идентификатор резерва (id).', None

    existing = BanquetBooking.objects.filter(cafe=config.cafe, external_id=external_id).first()

    # Определение зала: сначала по привязке CafeHall (1 стол iiko -> зал Mevent), затем fallback из кэша секций
    table_ids = [str(t) for t in (reserve_data.get('tableIds') or []) if t]
    explicit_section_id = str(
        reserve_data.get('restaurantSectionId')
        or reserve_data.get('sectionId')
        or ''
    ).strip()
    fallback_hall_info, resolved_section_name, resolved_table_info, matched_sections = _resolve_hall_and_section(
        config,
        table_ids,
        explicit_section_id=explicit_section_id,
    )
    mapped_hall = _resolve_mapped_hall(config, table_ids, matched_sections)

    # Не игнорируем резерв, если конкретные столы не указаны в резерве ИЛИ в настройках заведения не привязан ни один стол iiko
    has_configured_table_mappings = CafeHall.objects.filter(
        cafe=config.cafe,
        is_active=True,
    ).exclude(iiko_table_id='').exists()

    if (
        config.sync_only_mapped_halls
        and has_configured_table_mappings
        and table_ids
        and mapped_hall is None
        and existing is None
    ):
        return 'ignored', 'Пропущено: стол iiko не привязан к залу в настройках организации.', None

    selected_terminals = {
        str(t).strip().lower()
        for t in config.get_effective_terminal_group_ids()
        if str(t or '').strip()
    }
    event_terminal_id = str(
        event_info.get('terminalGroupId')
        or reserve_data.get('terminalGroupId')
        or ''
    ).strip().lower()
    selected_sections = {
        str(s).strip().lower()
        for s in (config.restaurant_section_ids or [])
        if str(s or '').strip()
    }
    matched_sections_lower = {
        str(s).strip().lower()
        for s in (matched_sections or set())
        if str(s or '').strip()
    }
    cached_sections = config.restaurant_sections_cache or []

    if mapped_hall is None and existing is None:
        # 1. Фильтр по выбранным терминальным группам
        if selected_terminals:
            if event_terminal_id and event_terminal_id not in selected_terminals:
                return (
                    'ignored',
                    'Пропущено: резерв относится к терминальной группе, не выбранной в настройках импорта.',
                    None,
                )
            matched_terminal_ids = {
                str(s.get('terminalGroupId') or '').strip().lower()
                for s in cached_sections
                if str(s.get('id') or '').strip().lower() in matched_sections_lower
                and str(s.get('terminalGroupId') or '').strip()
            }
            if matched_terminal_ids and not (selected_terminals & matched_terminal_ids):
                return (
                    'ignored',
                    'Пропущено: резерв относится к терминальной группе, не выбранной в настройках импорта.',
                    None,
                )

        # 2. Фильтр по выбранным залам (секциям)
        if selected_sections:
            if matched_sections_lower and not (selected_sections & matched_sections_lower):
                return (
                    'ignored',
                    'Пропущено: резерв относится к залу, не выбранному в настройках импорта.',
                    None,
                )
            if not matched_sections_lower and table_ids:
                has_cached_tables_for_selected_sections = any(
                    bool(s.get('tables'))
                    for s in cached_sections
                    if str(s.get('id') or '').strip().lower() in selected_sections
                )
                if has_cached_tables_for_selected_sections:
                    return (
                        'ignored',
                        'Пропущено: столы резерва не принадлежат ни одному из выбранных залов iiko.',
                        None,
                    )
        elif selected_terminals and not matched_sections_lower and table_ids:
            has_cached_tables_for_selected_terminals = any(
                bool(s.get('tables'))
                for s in cached_sections
                if not str(s.get('terminalGroupId') or '').strip()
                or str(s.get('terminalGroupId') or '').strip().lower() in selected_terminals
            )
            if has_cached_tables_for_selected_terminals:
                return (
                    'ignored',
                    'Пропущено: столы резерва не принадлежат выбранным терминальным группам iiko.',
                    None,
                )

    # Логируем несовпадение tableIds только для резервов, которые реально прошли фильтры импорта
    if table_ids and not resolved_table_info and not resolved_section_name:
        sample_cached = []
        total_cached_tables = 0
        for s in cached_sections:
            tlist = s.get('tables', []) or []
            total_cached_tables += len(tlist)
            for t in tlist[:2]:
                if len(sample_cached) < 4:
                    sample_cached.append({'id': t.get('id'), 'posId': t.get('posId'), 'name': t.get('name')})
        logger.warning(
            "iiko tableIds %s did not match any cached table for cafe=%s (cache: sections=%d, tables=%d, sample=%s)",
            table_ids,
            config.cafe_id,
            len(cached_sections),
            total_cached_tables,
            sample_cached,
        )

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

    resolved_hall = mapped_hall or (existing.hall if existing else None)
    resolved_hall_info = (
        resolved_hall.name if resolved_hall else (fallback_hall_info or (existing.hall_info if existing else ''))
    )
    final_section_name = resolved_section_name or (existing.section_name if existing else '')
    final_table_info = resolved_table_info or (existing.table_info if existing else '')

    raw_iiko_status = str(
        reserve_data.get('status')
        or reserve_data.get('reserveState')
        or (existing.iiko_status if existing else '')
    ).strip()[:50]
    raw_cancel_reason = str(
        reserve_data.get('cancelReason')
        or (existing.cancel_reason if existing else '')
    ).strip()[:255]
    raw_external_number = str(
        event_info.get('externalNumber')
        or reserve_data.get('externalNumber')
        or ((order_data or {}).get('number') if order_data else '')
        or (existing.external_number if existing else '')
    ).strip()[:100]

    guests_coming_dt = _parse_iiko_datetime(reserve_data.get('guestsComingTime'))
    if guests_coming_dt is not None and timezone.is_naive(guests_coming_dt):
        guests_coming_dt = timezone.make_aware(guests_coming_dt, timezone.get_current_timezone())
    elif guests_coming_dt is None and existing is not None:
        guests_coming_dt = existing.guests_coming_time

    should_remind = (
        bool(reserve_data.get('shouldRemind'))
        if 'shouldRemind' in reserve_data
        else (existing.should_remind if existing else False)
    )

    with transaction.atomic():
        defaults = {
            'source': 'iiko',
            'external_number': raw_external_number,
            'hall': resolved_hall,
            'hall_info': resolved_hall_info,
            'section_name': final_section_name,
            'table_info': final_table_info,
            'table_ids': table_ids if table_ids else (existing.table_ids if existing else []),
            'iiko_status': raw_iiko_status,
            'cancel_reason': raw_cancel_reason,
            'guests_coming_time': guests_coming_dt,
            'should_remind': should_remind,
            'iiko_raw_data': event_info if isinstance(event_info, dict) else {},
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


def _extract_reserve_ids_from_workload(workload: dict) -> list[str]:
    reserve_ids: list[str] = []

    def _add_obj(obj):
        if isinstance(obj, str) and obj.strip():
            rid = obj.strip()
        elif isinstance(obj, dict):
            nested = obj.get('reserve') if isinstance(obj.get('reserve'), dict) else {}
            rid = (
                obj.get('id')
                or obj.get('reserveId')
                or obj.get('banquetId')
                or obj.get('orderId')
                or nested.get('id')
                or nested.get('reserveId')
            )
            rid = str(rid).strip() if rid else ''
        else:
            rid = ''
        if rid and rid not in reserve_ids:
            reserve_ids.append(rid)

    for item in workload.get('reserves', []) or []:
        _add_obj(item)

    for sec_wl in workload.get('restaurantSectionsWorkloads', []) or []:
        if not isinstance(sec_wl, dict):
            continue
        for res in sec_wl.get('reserves', []) or []:
            _add_obj(res)

    for sec_wl in workload.get('sectionsWorkload', []) or []:
        if not isinstance(sec_wl, dict):
            continue
        for res in sec_wl.get('reserves', []) or []:
            _add_obj(res)
        for tbl_wl in sec_wl.get('tablesWorkload', []) or []:
            if not isinstance(tbl_wl, dict):
                continue
            for res in tbl_wl.get('reserves', []) or []:
                _add_obj(res)

    return reserve_ids


def _split_date_range(date_from: str, date_to: str, max_days: int = 30) -> list[tuple[str, str]]:
    start_dt = _parse_iiko_datetime(date_from)
    end_dt = _parse_iiko_datetime(date_to)
    if not start_dt or not end_dt or end_dt <= start_dt:
        return [(date_from, date_to)]
    if (end_dt - start_dt).days <= max_days:
        return [(date_from, date_to)]

    chunks: list[tuple[str, str]] = []
    cursor = start_dt
    while cursor <= end_dt:
        chunk_end = min(cursor + timedelta(days=max_days) - timedelta(seconds=1), end_dt)
        chunks.append((
            cursor.strftime('%Y-%m-%d %H:%M:%S.000'),
            chunk_end.strftime('%Y-%m-%d %H:%M:%S.000'),
        ))
        cursor = chunk_end + timedelta(seconds=1)
    return chunks


def sync_upcoming_reserves_for_cafe(
    config: IikoOrganizationConfig,
    date_from: str,
    date_to: str,
    trigger: str = 'manual',
) -> dict:
    """
    Выгружает предстоящие банкеты/резервы по расписанию или вручную:
    1) Обновляет номенклатуру блюд (best-effort, не блокирует выгрузку банкетов при отсутствии прав)
    2) Запрашивает загрузку секций (/api/1/reserve/restaurant_sections_workload)
    3) Дотягивает детали через /api/1/reserve/status_by_id
    4) Перепроверяет через status_by_id ранее импортированные активные iiko-брони
       в этом периоде, чтобы автоматически перевести удалённые/отменённые в cancelled.
    """
    sync_run = IikoSyncRun.objects.create(
        cafe=config.cafe,
        trigger=trigger,
        status='running',
        date_from=date_from,
        date_to=date_to,
    )
    logger.info(
        "iiko sync started for cafe=%s trigger=%s range=[%s .. %s]",
        config.cafe_id,
        trigger,
        date_from,
        date_to,
    )

    try:
        client = config.build_client()

        # Актуализируем справочник залов и столов (включая posId), чтобы tableIds всегда резолвились в названия залов и столов
        try:
            tg_ids = config.get_effective_terminal_group_ids()
            if not tg_ids and config.iiko_organization_id:
                terminal_groups = client.get_terminal_groups([config.iiko_organization_id])
                config.terminal_groups_cache = terminal_groups
                tg_ids = [tg['id'] for tg in terminal_groups if tg.get('id')]
                config.save(update_fields=['terminal_groups_cache'])
            if tg_ids:
                fresh_sections = client.get_available_restaurant_sections(tg_ids)
                if fresh_sections:
                    config.restaurant_sections_cache = fresh_sections
                    config.save(update_fields=['restaurant_sections_cache'])
        except IikoApiError as sec_exc:
            logger.warning(
                "iiko sections cache refresh skipped during sync for cafe=%s: %s",
                config.cafe_id,
                sec_exc,
            )

        section_ids = list(config.restaurant_section_ids or [])
        # Добавляем секции, привязанные в CafeHall
        mapped_section_ids = list(
            CafeHall.objects.filter(cafe=config.cafe, is_active=True)
            .exclude(iiko_section_id='')
            .values_list('iiko_section_id', flat=True)
            .distinct()
        )
        for sid in mapped_section_ids:
            if sid not in section_ids:
                section_ids.append(sid)

        if not section_ids:
            section_ids = [s.get('id') for s in (config.restaurant_sections_cache or []) if s.get('id')]

        if not section_ids:
            raise IikoApiError(
                'Не найдено ни одного зала (секции) в iikoCloud для выгрузки банкетов. '
                'Сначала загрузите залы во вкладке «Подключение iikoCloud (API)».'
            )

        nomenclature_count = 0
        if config.import_dishes:
            try:
                nomenclature_count = sync_nomenclature_for_cafe(config)
            except IikoApiError as nom_exc:
                logger.warning(
                    "iiko nomenclature sync skipped for cafe=%s (continuing reserves sync): %s",
                    config.cafe_id,
                    nom_exc,
                )

        reserve_ids: list[str] = []
        date_chunks = _split_date_range(date_from, date_to, max_days=30)
        for chunk_from, chunk_to in date_chunks:
            workload = client.get_sections_workload(section_ids, chunk_from, chunk_to)
            raw_reserves = workload.get('reserves') if isinstance(workload, dict) else []
            sample_keys = (
                list(raw_reserves[0].keys())
                if isinstance(raw_reserves, list) and raw_reserves and isinstance(raw_reserves[0], dict)
                else []
            )
            chunk_ids = _extract_reserve_ids_from_workload(workload if isinstance(workload, dict) else {})
            logger.info(
                "iiko workload for cafe=%s range=[%s .. %s] sections=%d raw_reserves=%d sample_keys=%s found_ids=%d",
                config.cafe_id,
                chunk_from,
                chunk_to,
                len(section_ids),
                len(raw_reserves) if isinstance(raw_reserves, list) else -1,
                sample_keys,
                len(chunk_ids),
            )
            for rid in chunk_ids:
                if rid not in reserve_ids:
                    reserve_ids.append(rid)

        # Fallback: если с dateTo ничего не вернулось, пробуем один запрос без dateTo (по докам iiko dateTo опционален)
        if not reserve_ids and date_to:
            try:
                workload_open = client.get_sections_workload(section_ids, date_from, None)
                raw_open = workload_open.get('reserves') if isinstance(workload_open, dict) else []
                sample_open_keys = (
                    list(raw_open[0].keys())
                    if isinstance(raw_open, list) and raw_open and isinstance(raw_open[0], dict)
                    else []
                )
                open_ids = _extract_reserve_ids_from_workload(workload_open if isinstance(workload_open, dict) else {})
                logger.info(
                    "iiko workload (open-ended without dateTo) for cafe=%s from=%s sections=%d raw_reserves=%d sample_keys=%s found_ids=%d",
                    config.cafe_id,
                    date_from,
                    len(section_ids),
                    len(raw_open) if isinstance(raw_open, list) else -1,
                    sample_open_keys,
                    len(open_ids),
                )
                for rid in open_ids:
                    if rid not in reserve_ids:
                        reserve_ids.append(rid)
            except IikoApiError as open_exc:
                logger.info("iiko open-ended workload fallback skipped for cafe=%s: %s", config.cafe_id, open_exc)

        # Собираем существующие активные iiko-заявки в этом диапазоне для сверки отмен
        start_dt = _parse_iiko_datetime(date_from)
        end_dt = _parse_iiko_datetime(date_to)
        active_existing_qs = BanquetBooking.objects.filter(
            cafe=config.cafe,
            source='iiko',
            external_id__isnull=False,
        ).exclude(external_id='').exclude(event_status='cancelled')
        if start_dt and end_dt:
            active_existing_qs = active_existing_qs.filter(date__range=[start_dt.date(), end_dt.date()])

        existing_ids_map = dict(active_existing_qs.values_list('external_id', 'id'))
        missing_existing_ids = [ext_id for ext_id in existing_ids_map if ext_id not in reserve_ids]

        all_ids_to_query = list(reserve_ids) + missing_existing_ids

        created_count = 0
        updated_count = 0
        cancelled_count = 0
        ignored_count = 0
        returned_ids: set[str] = set()

        if all_ids_to_query and config.iiko_organization_id:
            for i in range(0, len(all_ids_to_query), 100):
                chunk = all_ids_to_query[i:i + 100]
                detailed = client.get_reserves_by_ids(config.iiko_organization_id, chunk)
                for reserve_info in detailed:
                    res_obj = reserve_info.get('reserve') or reserve_info
                    ext_id = str(reserve_info.get('id') or res_obj.get('id') or '').strip()
                    if ext_id:
                        returned_ids.add(ext_id)
                    existed_before = BanquetBooking.objects.filter(cafe=config.cafe, external_id=ext_id).exists()
                    status_str, sync_msg, booking = sync_reserve_payload(config, reserve_info)
                    if status_str == 'processed' and booking is not None:
                        if booking.event_status == 'cancelled' and existed_before:
                            cancelled_count += 1
                        elif existed_before:
                            updated_count += 1
                        else:
                            created_count += 1
                    else:
                        ignored_count += 1
                        logger.info(
                            "iiko reserve %s ignored for cafe=%s: %s (keys=%s, has_order=%s, tableIds=%s, status=%s)",
                            ext_id or '(no-id)',
                            config.cafe_id,
                            sync_msg,
                            list(res_obj.keys()) if isinstance(res_obj, dict) else [],
                            bool(res_obj.get('order')) if isinstance(res_obj, dict) else False,
                            res_obj.get('tableIds') if isinstance(res_obj, dict) else None,
                            res_obj.get('status') if isinstance(res_obj, dict) else None,
                        )

        # Если ранее импортированной брони вообще нет в ответе status_by_id — переводим в cancelled
        completely_gone_ids = [ext_id for ext_id in missing_existing_ids if ext_id not in returned_ids]
        if completely_gone_ids:
            updated_rows = BanquetBooking.objects.filter(
                cafe=config.cafe,
                source='iiko',
                external_id__in=completely_gone_ids,
            ).exclude(event_status='cancelled').update(event_status='cancelled')
            cancelled_count += updated_rows

        now = timezone.now()
        config.last_sync_at = now
        config.next_sync_at = config.compute_next_sync_at(reference=now)
        config.last_error = ''
        config.save(update_fields=['last_sync_at', 'next_sync_at', 'last_error'])

        sync_run.status = 'success'
        sync_run.found_count = len(reserve_ids)
        sync_run.created_count = created_count
        sync_run.updated_count = updated_count
        sync_run.cancelled_count = cancelled_count
        sync_run.ignored_count = ignored_count
        sync_run.finished_at = timezone.now()
        sync_run.save()

        logger.info(
            "iiko sync completed for cafe=%s: found=%d created=%d updated=%d cancelled=%d ignored=%d",
            config.cafe_id,
            len(reserve_ids),
            created_count,
            updated_count,
            cancelled_count,
            ignored_count,
        )
        return {
            'found': len(reserve_ids),
            'created': created_count,
            'updated': updated_count,
            'cancelled': cancelled_count,
            'ignored': ignored_count,
            'nomenclature_count': nomenclature_count,
        }
    except Exception as exc:
        logger.warning("iiko sync failed for cafe=%s: %s", config.cafe_id, exc)
        sync_run.status = 'failed'
        sync_run.error_message = str(exc)
        sync_run.finished_at = timezone.now()
        sync_run.save()
        config.last_error = str(exc)
        config.save(update_fields=['last_error'])
        raise
