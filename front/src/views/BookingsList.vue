<template>
    <div class="bookings-container">
        <div class="page-header">
            <!-- <h2 class="page-title">Заявки</h2> -->
            <div class="header-actions">
                <!-- Добавляем селектор кафе для суперадмина -->
                <div v-if="isSuperAdmin" class="cafe-selector">
                    <select v-model="selectedCafeId" class="cafe-select" @change="selectedHallId = null">
                        <option :value="null">Все заведения</option>
                        <option v-for="cafe in cafes" :key="cafe.id" :value="cafe.id">
                            {{ cafe.name }}
                        </option>
                    </select>
                </div>
                <div v-if="availableHalls.length" class="cafe-selector">
                    <select v-model="selectedHallId" class="cafe-select">
                        <option :value="null">Все залы</option>
                        <option v-for="hall in availableHalls" :key="hall.id" :value="hall.id">
                            {{ hall.name }}
                        </option>
                    </select>
                </div>
                <IikoEditPolicyToggle
                    v-if="(isAdmin || isSuperAdmin) && activeIikoCafe"
                    :cafe-id="activeIikoCafe.id"
                    :iiko-enabled="activeIikoCafe.iiko_enabled"
                    :allow-edit="activeIikoCafe.iiko_allow_edit_imported"
                    @updated="onIikoEditPolicyUpdated"
                    @error="handleError"
                />
                <button class="create-button" @click="showForm = true">
                    <i class="fas fa-plus"></i>
                </button>
            </div>
        </div>
        <!-- Модальное окно формы -->
        <BookingForm
            v-if="showForm"
            :is-editing="isEditing"
            :editing-booking="editingBooking"
            :initial-date="new Date()"
            :selected-time="'10:00'"
            @close="closeForm"
            @submit-success="onSubmitSuccess"
        />

        <h2 class="page-title">Действующие заявки</h2>

        <div v-if="loading" class="loading">Загрузка...</div>
        <div v-if="error" class="error">{{ error }}</div>

        <div class="bookings-grid" v-if="visibleBookings.length">
            <div v-for="booking in visibleBookings" :key="booking.id" class="booking-card">
                <div class="booking-header" @click="toggleBookingDetails(booking)">
                    <div class="booking-title">
                        <h3>
                            {{ booking.event_name || 'Без названия' }}
                            <span v-if="booking.source === 'iiko'" class="iiko-source-badge">
                                <i v-if="booking.can_edit === false" class="fas fa-lock"></i>
                                iiko
                            </span>
                        </h3>
                        <span class="booking-date">{{ formatDate(booking.date) }}</span>
                    </div>
                    <span :class="['status-badge', booking.event_status]">
                        {{ booking.event_status === 'confirmed' ? 'Подтверждено' : 'Ожидает' }}
                    </span>
                </div>

                <div class="booking-main-info">
                    <p><i class="fas fa-user"></i> {{ booking.client_name }}</p>
                    <p><i class="fas fa-clock"></i> {{ formatTime(booking.time) }}</p>
                    <p v-if="booking.hall_data" class="hall-pill-inline">
                        <span class="hall-dot-sm" :style="{ backgroundColor: booking.hall_data.color }"></span>
                        <span>{{ booking.hall_data.name }}</span>
                    </p>
                    <p v-else-if="booking.section_name || booking.hall_info">
                        <i class="fas fa-door-open"></i> {{ booking.section_name || booking.hall_info }}
                    </p>
                    <p v-if="booking.table_info">
                        <i class="fas fa-chair"></i> {{ booking.table_info }}
                    </p>
                    <PhoneActions :phone-number="booking.client_phone" @copied="showCopiedMessage" @error="handleError" />
                </div>

                <div v-if="booking.isExpanded" class="booking-details">
                    <div class="details-section">
                        <p>
                            <strong>Название мероприятия:</strong>
                            <span>{{ booking.event_name || 'Не указано' }}</span>
                        </p>
                        <p>
                            <strong>Имя клиента:</strong>
                            <span>{{ booking.client_name }}</span>
                        </p>
                        <p>
                            <strong>Телефон:</strong>
                            <span>{{ booking.client_phone }}</span>
                        </p>
                        <p>
                            <strong>Email:</strong>
                            <span>{{ booking.client_email || 'Не указан' }}</span>
                        </p>
                        <p>
                            <strong>Дата:</strong>
                            <span>{{ formatDate(booking.date) }}</span>
                        </p>
                        <p>
                            <strong>Время:</strong>
                            <span>{{ formatTime(booking.time) }}</span>
                        </p>
                        <p>
                            <strong>Длительность:</strong>
                            <span>{{ booking.duration_hours }} часов</span>
                        </p>
                        <p>
                            <strong>Количество гостей:</strong>
                            <span>{{ booking.number_of_people }} человек</span>
                        </p>
                        <p v-if="booking.hall_data || booking.section_name || booking.hall_info">
                            <strong>Зал:</strong>
                            <span>{{ booking.hall_data?.name || booking.section_name || booking.hall_info }}</span>
                        </p>
                        <p v-if="booking.table_info">
                            <strong>Стол(ы):</strong>
                            <span>{{ booking.table_info }}</span>
                        </p>
                        <p v-if="booking.external_number">
                            <strong>№ в iiko:</strong>
                            <span>{{ booking.external_number }}</span>
                        </p>
                        <p v-if="booking.iiko_status">
                            <strong>Статус в iiko:</strong>
                            <span>{{ booking.iiko_status }}</span>
                        </p>
                        <p v-if="booking.cancel_reason">
                            <strong>Причина отмены:</strong>
                            <span>{{ booking.cancel_reason }}</span>
                        </p>
                        <p>
                            <strong>Комментарий:</strong>
                            <span>{{ booking.client_comment || 'Нет комментария' }}</span>
                        </p>
                    </div>
                    <BookingItemsBlock :items="booking.items" />
                    <div class="price-section">
                        <p>
                            <strong>Цена за гостя:</strong>
                            <span>{{ formatPrice(booking.price_per_visitor) }}</span>
                        </p>
                        <p>
                            <strong>Предоплата:</strong>
                            <span>{{ formatPrice(booking.prepayment) }}</span>
                        </p>
                        <p>
                            <strong>Сумма без скидки:</strong>
                            <span>{{ formatPrice(booking.total_price) }}</span>
                        </p>
                        <p>
                            <strong>Тип скидки:</strong>
                            <span>{{ booking.discount_type === 'percent' ? 'Скидка в %' : 'Фиксированная скидка' }}</span>
                        </p>
                        <p>
                            <strong>Размер скидки:</strong>
                            <span>{{ booking.discount }}</span>
                        </p>
                        <p>
                            <strong>Сумма скидки:</strong>
                            <span>{{ Number(booking.discount) === 0 ? 0 : formatPrice((booking.total_price || 0) - (booking.final_price || 0)) }}</span>
                        </p>
                        <p>
                            <strong>Сумма со скидкой:</strong>
                            <span>{{ formatPrice(booking.final_price) }}</span>
                        </p>
                        <p>
                            <strong>Остаток суммы к оплате:</strong>
                            <span>{{ formatPrice(booking.remaining_payment) }}</span>
                        </p>
                    </div>
                </div>

                <div class="booking-actions" @click.stop>
                    <button class="action-button expand action-button-icon" @click="toggleBookingDetails(booking)">
                        <i class="fas fa-chevron-down"></i>
                    </button>
                    <template v-if="isAdmin && booking.event_status !== 'cancelled' && booking.can_edit !== false">
                        <button class="action-button edit action-button-icon" @click="editBooking(booking)">
                            <i class="fas fa-edit"></i>
                        </button>
                        <button v-if="booking.event_status !== 'cancelled'" class="action-button cancel action-button-icon" @click="showCancelConfirmation(booking.id)">
                            <i class="fas fa-ban"></i>
                        </button>
                    </template>
                    <button v-if="booking.event_status === 'not_confirmed' && (isAdmin || isAssistant) && booking.event_status !== 'cancelled'" 
                        class="action-button confirm action-button-icon"
                        @click="showConfirmationForm(booking)">
                        <i class="fas fa-check"></i>
                    </button>
                    <button v-if="(isAssistant || isAdmin) && booking.event_status !== 'cancelled' && booking.can_edit !== false" class="action-button prepayment action-button-icon" @click="openPrepaymentModal(booking)">
                        <i class="fas fa-money-bill-wave"></i>
                    </button>
                </div>
            </div>
        </div>
        <div v-else class="no-bookings">Заявок нет.</div>

        <!-- Используем новый компонент для подтверждения и удаления -->
        <BookingConfirmation
            :confirmation-booking="confirmationBooking"
            :show-delete-modal="showDeleteModal"
            :booking-to-delete="bookingToDelete"
            :user-role="userRole"
            @close-confirmation="closeConfirmationForm"
            @close-delete="cancelDelete"
            @booking-confirmed="onBookingConfirmed"
            @booking-deleted="onBookingDeleted"
            @booking-updated="fetchBookings"
            @error="handleError"
        />

        <!-- Заменяем старое модальное окно отмены на новый компонент -->
        <BookingCancellation
            :show="showCancelConfirmModal"
            :booking-id="bookingToCancel"
            @close="closeCancelConfirmation"
            @booking-cancelled="onBookingCancelled"
            @error="handleError"
        />

        <!-- Добавляем компонент уведомления -->
        <Transition name="fade">
            <div v-if="showSuccessMessage" class="success-message">
                {{ successMessage }}
            </div>
        </Transition>
        <PrepaymentModal
            :show="showPrepaymentModal"
            :booking="prepaymentBooking"
            @close="closePrepaymentModal"
            @success="onPrepaymentSuccess"
        />
    </div>
