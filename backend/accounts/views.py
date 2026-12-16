import random
import logging
import re
from datetime import timedelta
from django.utils import timezone
from django.contrib.auth import authenticate
from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.http import Http404

from rest_framework import generics, status, viewsets, mixins
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.decorators import api_view, permission_classes

from .models import BanquetBooking, Cafe, CafeHall, User, PasswordResetAttempt, PrepaymentHistory
from .permissions import IsAdminUserRole, IsSuperAdmin
from .serializers import (
    RegisterUserSerializer,
    BanquetBookingSerializer,
    CafeSerializer,
    CafeHallSerializer,
    UserSerializer,
    PrepaymentHistorySerializer,
)
from .tasks import (
    send_booking_confirmation_email_task,
    send_booking_confirmation_sms_task,
    send_booking_confirmation_waba_task,
    send_password_reset_email_task,
    send_password_reset_waba_task,
)
from system_settings.models import SystemSettings

# Create your views here.
def validate_latin_characters(value, field_name):
    if not re.match(r'^[a-zA-Z0-9_]+$', value):
        raise ValidationError(f'{field_name} должен содержать только латинские буквы, цифры и знак подчеркивания')

class RegisterView(APIView):
    """
    Представление для регистрации пользователя.
    """
    permission_classes = [AllowAny]  # Разрешаем доступ всем

    def post(self, request, *args, **kwargs):
        serializer = RegisterUserSerializer(data=request.data)
        
        if serializer.is_valid():
            # Валидация имени пользователя и пароля
            try:
                validate_latin_characters(request.data.get('username'), 'Имя пользователя')
                validate_latin_characters(request.data.get('password'), 'Пароль')
            except ValidationError as e:
                return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
            
            # Сохраняем пользователя
            serializer.save()
            return Response({'message': 'Пользователь успешно зарегистрирован'}, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
logger = logging.getLogger('django')

class LoginView(APIView):
    """
    Представление для логина пользователя и получения JWT токенов.
    Поддерживает вход по имени пользователя или номеру телефона.
    """
    permission_classes = [AllowAny] 

    def normalize_phone_number(self, phone):
        """
        Нормализует номер телефона к формату +7XXXXXXXXXX
        """
        # Убираем все нецифровые символы
        phone = ''.join(filter(str.isdigit, phone))
        
        # Если номер начинается с 8, заменяем на 7
        if len(phone) == 11 and phone.startswith('8'):
            phone = '7' + phone[1:]
        
        # Если номер не начинается с +, добавляем его
        if not phone.startswith('+'):
            phone = '+' + phone
            
        return phone

    def post(self, request, *args, **kwargs):
        try:
            logger.info(f"Login attempt from IP: {request.META.get('REMOTE_ADDR')}")
            
            login_type = request.data.get('login_type', 'username')
            password = request.data.get('password')

            if not password:
                return Response({
                    'detail': 'Пароль обязателен'
                }, status=status.HTTP_400_BAD_REQUEST)

            # Определяем username для аутентификации
            if login_type == 'phone':
                phone_number = request.data.get('phone_number')
                if not phone_number:
                    return Response({
                        'detail': 'Номер телефона обязателен'
                    }, status=status.HTTP_400_BAD_REQUEST)

                # Нормализуем номер телефона
                normalized_phone = self.normalize_phone_number(phone_number)
                
                try:
                    # Пробуем найти пользователя с нормализованным номером
                    user = User.objects.get(phone_number=normalized_phone)
                    username = user.username
                except User.DoesNotExist:
                    # Если не нашли, пробуем найти с оригинальным номером
                    try:
                        user = User.objects.get(phone_number=phone_number)
                        username = user.username
                    except User.DoesNotExist:
                        logger.warning(f"User not found with phone number: {phone_number}")
                        return Response({
                            'detail': 'Неверный номер телефона или пароль'
                        }, status=status.HTTP_401_UNAUTHORIZED)
            else:
                username = request.data.get('username')
                if not username:
                    return Response({
                        'detail': 'Имя пользователя обязательно'
                    }, status=status.HTTP_400_BAD_REQUEST)

            # Аутентификация пользователя
            user = authenticate(request, username=username, password=password)
            
            if user is not None:
                logger.info(f"User {username} authenticated successfully")
                refresh = RefreshToken.for_user(user)
                return Response({
                    'access': str(refresh.access_token),
                    'refresh': str(refresh),
                    'username': user.username,
                    'role': 'superadmin' if user.is_superuser else user.role,
                    'is_superuser': user.is_superuser,
                    'phone_number': user.phone_number
                }, status=status.HTTP_200_OK)
            else:
                logger.warning(f"Authentication failed for user: {username}")
                error_message = 'Неверный номер телефона или пароль' if login_type == 'phone' else 'Неверное имя пользователя или пароль'
                return Response({
                    'detail': error_message
                }, status=status.HTTP_401_UNAUTHORIZED)

        except Exception as e:
            logger.error(f"Login error: {str(e)}", exc_info=True)
            return Response({
                'detail': 'Произошла ошибка при входе в систему',
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
class LogoutView(APIView):
    """
    Представление для разлогинивания пользователя (удаление токена).
    """
    permission_classes = [IsAuthenticated]  # Только аутентифицированные пользователи могут выйти

    def post(self, request, *args, **kwargs):
        try:
            logger.info(f"Attempting logout for user: {request.user.username}")
            logger.debug(f"Request data: {request.data}")
            
            refresh_token = request.data.get('refresh')
            if not refresh_token:
                logger.warning("No refresh token provided in request")
                return Response({"detail": "Refresh token required"}, status=status.HTTP_400_BAD_REQUEST)
            
            try:
                token = RefreshToken(refresh_token)
                logger.info("Successfully parsed refresh token")
                
                # Добавляем токен в черный список
                token.blacklist()
                logger.info("Token blacklisted successfully")
                
                return Response({"detail": "Вы успешно разлогинились"}, status=status.HTTP_205_RESET_CONTENT)
            
            except TokenError as e:
                logger.error(f"Token error: {str(e)}")
                return Response({"detail": "Неверный токен"}, status=status.HTTP_400_BAD_REQUEST)
            
        except Exception as e:
            logger.error(f"Unexpected error during logout: {str(e)}")
            return Response({"detail": "Произошла ошибка при выходе"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
class BanquetBookingListView(generics.ListAPIView):
    serializer_class = BanquetBookingSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        queryset = BanquetBooking.objects.select_related(
            'cafe', 'hall', 'assistant'
        ).prefetch_related('items', 'prepayment_history__assistant')

        if user.is_superuser:
            cafe_id = self.request.query_params.get('cafe')
            if cafe_id:
                queryset = queryset.filter(cafe_id=cafe_id)
        else:
            queryset = queryset.filter(cafe=user.cafe)

        hall_id = self.request.query_params.get('hall')
        if hall_id:
            queryset = queryset.filter(hall_id=hall_id)

        return queryset.order_by('date', 'time')
        
class BanquetBookingCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        data = request.data.copy()

        # Автоматически подставляем текущего пользователя как assistant
        data['assistant'] = request.user.id

        serializer = BanquetBookingSerializer(data=data)
        if request.user.role in ['assistant', 'admin']:
            if int(data.get('cafe')) != request.user.cafe_id:
                return Response({'error': 'Вы не можете создавать заявки для другого кафе.'}, status=status.HTTP_403_FORBIDDEN)
        if serializer.is_valid():
            # Сохраняем бронь с подставленным ассистентом
            booking = serializer.save(assistant=request.user)
            return Response({'message': 'Бронь успешно создана', 'booking': serializer.data}, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    
class BanquetBookingUpdateView(generics.RetrieveUpdateAPIView):
    queryset = BanquetBooking.objects.all()
    serializer_class = BanquetBookingSerializer
    permission_classes = [IsAuthenticated, IsAdminUserRole]
    def perform_update(self, serializer):
        user = self.request.user
        auth = self.request.auth
        booking = serializer.instance
        print("===== CHECKING START =====")
        print("User:", user)
        print("Is authenticated:", user.is_authenticated)
        print("Auth token:", auth)
        print("Booking:", booking)
        print("User role:", getattr(user, 'role', 'N/A'))
        print("User cafe:", getattr(user, 'cafe', 'N/A'))
        print("Booking cafe:", getattr(booking, 'cafe', 'N/A'))
        print("===== CHECKING END =====")

        # Проверка: можно обновлять только своё кафе
        if user.role in ['assistant', 'admin'] and booking.cafe != user.cafe:
            raise PermissionDenied("Вы не можете редактировать заявки другого кафе.")

        if not booking.is_editable():
            raise PermissionDenied("Редактирование заявок из iiko отключено настройками заведения.")

        serializer.save()

class BanquetBookingDeleteView(generics.DestroyAPIView):
    queryset = BanquetBooking.objects.all()
    serializer_class = BanquetBookingSerializer
    permission_classes = [IsAuthenticated, IsSuperAdmin]
    
    def perform_destroy(self, instance):
        if not self.request.user.is_superuser:
            raise PermissionDenied("Только суперадмин может удалять заявки.")
        instance.delete()

class CancelBookingView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUserRole]

    def post(self, request, booking_id):
        try:
            booking = BanquetBooking.objects.get(id=booking_id)
            if request.user.role in ['assistant', 'admin'] and booking.cafe != request.user.cafe:
                return Response({'error': 'Вы не можете управлять заявками другого кафе.'}, status=status.HTTP_403_FORBIDDEN)
        except BanquetBooking.DoesNotExist:
            return Response({'error': 'Бронь не найдена'}, status=status.HTTP_404_NOT_FOUND)

        if not booking.is_editable():
            return Response(
                {'error': 'Отмена заявок из iiko отключена настройками заведения.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        booking.event_status = 'cancelled'
        booking.save()

        return Response({'message': 'Заявка успешно отменена'}, status=status.HTTP_200_OK)

class SendConfirmationCodeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, booking_id):
        try:
            booking = BanquetBooking.objects.get(id=booking_id)
            if request.user.role in ['assistant', 'admin'] and booking.cafe != request.user.cafe:
                return Response({'error': 'Вы не можете управлять заявками другого кафе.'}, status=status.HTTP_403_FORBIDDEN)
        except BanquetBooking.DoesNotExist:
            return Response({'error': 'Бронь не найдена'}, status=status.HTTP_404_NOT_FOUND)

        method = str(request.data.get('method', 'whatsapp') or 'whatsapp').strip().lower()
        logger.info(f"Sending confirmation code for booking {booking_id} via {method}")

        if method == 'email':
            if not booking.client_email:
                return Response({'error': 'У клиента не указана почта.'}, status=status.HTTP_400_BAD_REQUEST)

            code = f"{random.randint(1000, 9999)}"
            booking.confirmation_code = code
            booking.save(update_fields=['confirmation_code', 'modified_at'])

            subject = 'Броньды растау коды'
            message = (
                f"Сәлеметсіз бе, {booking.client_name}\n"
                f"Мейрамхана -  {booking.cafe.name}, өтетін іс-шара - {booking.event_name or 'Не указано'},  "
                f"күні - {booking.date}, басталу уақыты - {booking.time}, адам саны - {booking.number_of_people}, "
                f"бір адамға бағасы - {booking.price_per_visitor or 0} ₸, алдын ала төленген қаражат - {booking.prepayment or 0} ₸,\n"
                f"Жоғарыдағы ақпаратпен мұқият танысып шығыңыз.\n\n"
                f"Администраторға көрсетіңіз - {code}"
            )
            send_booking_confirmation_email_task.delay(subject, message, booking.client_email)
            logger.info(f"Confirmation email task queued for {booking.client_email}")
            return Response({
                'message': 'Код подтверждения отправлен на Email клиента',
                'method': 'email',
            }, status=status.HTTP_200_OK)

        elif method in ('whatsapp', 'sms'):
            if not booking.client_phone:
                return Response({'error': 'У клиента не указан номер телефона.'}, status=status.HTTP_400_BAD_REQUEST)

            sys_cfg = SystemSettings.get_solo()
            waba_ready = bool(
                sys_cfg.waba_enabled
                and sys_cfg.has_waba_access_token
                and sys_cfg.waba_selected_phone_id
                and sys_cfg.waba_selected_template_name
            )

            if waba_ready:
                code = f"{random.randint(1000, 9999)}"
                booking.confirmation_code = code
                booking.save(update_fields=['confirmation_code', 'modified_at'])

                send_booking_confirmation_waba_task.delay(booking.id, code)
                logger.info(f"Confirmation WhatsApp (WABA) task queued for booking {booking.id} -> {booking.client_phone}")
                return Response({
                    'message': 'Код подтверждения отправлен клиенту в WhatsApp',
                    'method': 'whatsapp',
                }, status=status.HTTP_200_OK)

            if settings.SMS_WEBHOOK_URL:
                code = f"{random.randint(1000, 9999)}"
                booking.confirmation_code = code
                booking.save(update_fields=['confirmation_code', 'modified_at'])

                payload = {
                    "booking_id": booking.id,
                    "phone_cafe": booking.cafe.phone_number,
                    "instagram": booking.cafe.instagram_account,
                    "notificationType": 15,
                    "client_name": booking.client_name,
                    "phone": booking.client_phone,
                    "date": str(booking.date),
                    "time": str(booking.time),
                    "event_name": booking.event_name or "Не указано",
                    "event_status": booking.event_status,
                    "confirmation_code": code,
                    "organizationId": booking.cafe.organization_id,
                    "organizationName": booking.cafe.name,
                    "prepayment": str(booking.prepayment or 0),
                    "number_of_people": str(booking.number_of_people),
                    "price_per_visitor": str(booking.price_per_visitor or 0),
                }
                send_booking_confirmation_sms_task.delay(payload)
                logger.info(f"Confirmation SMS webhook fallback task queued for {booking.client_phone}")
                return Response({
                    'message': 'Код подтверждения отправлен клиенту',
                    'method': method,
                }, status=status.HTTP_200_OK)

            return Response({
                'error': 'WhatsApp (Meta WABA) не настроен или выключен в системных настройках суперадминистратора.'
            }, status=status.HTTP_400_BAD_REQUEST)

        else:
            return Response({
                'error': 'Неверный способ отправки. Используйте "whatsapp" или "email".'
            }, status=status.HTTP_400_BAD_REQUEST)
    
class ConfirmBookingView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, booking_id):
        code = request.data.get('code')

        try:
            booking = BanquetBooking.objects.get(id=booking_id)
            if request.user.role in ['assistant', 'admin'] and booking.cafe != request.user.cafe:
                return Response({'error': 'Вы не можете управлять заявками другого кафе.'}, status=status.HTTP_403_FORBIDDEN)
        except BanquetBooking.DoesNotExist:
            return Response({'error': 'Бронь не найдена'}, status=status.HTTP_404_NOT_FOUND)

        if booking.confirmation_code != code:
            return Response({'error': 'Неверный код подтверждения'}, status=status.HTTP_400_BAD_REQUEST)

        booking.event_status = 'confirmed'
        booking.confirmation_code = None  # очищаем, т.к. больше не нужен
        booking.save()

        return Response({'message': 'Заявка успешно подтверждена'}, status=status.HTTP_200_OK)

class CafeListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Определяем роль пользователя
        is_superadmin = request.user.is_superuser
        print(f"User {request.user.username} checking permissions:")
        print(f"is_superuser: {is_superadmin}")
        print(f"is_staff: {request.user.is_staff}")
        print(f"role: {request.user.role}")
        
        if is_superadmin:
            cafes = Cafe.objects.all()
            print(f"Superadmin: found {cafes.count()} cafes")
        else:
            cafes = Cafe.objects.filter(id=request.user.cafe_id)
            print(f"Regular user: found {cafes.count()} cafes")
            
        serializer = CafeSerializer(cafes, many=True)
        return Response(serializer.data)

    def post(self, request):
        if not request.user.is_superuser:
            return Response({'error': 'Только супер-администратор может создавать кафе'}, 
                          status=status.HTTP_403_FORBIDDEN)
        
        serializer = CafeSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class CafeDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get_object(self, pk):
        try:
            return Cafe.objects.get(pk=pk)
        except Cafe.DoesNotExist:
            raise Http404

    def get(self, request, pk):
        cafe = self.get_object(pk)
        if not request.user.is_superuser and request.user.cafe_id != cafe.id:
            return Response({'error': 'У вас нет доступа к этому кафе'}, 
                          status=status.HTTP_403_FORBIDDEN)
        
        serializer = CafeSerializer(cafe)
        return Response(serializer.data)

    def put(self, request, pk):
        print(f"User {request.user.username} attempting to edit cafe {pk}:")
        print(f"is_superuser: {request.user.is_superuser}")
        print(f"is_staff: {request.user.is_staff}")
        print(f"role: {request.user.role}")
        
        if not request.user.is_superuser:
            return Response({'error': 'Только супер-администратор может редактировать кафе'}, 
                          status=status.HTTP_403_FORBIDDEN)
        
        cafe = self.get_object(pk)
        serializer = CafeSerializer(cafe, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        if not request.user.is_superuser:
            return Response({'error': 'Только супер-администратор может удалять кафе'}, 
                          status=status.HTTP_403_FORBIDDEN)
        
        cafe = self.get_object(pk)
        cafe.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_current_user(request):
    serializer = UserSerializer(request.user)
    return Response(serializer.data)

@api_view(['GET'])
@permission_classes([IsAuthenticated, IsSuperAdmin])
def user_list(request):
    users = User.objects.all()
    serializer = UserSerializer(users, many=True)
    return Response(serializer.data)

@api_view(['POST'])
@permission_classes([IsAuthenticated, IsSuperAdmin])
def create_user(request):
    serializer = UserSerializer(data=request.data)
    if serializer.is_valid():
        user = serializer.save()
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['DELETE'])
@permission_classes([IsAuthenticated, IsSuperAdmin])
def delete_user(request, user_id):
    try:
        user = User.objects.get(id=user_id)
        user.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    except User.DoesNotExist:
        return Response(status=status.HTTP_404_NOT_FOUND)

@api_view(['PUT'])
@permission_classes([IsAuthenticated, IsSuperAdmin])
def update_user(request, user_id):
    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return Response(status=status.HTTP_404_NOT_FOUND)

    # Если пароль не указан, удаляем его из данных запроса
    if 'password' not in request.data or not request.data['password']:
        request.data.pop('password', None)
        serializer = UserSerializer(user, data=request.data, partial=True)
    else:
        serializer = UserSerializer(user, data=request.data)

    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class CafeHallListCreateView(APIView):
    """
    Список и создание залов заведения.
    GET — суперадмин или любой сотрудник этого кафе.
    POST — суперадмин или администратор (менеджер) этого кафе.
    """
    permission_classes = [IsAuthenticated]

    def _get_cafe(self, cafe_id):
        try:
            return Cafe.objects.get(pk=cafe_id)
        except Cafe.DoesNotExist:
            raise Http404

    def _can_read(self, user, cafe):
        return bool(user.is_superuser or user.cafe_id == cafe.id)

    def _can_manage(self, user, cafe):
        return bool(user.is_superuser or (user.role == 'admin' and user.cafe_id == cafe.id))

    def get(self, request, cafe_id):
        cafe = self._get_cafe(cafe_id)
        if not self._can_read(request.user, cafe):
            return Response({'error': 'Нет доступа к залам этого заведения'}, status=status.HTTP_403_FORBIDDEN)
        halls = CafeHall.objects.filter(cafe=cafe)
        return Response(CafeHallSerializer(halls, many=True).data)

    def post(self, request, cafe_id):
        cafe = self._get_cafe(cafe_id)
        if not self._can_manage(request.user, cafe):
            return Response(
                {'error': 'Только суперадмин или администратор заведения может управлять залами'},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = CafeHallSerializer(data=request.data)
        if serializer.is_valid():
            hall = serializer.save(cafe=cafe)
            return Response(CafeHallSerializer(hall).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class CafeHallDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def _get_hall(self, cafe_id, hall_id):
        try:
            return CafeHall.objects.select_related('cafe').get(pk=hall_id, cafe_id=cafe_id)
        except CafeHall.DoesNotExist:
            raise Http404

    def _can_manage(self, user, cafe_id):
        return bool(user.is_superuser or (user.role == 'admin' and user.cafe_id == cafe_id))

    def put(self, request, cafe_id, hall_id):
        if not self._can_manage(request.user, cafe_id):
            return Response({'error': 'Нет прав на редактирование зала'}, status=status.HTTP_403_FORBIDDEN)
        hall = self._get_hall(cafe_id, hall_id)
        serializer = CafeHallSerializer(hall, data=request.data, partial=True)
        if serializer.is_valid():
            hall = serializer.save()
            # Обновляем отображаемое hall_info у привязанных броней при переименовании зала
            BanquetBooking.objects.filter(hall=hall).update(hall_info=hall.name)
            return Response(CafeHallSerializer(hall).data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def patch(self, request, cafe_id, hall_id):
        return self.put(request, cafe_id, hall_id)

    def delete(self, request, cafe_id, hall_id):
        if not self._can_manage(request.user, cafe_id):
            return Response({'error': 'Нет прав на удаление зала'}, status=status.HTTP_403_FORBIDDEN)
        hall = self._get_hall(cafe_id, hall_id)
        hall.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class PublicCalendarView(APIView):
    permission_classes = [AllowAny]

    def get_cafe_by_slug(self, slug):
        from django.utils.text import slugify
        from transliterate import translit
        
        # Ищем кафе, перебирая все и сравнивая слаги
        for cafe in Cafe.objects.filter(public_calendar=True):
            name_latin = translit(cafe.name, 'ru', reversed=True)
            cafe_slug = slugify(name_latin)
            if cafe_slug == slug:
                return cafe
        return None

    def get(self, request, slug):
        cafe = self.get_cafe_by_slug(slug)
        
        if not cafe or not cafe.public_calendar:
            return Response(
                {'error': 'Календарь не найден или недоступен'}, 
                status=status.HTTP_404_NOT_FOUND
            )

        halls_data = [
            {
                'id': h.id,
                'name': h.name,
                'capacity': h.capacity,
                'color': h.color,
            }
            for h in CafeHall.objects.filter(cafe=cafe, is_active=True)
        ]

        # Получаем параметры дат из запроса
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')

        if not start_date or not end_date:
            # Если запрос без дат, возвращаем только информацию о кафе и залах
            return Response({
                'name': cafe.name,
                'instagram_account': cafe.instagram_account,
                'logo_link': cafe.logo_link,
                'halls': halls_data,
            })

        # Получаем все бронирования для указанного периода
        bookings = BanquetBooking.objects.select_related('hall').filter(
            cafe=cafe,
            date__range=[start_date, end_date]
        )

        # Группируем бронирования по датам
        bookings_by_date = {}
        for booking in bookings:
            date_str = booking.date.isoformat()
            if date_str not in bookings_by_date:
                bookings_by_date[date_str] = []
            
            booking_info = {
                'time': booking.time.strftime('%H:%M'),
                'status': booking.event_status,
                'hall_id': booking.hall_id,
                'hall_name': booking.hall.name if booking.hall else (booking.hall_info or None),
                'hall_color': booking.hall.color if booking.hall else None,
            }
            bookings_by_date[date_str].append(booking_info)

        # Возвращаем информацию о кафе, залах и бронированиях
        response_data = {
            'name': cafe.name,
            'instagram_account': cafe.instagram_account,
            'logo_link': cafe.logo_link,
            'halls': halls_data,
            'bookings': bookings_by_date
        }

        return Response(response_data)

class RequestPasswordResetView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        phone_number = request.data.get('phone_number')
        if not phone_number:
            return Response({'error': 'Номер телефона обязателен'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            user = User.objects.get(
                Q(phone_number=phone_number),
                Q(role='admin') | Q(role='assistant')
            )
        except User.DoesNotExist:
            return Response({
                'error': 'Среди зарегистрированных лиц нет пользователя с таким номером'
            }, status=status.HTTP_404_NOT_FOUND)

        # Check for existing attempts
        today = timezone.now()
        today_start = today.replace(hour=0, minute=0, second=0, microsecond=0)
        attempts = PasswordResetAttempt.objects.filter(
            user=user,
            created_at__gte=today_start
        ).count()

        if attempts >= 3:
            return Response({
                'error': 'Превышено количество попыток сброса пароля. Пожалуйста, попробуйте позже.'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Generate confirmation code
        confirmation_code = ''.join([str(random.randint(0, 9)) for _ in range(6)])
        expires_at = timezone.now() + timedelta(minutes=30)

        # Create password reset attempt
        PasswordResetAttempt.objects.create(
            user=user,
            phone_number=phone_number,
            confirmation_code=confirmation_code,
            expires_at=expires_at
        )

        # Если настроен шаблон сброса пароля в Meta WABA — отправляем код в WhatsApp, иначе на Email
        sys_cfg = SystemSettings.get_solo()
        waba_reset_ready = bool(
            sys_cfg.waba_enabled
            and sys_cfg.has_waba_access_token
            and sys_cfg.waba_selected_phone_id
            and sys_cfg.waba_reset_template_name
        )

        if waba_reset_ready and phone_number:
            send_password_reset_waba_task.delay(user.id, phone_number, confirmation_code)
            logger.info(f"Password reset WhatsApp (WABA) task queued for {phone_number}")
            return Response({'message': 'Код подтверждения отправлен в WhatsApp'})

        # Fallback: отправка на Email через Celery
        if not user.email:
            return Response({
                'error': 'У пользователя не указан email, а отправка через WhatsApp не настроена'
            }, status=status.HTTP_400_BAD_REQUEST)

        send_password_reset_email_task.delay(user.email, confirmation_code)
        logger.info(f"Password reset email task queued for {user.email}")
        return Response({'message': 'Код подтверждения отправлен на ваш email'})

class ConfirmPasswordResetView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        try:
            phone_number = request.data.get('phone_number')
            confirmation_code = request.data.get('confirmation_code')
            new_password = request.data.get('new_password')
            confirm_password = request.data.get('confirm_password')

            if not all([phone_number, confirmation_code, new_password, confirm_password]):
                return Response({
                    'error': 'Все поля обязательны'
                }, status=status.HTTP_400_BAD_REQUEST)

            if new_password != confirm_password:
                return Response({
                    'error': 'Пароли не совпадают'
                }, status=status.HTTP_400_BAD_REQUEST)

            # Валидация пароля на латинские символы
            try:
                validate_latin_characters(new_password, 'Пароль')
            except ValidationError as e:
                return Response({
                    'error': str(e)
                }, status=status.HTTP_400_BAD_REQUEST)

            # Очищаем номер телефона от пробелов
            phone_number = phone_number.replace(' ', '')

            try:
                reset_attempt = PasswordResetAttempt.objects.filter(
                    phone_number=phone_number,
                    confirmation_code=confirmation_code,
                    is_used=False,
                    expires_at__gt=timezone.now()
                ).latest('created_at')
            except PasswordResetAttempt.DoesNotExist:
                return Response({
                    'error': 'Неверный код подтверждения или срок его действия истек'
                }, status=status.HTTP_400_BAD_REQUEST)

            user = reset_attempt.user

            try:
                # Validate password
                validate_password(new_password, user)
            except ValidationError as e:
                return Response({
                    'error': list(e.messages)
                }, status=status.HTTP_400_BAD_REQUEST)

            # Set new password
            user.set_password(new_password)
            user.save()

            # Mark reset attempt as used
            reset_attempt.is_used = True
            reset_attempt.save()

            return Response({'message': 'Пароль успешно изменен'})

        except Exception as e:
            logger.error(f"Password reset error: {str(e)}", exc_info=True)
            return Response({
                'error': 'Произошла ошибка при смене пароля. Пожалуйста, попробуйте позже.'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class PrepaymentHistoryViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = PrepaymentHistory.objects.all()
    serializer_class = PrepaymentHistorySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = super().get_queryset()
        booking_id = self.request.query_params.get('booking')
        if booking_id:
            qs = qs.filter(booking_id=booking_id)
        return qs

    def perform_create(self, serializer):
        booking = serializer.validated_data.get('booking')
        if booking and not booking.is_editable():
            raise PermissionDenied("Изменение предоплат по заявкам из iiko отключено настройками заведения.")
        obj = serializer.save(assistant=self.request.user)
        obj.booking.update_prepayment_from_history()