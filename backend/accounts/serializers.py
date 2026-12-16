from rest_framework import serializers
from .models import User, BanquetBooking, BookingItem, Cafe, CafeHall, PrepaymentHistory
from django.contrib.auth.password_validation import validate_password
import re
from decimal import Decimal, ROUND_HALF_UP


class UserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False)
    role = serializers.SerializerMethodField()
    cafe = serializers.PrimaryKeyRelatedField(queryset=Cafe.objects.all(), required=False, write_only=True)
    is_superuser = serializers.BooleanField(read_only=True)
    role_input = serializers.CharField(write_only=True, required=True)

    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'phone_number', 'password', 'role', 'role_input', 'cafe', 'date_joined', 'is_superuser')
        read_only_fields = ('id', 'date_joined', 'is_superuser', 'role')

    def get_role(self, obj):
        print(f"Getting role for user {obj.username}")
        print(f"is_superuser: {obj.is_superuser}")
        print(f"is_staff: {obj.is_staff}")
        print(f"role field: {obj.role}")
        
        if obj.is_superuser:
            return 'superadmin'
        elif obj.is_staff:
            return 'admin'
        return 'assistant'

    def to_representation(self, instance):
        data = super().to_representation(instance)
        # Добавляем информацию о кафе
        if instance.cafe:
            data['cafe'] = {
                'id': instance.cafe.id,
                'name': instance.cafe.name
            }
        return data

    def validate_password(self, value):
        if not value:  # Если пароль не указан (при обновлении)
            return value
        return value

    def validate_username(self, value):
        # Проверяем существование пользователя только при создании
        if not self.instance and User.objects.filter(username=value).exists():
            raise serializers.ValidationError("Пользователь с таким именем уже существует")
        return value

    def validate_phone_number(self, value):
        if value:
            # Проверяем уникальность номера телефона
            if User.objects.filter(phone_number=value).exclude(id=getattr(self.instance, 'id', None)).exists():
                raise serializers.ValidationError("Пользователь с таким номером телефона уже существует")
            # Проверяем формат номера телефона
            if not re.match(r'^\+?\d{10,15}$', value):
                raise serializers.ValidationError("Неверный формат номера телефона. Используйте формат: +77081234567")
        return value

    def validate(self, data):
        # Проверяем, что кафе указано для admin и assistant
        if data.get('role_input') in ['admin', 'assistant'] and not data.get('cafe'):
            raise serializers.ValidationError({"cafe": "Кафе обязательно для администратора и ассистента"})
        return data

    def create(self, validated_data):
        if 'password' not in validated_data:
            raise serializers.ValidationError({"password": "Пароль обязателен при создании пользователя"})

        password = validated_data.pop('password')
        role = validated_data.pop('role_input', 'assistant')
        
        # Создаем пользователя
        user = User.objects.create(**validated_data)
        user.set_password(password)
        
        # Устанавливаем роль и соответствующие флаги
        if role == 'superadmin':
            user.is_superuser = True
            user.is_staff = True
            user.cafe = None  # Супер-админ не привязан к кафе
            user.role = 'admin'  # В модели нет роли superadmin, используем admin
        elif role == 'admin':
            user.is_superuser = False
            user.is_staff = True
            user.role = 'admin'
        else:  # assistant
            user.is_superuser = False
            user.is_staff = False
            user.role = 'assistant'
        
        user.save()
        return user

    def update(self, instance, validated_data):
        # Если пароль указан, обновляем его
        if 'password' in validated_data:
            password = validated_data.pop('password')
            if password:  # Обновляем пароль только если он не пустой
                instance.set_password(password)

        # Обновляем остальные поля
        for attr, value in validated_data.items():
            if attr != 'role_input':  # Пропускаем role_input при обновлении полей
                setattr(instance, attr, value)

        # Обновляем роль
        if 'role_input' in validated_data:
            role = validated_data.pop('role_input')
            if role == 'superadmin':
                instance.is_superuser = True
                instance.is_staff = True
                instance.cafe = None  # Супер-админ не привязан к кафе
                instance.role = 'admin'  # В модели нет роли superadmin, используем admin
            elif role == 'admin':
                instance.is_superuser = False
                instance.is_staff = True
                instance.role = 'admin'
            else:  # assistant
                instance.is_superuser = False
                instance.is_staff = False
                instance.role = 'assistant'

        instance.save()
        return instance

class RegisterUserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, style={'input_type': 'password'})
    password2 = serializers.CharField(write_only=True, style={'input_type': 'password'})

    class Meta:
        model = User
        fields = ['username', 'email', 'phone_number', 'password', 'password2', 'role']
    
    def validate(self, data):
        # Проверка, что пароли совпадают
        if data['password'] != data['password2']:
            raise serializers.ValidationError({"password": "Пароли не совпадают"})
        return data

    def create(self, validated_data):
        # Убираем password2 из данных
        validated_data.pop('password2')
        
        # Создаем пользователя
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            phone_number=validated_data['phone_number'],
            role=validated_data['role'],
            password=validated_data['password']
        )
        return user

class CafeHallSerializer(serializers.ModelSerializer):
    class Meta:
        model = CafeHall
        fields = [
            'id', 'cafe', 'name', 'capacity', 'color', 'is_active',
            'iiko_section_id', 'iiko_table_id', 'iiko_table_label',
        ]
        read_only_fields = ['id', 'cafe']


class BookingItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = BookingItem
        fields = ['id', 'external_item_id', 'external_product_id', 'name', 'quantity', 'price', 'total_sum', 'comment', 'modifiers']
        read_only_fields = ['id']


class PrepaymentHistorySerializer(serializers.ModelSerializer):
    assistant_name = serializers.SerializerMethodField()
    source = serializers.SerializerMethodField()

    class Meta:
        model = PrepaymentHistory
        fields = ['id', 'booking', 'amount', 'created_at', 'assistant', 'assistant_name', 'comment', 'payment_type', 'source']
        read_only_fields = ['id', 'created_at', 'assistant_name', 'source']

    def get_assistant_name(self, obj):
        if obj.assistant:
            return obj.assistant.username
        if obj.external_payment_id:
            return 'iiko'
        return None

    def get_source(self, obj):
        return 'iiko' if obj.external_payment_id else 'manual'