</template>

<script>
import BookingForm from '../components/BookingForm.vue'
import BookingConfirmation from '../components/BookingConfirmation.vue'
import BookingCancellation from '../components/BookingCancellation.vue'
import PhoneActions from '../components/PhoneActions.vue'
import PrepaymentModal from '../components/PrepaymentModal.vue'
import BookingItemsBlock from '../modules/iiko/BookingItemsBlock.vue'
import IikoEditPolicyToggle from '../modules/iiko/IikoEditPolicyToggle.vue'
import axios from '../plugins/axios'
import { useRouter } from 'vue-router'

export default {
    name: 'BookingsList',
    components: {
        BookingForm,
        BookingConfirmation,
        BookingCancellation,
        PhoneActions,
        PrepaymentModal,
        BookingItemsBlock,
        IikoEditPolicyToggle
    },
    setup() {
        const router = useRouter()
        return { router }
    },
    data() {
        return {
            bookings: [],
            loading: false,
            error: null,
            showForm: false,
            cafes: [],
            isEditing: false,
            editingBooking: null,
            isAdmin: false,
            isAssistant: false,
            isSuperAdmin: false,
            selectedCafeId: null,
            selectedHallId: null,
            confirmationBooking: null,
            showDeleteModal: false,
            bookingToDelete: null,
            userRole: null,
            showCancelConfirmModal: false,
            bookingToCancel: null,
            showSuccessMessage: false,
            successMessage: '',
            showPrepaymentModal: false,
            prepaymentBooking: null,
        }
    },
    async created() {
        await this.fetchUserRole();
        await this.fetchBookings()
        await this.fetchCafes()
    },
    computed: {
        activeIikoCafe() {
            if (this.isSuperAdmin) {
                if (this.selectedCafeId === null) return null;
                const cafe = this.cafes.find(c => c.id === this.selectedCafeId);
                return cafe && cafe.iiko_enabled ? cafe : null;
            }
            const ownCafe = this.cafes[0];
            return ownCafe && ownCafe.iiko_enabled ? ownCafe : null;
        },
        availableHalls() {
            let cafe = null;
            if (this.isSuperAdmin) {
                if (this.selectedCafeId !== null) {
                    cafe = this.cafes.find(c => c.id === this.selectedCafeId);
                } else if (this.cafes.length === 1) {
                    cafe = this.cafes[0];
                }
            } else {
                cafe = this.cafes[0];
            }
            if (!cafe || !Array.isArray(cafe.halls)) return [];
            return cafe.halls.filter(h => h.is_active);
        },
        visibleBookings() {
            const now = new Date();
            now.setHours(0, 0, 0, 0);

            return this.bookings
                .filter(booking => {
                    // Фильтрация по кафе для суперадмина
                    if (this.isSuperAdmin && this.selectedCafeId !== null) {
                        // Используем новую структуру данных кафе
                        if (!booking.cafe || booking.cafe.id !== this.selectedCafeId) {
                            return false;
                        }
                    }

                    if (this.selectedHallId !== null && booking.hall !== this.selectedHallId) {
                        return false;
                    }

                    // Не показываем отмененные брони
                    if (booking.event_status === 'cancelled') {
                        return false;
                    }

                    const bookingDate = new Date(booking.date);
                    bookingDate.setHours(0, 0, 0, 0);
                    return bookingDate >= now;
                })
                .sort((a, b) => {
                    return new Date(a.date) - new Date(b.date);
                });
        }
    },
    methods: {
        async fetchBookings() {
            this.loading = true;
            this.error = null;
            try {
                const token = localStorage.getItem('access');
                if (!token) throw new Error('Не авторизован');

                const response = await axios.get('/api/bookings/', {
                    headers: {
                        Authorization: `Bearer ${token}`,
                    },
                });
                console.log('Структура данных бронирования:', response.data[0]); // Отладка структуры первой записи
                this.bookings = response.data;
            } catch (error) {
                this.error = error.message;
                console.error('Error fetching bookings:', error);
            } finally {
                this.loading = false;
            }
        },
        async fetchCafes() {
            try {
                const response = await axios.get('/api/cafes/');
                this.cafes = response.data;
                console.log('Полученные кафе:', this.cafes);
                // Не устанавливаем кафе по умолчанию, показываем все
            } catch (error) {
                console.error('Error fetching cafes:', error);
            }
        },
        async fetchUserRole() {
            try {
                const token = localStorage.getItem('access')
                const response = await axios.get('/api/user/', {
                    headers: {
                        Authorization: `Bearer ${token}`,
                    },
                })
                this.isAdmin = response.data.role === 'admin'
                this.isAssistant = response.data.role === 'assistant'
                this.isSuperAdmin = response.data.is_superuser
                this.userRole = response.data.role

                // Если суперадмин, загружаем список кафе
                if (this.isSuperAdmin) {
                    await this.fetchCafes()
                }
            } catch (error) {
                console.error('Error fetching user role:', error)
                this.isAdmin = false
                this.isAssistant = false
                this.isSuperAdmin = false
            }
        },
        toggleBookingDetails(booking) {
            booking.isExpanded = !booking.isExpanded
        },
        editBooking(booking) {
            this.isEditing = true
            this.editingBooking = { ...booking }
            this.showForm = true
        },
        closeForm() {
            this.showForm = false
            this.isEditing = false
            this.editingBooking = null
        },
        async onSubmitSuccess(data) {
            // Закрываем форму
            this.closeForm()
            
            // Обновляем список заявок с сервера
            await this.fetchBookings()
            
            // Показываем уведомление об успехе
            this.successMessage = this.isEditing ? 'Заявка успешно обновлена' : 'Заявка успешно создана'
            this.showSuccessMessage = true
            
            // Скрываем уведомление через 3 секунды
            setTimeout(() => {
                this.showSuccessMessage = false
                this.successMessage = ''
            }, 3000)
        },
        deleteBooking(bookingId) {
            if (!this.isAdmin) return;
            this.bookingToDelete = bookingId;
            this.showDeleteModal = true;
        },
        showConfirmationForm(booking) {
            if (!this.isAdmin && !this.isAssistant) {
                this.error = "Только администратор или ассистент могут подтверждать заявки";
                return;
            }
            if (booking.event_status === 'confirmed') {
                this.error = "Заявка уже подтверждена";
                return;
            }
            this.error = null;
            this.confirmationBooking = booking;
        },
        closeConfirmationForm() {
            this.confirmationBooking = null;
        },
        cancelDelete() {
            this.showDeleteModal = false;
            this.bookingToDelete = null;
        },
        onBookingConfirmed(bookingId) {
            const booking = this.bookings.find(b => b.id === bookingId);
            if (booking) {
                booking.event_status = 'confirmed';
            }
        },
        async onBookingDeleted(bookingId) {
            const booking = this.bookings.find(b => b.id === bookingId);
            if (booking) {
                booking.event_status = 'cancelled';
            }
        },
        handleError(message) {
            this.error = message;
        },
        formatPrice(price) {
            return `${price?.toLocaleString() || 0} ₸`
        },
        formatDate(date) {
            if (!date) return 'Нет данных'
            const [year, month, day] = date.split('-')
            return `${day}-${month}-${year}`
        },
        formatTime(time) {
            if (!time) return 'Нет данных'
            return time.slice(0, 5)
        },
        showCancelConfirmation(bookingId) {
            this.bookingToCancel = bookingId;
            this.showCancelConfirmModal = true;
        },
        closeCancelConfirmation() {
            this.showCancelConfirmModal = false;
            this.bookingToCancel = null;
        },
        onBookingCancelled(data) {
            const booking = this.bookings.find(b => b.id === data.id);
            if (booking) {
                booking.event_status = 'cancelled';
                booking.client_comment = data.client_comment;
                booking.modified_at = data.modified_at;
            }
            this.fetchBookings();
        },
        showCopiedMessage() {
            this.successMessage = 'Номер телефона скопирован'
            this.showSuccessMessage = true
            setTimeout(() => {
                this.showSuccessMessage = false
                this.successMessage = ''
            }, 3000)
        },
        openPrepaymentModal(booking) {
            this.prepaymentBooking = booking;
            this.showPrepaymentModal = true;
        },
        closePrepaymentModal() {
            this.showPrepaymentModal = false;
            this.prepaymentBooking = null;
        },
        async onPrepaymentSuccess() {
            this.showPrepaymentModal = false;
            this.prepaymentBooking = null;
            await this.fetchBookings();
        },
        async onIikoEditPolicyUpdated(newValue) {
            if (this.activeIikoCafe) {
                this.activeIikoCafe.iiko_allow_edit_imported = newValue;
            }
            await this.fetchBookings();
            this.successMessage = newValue
                ? 'Редактирование заявок из iiko разрешено'
                : 'Заявки из iiko переведены в режим только чтение';
            this.showSuccessMessage = true;
            setTimeout(() => {
                this.showSuccessMessage = false;
                this.successMessage = '';
            }, 3000);
        }
    }
}
</script>

<style scoped>
.bookings-container {
    max-width: 1200px;
    margin: 0 auto;
    padding: 20px;
    position: relative;
}

.create-button {
    position: fixed;
    bottom: 30px;
    right: 30px;
    width: 60px;
    height: 60px;
    border-radius: 50%;
    background-color: #4CAF50;
    color: white;
    border: none;
    box-shadow: 0 4px 8px rgba(0, 0, 0, 0.2);
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 24px;
    transition: transform 0.2s;
}

.create-button:hover {
    transform: scale(1.1);
}

.modal-overlay {
    position: fixed;
    top: 0;
    left: 0;
    right: 0;
    bottom: 0;
    background-color: rgba(0, 0, 0, 0.5);
    display: flex;
    justify-content: center;
    align-items: center;
    z-index: 1000;
}

.modal-content {
    background: white;
    border-radius: 8px;
    width: 90%;
    max-width: 400px;
    position: relative;
    padding: 0;
    box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
}

.modal-header {
    padding: 16px 20px;
    border-bottom: 1px solid #eee;
    display: flex;
    justify-content: space-between;
    align-items: center;
}

.modal-header h3 {
    margin: 0;
    font-size: 1.25rem;
    color: #2c3e50;
}

.close-button {
    background: none;
    border: none;
    font-size: 24px;
    cursor: pointer;
    color: #666;
    padding: 0;
    line-height: 1;
}