class BanquetBookingSerializer(serializers.ModelSerializer):
    cafe_data = serializers.SerializerMethodField(read_only=True)
    cafe = serializers.PrimaryKeyRelatedField(queryset=Cafe.objects.all(), write_only=True)
    hall = serializers.PrimaryKeyRelatedField(queryset=CafeHall.objects.all(), required=False, allow_null=True)
    hall_data = serializers.SerializerMethodField(read_only=True)
    assistant_name = serializers.SerializerMethodField()
    discount_type = serializers.CharField(required=False, default='percent')
    discount = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, default=Decimal('0'))
    total_price_with_discount = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    final_price = serializers.SerializerMethodField()
    prepayment_history = PrepaymentHistorySerializer(many=True, read_only=True)
    items = BookingItemSerializer(many=True, read_only=True)
    can_edit = serializers.SerializerMethodField()
    iiko_status_label = serializers.SerializerMethodField()

    class Meta:
        model = BanquetBooking
        fields = [
            'id', 'cafe', 'cafe_data', 'hall', 'hall_data', 'assistant', 'assistant_name',
            'source', 'external_id', 'external_number', 'hall_info', 'section_name',
            'table_info', 'table_ids', 'iiko_status', 'iiko_status_label', 'cancel_reason',
            'guests_coming_time', 'should_remind', 'can_edit',
            'client_name', 'client_phone', 'client_email',
            'date', 'time', 'duration_hours', 'number_of_people',
            'price_per_visitor', 'total_price', 'discount_type', 'discount', 'total_price_with_discount', 'final_price', 'prepayment',
            'remaining_payment', 'created_at', 'modified_at',
            'event_name', 'event_status', 'client_comment',
            'prepayment_history', 'items',
        ]
        read_only_fields = [
            'id', 'source', 'external_id', 'external_number', 'table_ids',
            'iiko_status', 'iiko_status_label', 'cancel_reason', 'guests_coming_time', 'should_remind',
            'can_edit', 'hall_data', 'created_at', 'modified_at',
            'total_price', 'total_price_with_discount', 'final_price', 'remaining_payment',
            'assistant_name', 'prepayment_history', 'items',
        ]

    def get_hall_data(self, obj):
        if obj.hall:
            return {
                'id': obj.hall.id,
                'name': obj.hall.name,
                'color': obj.hall.color,
                'iiko_section_id': obj.hall.iiko_section_id or '',
                'iiko_table_id': obj.hall.iiko_table_id or '',
            }
        return None

    def get_assistant_name(self, obj):
        if obj.assistant:
            return obj.assistant.username
        if obj.source == 'iiko':
            return 'iiko'
        return None

    def get_can_edit(self, obj):
        return obj.is_editable()

    def get_iiko_status_label(self, obj):
        if not obj.external_id and not obj.iiko_status and obj.source != 'iiko':
            return ''
        if obj.event_status == 'cancelled':
            return 'Отменён (iiko)'
        raw = (obj.iiko_status or '').strip().lower()
        mapping = {
            'new': 'Новый (iiko)',
            'confirmed': 'Принят (iiko)',
            'started': 'Банкет начат (iiko)',
            'closed': 'Закрыт (iiko)',
            'committed': 'Принят (iiko)',
            'finished': 'Закрыт (iiko)',
            'inprogress': 'В очереди (iiko)',
            'cancelled': 'Отменён (iiko)',
            'canceled': 'Отменён (iiko)',
            'deleted': 'Отменён (iiko)',
            'rejected': 'Отменён (iiko)',
            'error': 'Ошибка (iiko)',
        }
        if raw in mapping:
            return mapping[raw]
        return f"{obj.iiko_status} (iiko)" if obj.iiko_status else 'В iiko'

    def get_cafe_data(self, obj):
        if obj.cafe:
            cfg = getattr(obj.cafe, 'iiko_config', None)
            return {
                'id': obj.cafe.id,
                'name': obj.cafe.name,
                'iiko_enabled': bool(cfg and cfg.is_enabled),
            }
        return None

    def to_representation(self, instance):
        data = super().to_representation(instance)
        # Переименовываем cafe_data в cafe для ответа
        if 'cafe_data' in data:
            data['cafe'] = data.pop('cafe_data')
        return data

    def validate(self, data):
        instance = getattr(self, 'instance', None)
        cafe = data.get('cafe', getattr(instance, 'cafe', None))
        hall = data.get('hall', getattr(instance, 'hall', None))
        if hall is not None and cafe is not None and hall.cafe_id != cafe.id:
            raise serializers.ValidationError({"hall": "Выбранный зал не принадлежит этому заведению"})

        number_of_people = data.get('number_of_people', getattr(instance, 'number_of_people', None))
        price_per_visitor = data.get('price_per_visitor', getattr(instance, 'price_per_visitor', None))
        prepayment = data.get('prepayment', getattr(instance, 'prepayment', None))
        discount = data.get('discount', getattr(instance, 'discount', 0))
        discount_type = data.get('discount_type', getattr(instance, 'discount_type', 'percent'))

        if price_per_visitor is not None and number_of_people is not None:
            total_price = Decimal(number_of_people) * Decimal(price_per_visitor)
        elif instance is not None and instance.total_price is not None:
            total_price = Decimal(instance.total_price)
        else:
            raise serializers.ValidationError("Нужно указать количество людей и цену за одного посетителя")

        if discount_type == 'percent':
            discount_amount = (total_price * Decimal(discount) / Decimal('100')).quantize(Decimal('1'), rounding=ROUND_HALF_UP)
        else:
            discount_amount = Decimal(discount)
        total_price_with_discount = total_price - discount_amount
        if prepayment is None:
            raise serializers.ValidationError("Необходимо указать сумму предоплаты")
        if discount_amount > total_price:
            raise serializers.ValidationError("Скидка не может быть больше общей стоимости")
        if Decimal(prepayment) > total_price_with_discount:
            raise serializers.ValidationError("Предоплата не может быть больше суммы со скидкой")
        data['total_price'] = total_price
        data['total_price_with_discount'] = total_price_with_discount
        data['remaining_payment'] = total_price_with_discount - Decimal(prepayment)
        return data

    def get_final_price(self, obj):
        if obj.discount == 0:
            return obj.total_price
        return obj.total_price_with_discount


class CafeSerializer(serializers.ModelSerializer):
    public_url = serializers.SerializerMethodField()
    iiko_enabled = serializers.SerializerMethodField()
    iiko_allow_edit_imported = serializers.SerializerMethodField()
    halls = CafeHallSerializer(many=True, read_only=True)

    class Meta:
        model = Cafe
        fields = [
            'id', 'name', 'address', 'organization_id', 'status',
            'public_calendar', 'instagram_account', 'logo_link', 'public_url',
            'phone_number', 'iiko_enabled', 'iiko_allow_edit_imported', 'halls',
        ]

    def get_public_url(self, obj):
        return obj.get_public_url()

    def get_iiko_enabled(self, obj):
        config = getattr(obj, 'iiko_config', None)
        return bool(config and config.is_enabled)

    def get_iiko_allow_edit_imported(self, obj):
        config = getattr(obj, 'iiko_config', None)
        if config is None:
            return False
        return bool(config.allow_edit_imported)