.close-button:hover {
    color: #333;
}

.confirmation-content {
    padding: 20px;
}

.confirmation-content p {
    margin: 0 0 20px;
    text-align: center;
    color: #2c3e50;
    font-size: 1rem;
}

.warning-text {
    color: #dc3545;
    font-size: 0.9rem;
    text-align: center;
    margin-bottom: 20px;
}

.confirmation-actions {
    display: flex;
    justify-content: center;
    gap: 12px;
    margin-top: 20px;
}

.modal-button {
    padding: 8px 20px;
    border: none;
    border-radius: 4px;
    font-size: 14px;
    font-weight: 500;
    cursor: pointer;
    transition: background-color 0.2s;
}

.modal-button i {
    margin-right: 8px;
}

.modal-button.confirm {
    background-color: #dc3545;
    color: white;
}

.modal-button.confirm:hover {
    background-color: #c82333;
}

.modal-button.cancel {
    background-color: #6c757d;
    color: white;
}

.modal-button.cancel:hover {
    background-color: #5a6268;
}

.bookings-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
    gap: 20px;
    margin-top: 20px;
}

.booking-card {
    background: white;
    border-radius: 8px;
    padding: 20px;
    box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
    transition: all 0.2s ease;
    cursor: pointer;
}

.booking-card:hover {
    transform: translateY(-2px);
    box-shadow: 0 4px 8px rgba(0, 0, 0, 0.15);
}

.booking-card .booking-actions {
    cursor: default;
}

.booking-header {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    margin-bottom: 15px;
    cursor: pointer;
    padding: 5px;
    border-radius: 4px;
    transition: background-color 0.2s;
}

.booking-header:hover {
    background-color: #f5f5f5;
}

.booking-title {
    display: flex;
    flex-direction: column;
    gap: 4px;
}

.booking-title h3 {
    margin: 0;
    font-size: 20px;
    color: #333;
    font-weight: bold;
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
}

.iiko-source-badge {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 11px;
    font-weight: 600;
    padding: 2px 7px;
    border-radius: 999px;
    background: #e0f2fe;
    color: #0369a1;
}

.booking-date {
    font-size: 16px;
    color: #333;
    font-weight: 600;
}

.booking-id {
    display: none;
}

.status-badge {
    padding: 4px 8px;
    border-radius: 12px;
    font-size: 12px;
    font-weight: bold;
}

.status-badge.confirmed {
    background-color: #4CAF50;
    color: white;
}

.status-badge.not_confirmed {
    background-color: #FFC107;
    color: black;
}

.booking-main-info {
    margin-bottom: 15px;
    display: flex;
    align-items: center;
    gap: 20px;
    padding: 10px 0;
}

.booking-main-info p {
    margin: 0;
    display: flex;
    align-items: center;
    gap: 8px;
    color: #475569;
    font-size: 0.95rem;
}

.booking-main-info p i {
    width: 20px;
    text-align: center;
    color: #64748b;
    font-size: 1rem;
}

.booking-details {
    padding: 16px;
    background: #f8fafc;
    border-radius: 8px;
    margin-top: 15px;
    border: 1px solid #e2e8f0;
}

.details-section,
.price-section {
    margin-bottom: 15px;
}

.details-section p,
.price-section p {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 8px 0;
    margin: 0;
    border-bottom: 1px solid #e9ecef;
    color: #475569;
}

.details-section p:last-child,
.price-section p:last-child {
    border-bottom: none;
}

.details-section p strong,
.price-section p strong {
    color: #2c3e50;
    font-weight: 500;
    min-width: 140px;
}

.price-section p:last-child {
    color: #2196F3;
    font-weight: 600;
}

.price-section p:last-child strong {
    color: #2196F3;
}

.booking-actions {
    display: flex;
    gap: 8px;
    margin-top: 16px;
    flex-wrap: wrap;
}

.booking-actions .action-button {
    padding: 6px 12px;
    border: none;
    border-radius: 6px;
    cursor: pointer;
    transition: all 0.2s ease;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    flex: 1;
    min-width: 90px;
    font-size: 0.85rem;
    box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
}

.booking-actions .action-button:hover {
    transform: translateY(-1px);
    box-shadow: 0 4px 6px rgba(0, 0, 0, 0.15);
}

.booking-actions .action-button:active {
    transform: translateY(0);
    box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
}

.booking-actions .action-button.expand {
    background-color: #2196F3;
    color: white;
}

.booking-actions .action-button.expand:hover {
    background-color: #1976D2;
}

.booking-actions .action-button.edit {
    background-color: #FFC107;
    color: black;
}

.booking-actions .action-button.edit:hover {
    background-color: #FFA000;
}

.booking-actions .action-button.confirm {
    background-color: #4CAF50;
    color: white;
}

.booking-actions .action-button.confirm:hover {
    background-color: #388E3C;
}

.booking-actions .action-button.cancel {
    background-color: #F44336;
    color: white;
}

.booking-actions .action-button.cancel:hover {
    background-color: #D32F2F;
}

.error {
    color: #F44336;
    padding: 10px;
    margin: 10px 0;
    border-radius: 4px;
    background-color: #ffebee;
}

.loading {
    text-align: center;
    padding: 20px;
    color: #666;
}

.no-bookings {
    text-align: center;
    padding: 40px;
    color: #666;
    background: #f5f5f5;
    border-radius: 8px;
}

.page-title {
    color: #333;
    margin-bottom: 30px;
    font-size: 24px;
}

/* Стили для формы */
.booking-form {
    display: grid;
    gap: 15px;
}

.booking-form label {
    display: flex;
    flex-direction: column;
    gap: 5px;
}

.booking-form input,
.booking-form select,
.booking-form textarea {
    padding: 8px;
    border: 1px solid #ddd;
    border-radius: 4px;
    font-size: 14px;
}

.booking-form input:focus,
.booking-form select:focus,
.booking-form textarea:focus {
    border-color: #2196F3;
    outline: none;
}

.confirmation-modal {
    max-width: 400px;
    text-align: center;
}

.confirmation-content {
    padding: 20px 0;
}

.confirmation-step {
    display: flex;
    flex-direction: column;
    gap: 20px;
}

.confirmation-description {
    font-size: 16px;
    color: #333;
    margin: 20px 0;
}

.confirmation-methods {
    display: flex;
    gap: 20px;
    margin-bottom: 20px;
}

.method-option {
    display: flex;
    align-items: center;
    gap: 8px;
    cursor: pointer;
}

.method-label {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 16px;
}

.method-label i {
    font-size: 18px;
    color: #666;
}

.code-input-container {
    margin: 20px 0;
}

.code-input {
    width: 100%;
    padding: 12px;
    font-size: 18px;
    text-align: center;
    letter-spacing: 4px;
    border: 2px solid #ddd;
    border-radius: 8px;
    transition: border-color 0.2s;
}

.code-input:focus {
    border-color: #2196F3;
    outline: none;
}

.confirmation-actions {
    display: flex;
    gap: 10px;
    justify-content: center;
    margin-top: 20px;
}

.action-button.cancel {
    background-color: #9e9e9e;
    color: white;
}

.action-button.cancel:hover {
    background-color: #757575;
}

.action-button.confirm {
    background-color: #4CAF50;
    color: white;
}

.action-button.confirm:hover {
    background-color: #388E3C;
}

.action-button i {
    margin-right: 8px;
}

.form-totals {
    margin-top: 15px;
    padding: 10px;
    background-color: #f5f5f5;
    border-radius: 8px;
    font-size: 14px;
}

.total-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 4px 0;
    font-weight: 600;
}

.total-row span:first-child {
    font-size: 16px;
    font-weight: 600;
}

.total-row span:last-child {
    font-size: 16px;
    font-weight: 700;
}

.total-row:first-child {
    border-bottom: 1px solid #ddd;
    margin-bottom: 4px;
    padding-bottom: 6px;
}

.total-row:last-child {
    color: #4CAF50;
    font-size: 18px;
}

.total-row:last-child span {
    font-size: 18px;
    font-weight: 700;
}

.booking-form button[type="submit"] {
    height: 48px;
    background-color: #4CAF50;
    color: white;
    border: none;
    border-radius: 6px;
    font-size: 16px;
    font-weight: 500;
    cursor: pointer;
    transition: background-color 0.2s;
}

.booking-form button[type="submit"]:hover {
    background-color: #388E3C;
}

.booking-form button[type="submit"]:disabled {
    background-color: #9e9e9e;
    cursor: not-allowed;
}

.page-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 30px;
}

.logout-button {
    background-color: #f44336;
    color: white;
    padding: 10px 20px;
    border: none;
    border-radius: 6px;
    cursor: pointer;
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 16px;
    transition: background-color 0.2s;
}

.logout-button:hover {
    background-color: #d32f2f;
}

.logout-button i {
    font-size: 18px;
}

.header-actions {
    display: flex;
    align-items: center;
    gap: 1rem;
}

.cafe-selector {
    min-width: 200px;
}

.cafe-select {
    width: 100%;
    padding: 8px 12px;
    border: 1px solid #ddd;
    border-radius: 6px;
    font-size: 14px;
    color: #333;
    background-color: white;
    cursor: pointer;
    transition: border-color 0.2s, box-shadow 0.2s;
}

.cafe-select:focus {
    outline: none;
    border-color: #2196F3;
    box-shadow: 0 0 0 2px rgba(33, 150, 243, 0.1);
}

.cafe-select:hover {
    border-color: #2196F3;
}

@media (max-width: 768px) {
    .bookings-container {
        padding: 10px;
    }

    .bookings-grid {
        grid-template-columns: 1fr;
        gap: 15px;
    }

    .booking-card {
        padding: 15px;
    }

    .booking-header {
        flex-direction: column;
        gap: 10px;
    }

    .booking-title h3 {
        font-size: 20px;
    }

    .status-badge {
        align-self: flex-start;
    }

    .booking-main-info {
        flex-direction: column;
        align-items: flex-start;
        gap: 10px;
        padding: 5px 0;
    }

    .booking-main-info p {
        font-size: 14px;
    }

    .booking-main-info p i {
        width: 16px;
    }

    .booking-details {
        padding: 12px;
    }

    .details-section p,
    .price-section p {
        flex-direction: column;
        align-items: flex-start;
        gap: 4px;
    }

    .details-section p strong,
    .price-section p strong {
        min-width: auto;
    }

    .booking-actions {
        flex-direction: column;
    }

    .booking-actions .action-button {
        width: 100%;
    }

    .create-button {
        width: 50px;
        height: 50px;
        bottom: 20px;
        right: 20px;
        font-size: 20px;
    }

    .modal-content {
        width: 95%;
        padding: 15px;
        margin: 10px;
    }

    .booking-form {
        gap: 10px;
    }

    .booking-form label {
        font-size: 14px;
    }

    .booking-form input,
    .booking-form select,
    .booking-form textarea {
        padding: 10px;
        font-size: 14px;
    }

    .confirmation-methods {
        flex-direction: column;
        gap: 10px;
    }

    .method-option {
        padding: 10px;
        border: 1px solid #ddd;
        border-radius: 4px;
    }

    .confirmation-actions {
        flex-direction: column;
    }

    .confirmation-actions .action-button {
        width: 100%;
    }

    .confirmation-modal {
        width: 90%;
        max-width: 350px;
    }

    .confirmation-description {
        font-size: 15px;
        margin: 15px 0;
    }

    .header-actions {
        flex-direction: column;
        gap: 0.5rem;
    }

    .cafe-selector {
        width: 100%;
    }
}

@media (max-width: 480px) {
    .booking-card {
        padding: 12px;
    }
    .booking-title h3 {
        font-size: 18px;
    }
    .booking-main-info p {
        font-size: 13px;
    }
    .action-button {
        font-size: 13px;
    }
    .create-button {
        width: 45px;
        height: 45px;
        font-size: 18px;
    }
    .booking-actions {
        flex-direction: row !important;
        flex-wrap: nowrap !important;
        overflow-x: auto;
        gap: 6px;
        margin-top: 10px;
        padding-bottom: 2px;
        -webkit-overflow-scrolling: touch;
    }
    .action-button-icon {
        min-width: 38px !important;
        min-height: 38px !important;
        width: 38px !important;
        height: 38px !important;
        font-size: 1.1rem !important;
    }
    .action-button-icon i {
        font-size: 1.2em !important;
    }
}

.success-message {
    position: fixed;
    top: 20px;
    right: 20px;
    background-color: #4CAF50;
    color: white;
    padding: 15px 25px;
    border-radius: 4px;
    box-shadow: 0 2px 5px rgba(0,0,0,0.2);
    z-index: 1000;
}

.fade-enter-active,
.fade-leave-active {
    transition: all 0.3s ease;
}

.fade-enter-from,
.fade-leave-to {
    opacity: 0;
    transform: translateX(30px);
}

.hall-pill-inline {
    display: inline-flex !important;
    align-items: center;
    gap: 0.4rem;
    font-weight: 600;
}

.hall-dot-sm {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    flex-shrink: 0;
    display: inline-block;
}
</style>
