<template>
    <div class="modal-overlay">
        <div class="modal-content">
            <div class="modal-header">
                <h3>{{ isEditing ? 'Редактирование заявки' : 'Создание заявки' }}</h3>
                <button class="close-button" @click="closeForm">&times;</button>
            </div>
            <form @submit.prevent="submitForm" class="booking-form">
                <label for="cafe">Выберите заведение (банкетный зал, ресторан, кафе):</label>
                <select v-model="formData.cafe" required>
                    <option disabled value="">Выберите заведение</option>
                    <option v-for="cafe in cafes" :key="cafe.id" :value="cafe.id">
                        {{ cafe.name }}
                    </option>
                </select>
                <label v-if="availableHalls.length">
                    Банкетный зал:
                    <select v-model="formData.hall">
                        <option value="">— Не выбран —</option>
                        <option v-for="hall in availableHalls" :key="hall.id" :value="hall.id">
                            {{ hall.name }}{{ hall.capacity ? ` (до ${hall.capacity} чел.)` : '' }}
                        </option>
                    </select>
                </label>
                <label>
                    Имя клиента:
                    <input v-model="formData.client_name" type="text" required />
                </label>

                <label>
                    Название мероприятия:
                    <input v-model="formData.event_name" type="text" required />
                </label>

                <label>
                    Телефон клиента:
                    <input v-model="formData.client_phone" type="tel" required pattern="^\+?\d{10,15}$"
                        placeholder="+77081234567" />
                </label>

                <div class="form-group">
                    <label for="booking-date">Дата бронирования</label>
                    <input
                        type="date"
                        id="booking-date"
                        v-model="formData.date"
                        required
                        :min="minDate"
                        :max="maxDate"
                    >
                </div>

                <div class="form-group">
                    <label for="booking-time">Время начала</label>
                    <input
                        type="time"
                        id="booking-time"
                        v-model="formData.time"
                        required
                        step="1800"
                    >
                </div>

                <label>
                    Email клиента:
                    <input v-model="formData.client_email" type="email" />
                </label>

                <label>
                    Комментарий:
                    <textarea v-model="formData.client_comment"></textarea>
                </label>

                <label>
                    Длительность (часы):
                    <input v-model.number="formData.duration_hours" type="number" required min="1" />
                </label>

                <label>
                    Кол-во людей:
                    <input v-model.number="formData.number_of_people" type="number" required min="1" @input="calculateTotals" />
                </label>

                <label>
                    Цена за посетителя:
                    <input 
                        v-model="formData.price_per_visitor" 
                        type="text" 
                        name="price_per_visitor"
                        required 
                        min="0"
                        @input="formatInputPrice($event); calculateTotals()"
                        pattern="[0-9\s]*" />
                </label>

                <label>
                    Предоплата:
                    <input 
                        v-model="formData.prepayment" 
                        type="text" 
                        name="prepayment"
                        required 
                        min="0"
                        @input="formatInputPrice($event); calculateTotals()"
                        pattern="[0-9\s]*" />
                </label>

                <label>
                    Тип скидки:
                    <select v-model="formData.discount_type" @change="calculateTotals">
                        <option value="percent">Скидка в %</option>
                        <option value="fixed">Фиксированная скидка</option>
                    </select>
                </label>
                <label>
                    Скидка:
                    <input v-model.number="formData.discount" type="number" min="0" @input="calculateTotals" />
                </label>

                <div class="form-totals">
                    <div class="total-row">
                        <span>Сумма без скидки:</span>
                        <span>{{ formatPrice(formData.total_price) }}</span>
                    </div>
                    <div class="total-row">
                        <span>Скидка:</span>
                        <span>{{ formatPrice(discountAmount) }}</span>
                    </div>
                    <div class="total-row">
                        <span>Сумма со скидкой:</span>
                        <span>{{ formatPrice(totalWithDiscount) }}</span>
                    </div>
                    <div class="total-row">
                        <span>Остаток суммы к оплате:</span>
                        <span>{{ formatPrice(formData.final_price) }}</span>
                    </div>
                </div>

                <button type="submit" :disabled="loading">
                    {{ loading ? (isEditing ? 'Сохранение...' : 'Создание...') : (isEditing ? 'Сохранить' : 'Создать') }}
                </button>
            </form>
            <div v-if="error" class="error">{{ error }}</div>
        </div>
    </div>
</template>

<script>
import axios from '../plugins/axios'
import { format, parseISO } from 'date-fns'

export default {
    name: 'BookingForm',
    props: {
        initialDate: {
            type: [Date, String],
            required: true
        },
        selectedTime: {
            type: String,
            default: '10:00'
        },
        editingBooking: {
            type: Object,
            default: null
        },
        isEditing: {
            type: Boolean,
            default: false
        }
    },
    data() {
        return {
            formData: {
                cafe: '',
                hall: '',
                client_name: '',
                client_phone: '',
                client_email: '',
                client_comment: '',
                date: '',
                time: '',
                duration_hours: 2,
                number_of_people: 1,
                price_per_visitor: '',
                prepayment: '',
                total_price: 0,
                final_price: 0,
                event_name: '',
                event_status: 'not_confirmed',
                discount_type: 'percent',
                discount: 0,
            },
            cafes: [],
            loading: false,
            error: null,
            userRole: null,
            userCafeId: null,
            minDate: format(new Date(), 'yyyy-MM-dd'),
            maxDate: format(new Date(new Date().setFullYear(new Date().getFullYear() + 2)), 'yyyy-MM-dd'),
            isScrolled: false
        }
    },
    async created() {
        try {
            console.log('Starting form initialization...');
            
            // Инициализация данных пользователя
            await this.fetchUserRole();
            await this.fetchCafes();

            // Инициализация формы для нового бронирования
            if (!this.isEditing) {
                const formattedDate = format(
                    typeof this.initialDate === 'string' ? 
                    parseISO(this.initialDate) : 
                    this.initialDate,
                    'yyyy-MM-dd'
                );

                this.formData = {
                    ...this.formData,
                    date: formattedDate,
                    time: this.selectedTime || '10:00',
                    cafe: this.userCafeId ? this.userCafeId.toString() : 
                          this.cafes.length > 0 ? this.cafes[0].id.toString() : '',
                };
            }

            console.log('Form initialized with data:', this.formData);
        } catch (error) {
            console.error('Error during form initialization:', error);
            this.error = 'Ошибка при инициализации формы';
        }
    },
    watch: {
        editingBooking: {
            immediate: true,
            handler(newVal) {
                if (newVal && this.isEditing) {
                    try {
                        console.log('Initializing form with editing data:', newVal);
                        
                        // Форматируем числовые значения для отображения
                        const formattedPricePerVisitor = newVal.price_per_visitor ? 
                            String(newVal.price_per_visitor).replace(/\B(?=(\d{3})+(?!\d))/g, ' ') : '';
                        const formattedPrepayment = newVal.prepayment ? 
                            String(newVal.prepayment).replace(/\B(?=(\d{3})+(?!\d))/g, ' ') : '';

                        // Обработка даты
                        let formattedDate = newVal.date;
                        if (formattedDate) {
                            try {
                                const dateObj = parseISO(newVal.date);
                                formattedDate = format(dateObj, 'yyyy-MM-dd');
                            } catch (error) {
                                console.error('Error parsing date:', error);
                                formattedDate = newVal.date;
                            }
                        }

                        // Создаем новый объект с данными для формы
                        this.formData = {
                            cafe: newVal.cafe?.id?.toString() || '',
                            hall: newVal.hall || newVal.hall_data?.id || '',
                            client_name: newVal.client_name || '',
                            client_phone: newVal.client_phone || '',
                            client_email: newVal.client_email || '',
                            client_comment: newVal.client_comment || '',
                            date: formattedDate || '',
                            time: newVal.time || '',
                            duration_hours: newVal.duration_hours || 2,
                            number_of_people: newVal.number_of_people || 1,
                            price_per_visitor: formattedPricePerVisitor,
                            prepayment: formattedPrepayment,
                            total_price: newVal.total_price || 0,
                            final_price: newVal.final_price || 0,
                            event_name: newVal.event_name || '',
                            event_status: newVal.event_status || 'not_confirmed',
                            assistant_name: newVal.assistant_name || '',
                            modified_at: newVal.modified_at || null,
                            created_at: newVal.created_at || null
                        };

                        console.log('Form data initialized:', this.formData);

                        // Пересчитываем итоговые суммы
                        this.$nextTick(() => {
                            this.calculateTotals();
                        });
                    } catch (error) {
                        console.error('Error in editingBooking handler:', error);
                        this.error = 'Ошибка при инициализации формы';
                    }
                }
            }
        },
        initialDate: {
            immediate: true,
            handler(newDate) {
                if (newDate && !this.isEditing) {
                    try {
                        this.formData.date = this.formatDate(
                            typeof newDate === 'string' ? parseISO(newDate) : newDate
                        );
                    } catch (error) {
                        console.error('Error formatting initial date:', error);
                        this.formData.date = '';
                    }
                }
            }
        },
        selectedTime: {
            immediate: true,
            handler(newTime) {
                if (newTime) {
                    this.formData.time = newTime
                }
            }
        },
        'formData.number_of_people'() {
            this.calculateTotals()
        },
        'formData.price_per_visitor'() {
            this.calculateTotals()
        },
        'formData.prepayment'() {
            this.calculateTotals()
        },
        'formData.discount_type'() {
            this.calculateTotals()
        },
        'formData.discount'() {
            this.calculateTotals()
        },
        'formData.cafe'(newCafeId, oldCafeId) {
            if (oldCafeId && String(newCafeId) !== String(oldCafeId)) {
                const validIds = new Set(this.availableHalls.map(h => String(h.id)))
                if (this.formData.hall && !validIds.has(String(this.formData.hall))) {
                    this.formData.hall = ''
                }
            }
        }
    },
    computed: {
        availableHalls() {
            if (!this.formData.cafe) return []
            const cafe = this.cafes.find(c => String(c.id) === String(this.formData.cafe))
            if (!cafe || !Array.isArray(cafe.halls)) return []
            return cafe.halls.filter(h => h.is_active || String(h.id) === String(this.formData.hall))
        },
        discountAmount() {
            const total = parseInt(this.formData.total_price) || 0;
            if (this.formData.discount_type === 'percent') {
                return Math.round(total * (this.formData.discount || 0) / 100);
            } else {
                return parseInt(this.formData.discount) || 0;
            }
        },
        totalWithDiscount() {
            const total = parseInt(this.formData.total_price) || 0;
            return total - this.discountAmount;
        }
    },
    mounted() {
        const modalContent = this.$el.querySelector('.modal-content');
        if (modalContent) {
            modalContent.addEventListener('scroll', this.handleScroll);
        }
    },
    beforeDestroy() {
        const modalContent = this.$el.querySelector('.modal-content');
        if (modalContent) {
            modalContent.removeEventListener('scroll', this.handleScroll);
        }
    },
    methods: {
        handleScroll(event) {
            const { scrollTop } = event.target;
            if (scrollTop > 0 && !this.isScrolled) {
                event.target.classList.add('scrolled');
                this.isScrolled = true;
            } else if (scrollTop === 0 && this.isScrolled) {
                event.target.classList.remove('scrolled');
                this.isScrolled = false;
            }
        },
        async fetchUserRole() {
            try {
                console.log('Fetching user role...');
                const token = localStorage.getItem('access');
                if (!token) {
                    throw new Error('Отсутствует токен авторизации');
                }

                const response = await axios.get('/api/user/', {
                    headers: {
                        Authorization: `Bearer ${token}`,
                    },
                });

                console.log('User data received:', response.data);
                
                this.userRole = response.data.role || 'user';
                this.userCafeId = response.data.cafe?.id || null;

                if (this.userRole !== 'superadmin' && !this.userCafeId && response.data.cafes?.length > 0) {
                    this.userCafeId = response.data.cafes[0].id;
                }

                if (this.userCafeId) {
                    this.formData.cafe = this.userCafeId.toString();
                }

                console.log('User role initialized:', {
                    role: this.userRole,
                    cafeId: this.userCafeId
                });
            } catch (error) {
                console.error('Error in fetchUserRole:', error);
                throw new Error(`Ошибка получения данных пользователя: ${error.message}`);
            }
        },
        async fetchCafes() {
            try {
                console.log('Fetching cafes...');
                const token = localStorage.getItem('access');
                if (!token) {
                    throw new Error('Отсутствует токен авторизации');
                }

                const response = await axios.get('/api/cafes/', {
                    headers: {
                        Authorization: `Bearer ${token}`,
                    },
                });

                this.cafes = response.data;
                console.log('Cafes loaded:', this.cafes);

                // Если нет выбранного кафе, но есть доступные кафе
                if (!this.formData.cafe && this.cafes.length > 0) {
                    if (this.userRole !== 'superadmin') {
                        // Для не-суперадмина используем либо его кафе, либо первое доступное
                        const userCafe = this.cafes.find(cafe => cafe.id === this.userCafeId);
                        if (userCafe) {
                            this.formData.cafe = userCafe.id.toString();
                        } else {
                            this.formData.cafe = this.cafes[0].id.toString();
                        }
                    } else {
                        // Для суперадмина просто берем первое кафе из списка
                        this.formData.cafe = this.cafes[0].id.toString();
                    }
                }

                console.log('Cafe selection completed:', {
                    selectedCafe: this.formData.cafe,
                    availableCafes: this.cafes.length
                });
            } catch (error) {
                console.error('Error in fetchCafes:', error);
                throw new Error(`Ошибка загрузки списка заведений: ${error.message}`);
            }
        },
        async submitForm() {
            try {
                this.loading = true;
                this.error = null;

                const formDataToSend = {
                    ...this.formData,
                    price_per_visitor: parseInt(String(this.formData.price_per_visitor || '0').replace(/\s/g, '')) || 0,
                    prepayment: parseInt(String(this.formData.prepayment || '0').replace(/\s/g, '')) || 0,
                    number_of_people: parseInt(this.formData.number_of_people) || 1,
                    duration_hours: parseInt(this.formData.duration_hours) || 2,
                    cafe: parseInt(this.formData.cafe),
                    hall: this.formData.hall ? parseInt(this.formData.hall) : null,
                    client_name: this.formData.client_name.trim(),
                    client_phone: this.formData.client_phone.trim(),
                    event_name: this.formData.event_name.trim(),
                    date: this.formData.date,
                    time: this.formData.time,
                    client_email: this.formData.client_email?.trim() || '',
                    client_comment: this.formData.client_comment?.trim() || '',
                    event_status: this.formData.event_status || 'not_confirmed'
                };

                // discount всегда число
                if (this.formData.discount === '' || this.formData.discount === null || typeof this.formData.discount === 'undefined' || isNaN(this.formData.discount)) {
                    this.formData.discount = 0;
                }

                // Удаляем поля, которые не должны быть отправлены на сервер
                delete formDataToSend.final_price;
                delete formDataToSend.total_price;
                delete formDataToSend.assistant_name;
                delete formDataToSend.modified_at;
                delete formDataToSend.created_at;

                console.log('Отправляемые данные:', formDataToSend);

                const requiredFields = {
                    client_name: 'Имя клиента',
                    client_phone: 'Телефон клиента',
                    event_name: 'Название мероприятия',
                    date: 'Дата',
                    time: 'Время',
                    cafe: 'Заведение'
                };

                const missingFields = [];
                for (const [field, label] of Object.entries(requiredFields)) {
                    if (!formDataToSend[field]) {
                        missingFields.push(label);
                    }
                }

                if (missingFields.length > 0) {
                    throw new Error(`Пожалуйста, заполните следующие поля: ${missingFields.join(', ')}`);
                }

                const numericValidation = {
                    number_of_people: { min: 1, label: 'Количество людей' },
                    duration_hours: { min: 1, label: 'Длительность' },
                    price_per_visitor: { min: 0, label: 'Цена за посетителя' },
                    prepayment: { min: 0, label: 'Предоплата' },
                    discount: { min: 0, label: 'Скидка' }
                };

                const invalidFields = [];
                for (const [field, rules] of Object.entries(numericValidation)) {
                    if (formDataToSend[field] < rules.min) {
                        invalidFields.push(`${rules.label} (минимум: ${rules.min})`);
                    }
                }

                if (invalidFields.length > 0) {
                    throw new Error(`Некорректные значения в полях: ${invalidFields.join(', ')}`);
                }

                let response;
                try {
                    if (this.isEditing) {
                        response = await axios.patch(`/api/update/${this.editingBooking.id}/`, formDataToSend);
                    } else {
                        response = await axios.post('/api/create/', formDataToSend);
                    }
                } catch (apiError) {
                    console.error('API Error:', apiError.response?.data);
                    throw new Error(apiError.response?.data?.message || 'Ошибка при сохранении бронирования');
                }

                if (response && response.status >= 200 && response.status < 300) {
                    console.log('Успешный ответ:', response.data);
                    
                    this.$emit('submit-success', response.data);
                    
                    this.$emit('show-notification', {
                        type: 'success',
                        message: this.isEditing ? 'Заявка успешно обновлена' : 'Заявка успешно создана'
                    });

                    this.closeForm();
                    return;
                }

                throw new Error('Ошибка при сохранении бронирования');

            } catch (error) {
                console.error('Error submitting form:', error);
                this.error = error.message || 'Ошибка при сохранении бронирования';
                
                this.$emit('show-notification', {
                    type: 'error',
                    message: this.error
                });
            } finally {
                this.loading = false;
            }
        },
        closeForm() {
            this.formData = {
                cafe: '',
                hall: '',
                client_name: '',
                client_phone: '',
                client_email: '',
                client_comment: '',
                date: '',
                time: '',
                duration_hours: 2,
                number_of_people: 1,
                price_per_visitor: '',
                prepayment: '',
                total_price: 0,
                final_price: 0,
                event_name: '',
                event_status: 'not_confirmed',
                discount_type: 'percent',
                discount: 0,
            };
            this.error = null;
            this.$emit('close');
        },
        calculateTotals() {
            try {
                const numberOfPeople = parseInt(this.formData.number_of_people) || 0;
                const pricePerVisitor = parseInt(this.formData.price_per_visitor?.replace(/\s/g, '')) || 0;
                const prepayment = parseInt(this.formData.prepayment?.replace(/\s/g, '')) || 0;
                const discount = parseInt(this.formData.discount) || 0;
                const discountType = this.formData.discount_type;

                this.formData.total_price = numberOfPeople * pricePerVisitor;
                let discountAmount = 0;
                if (discountType === 'percent') {
                    discountAmount = Math.round(this.formData.total_price * discount / 100);
                } else {
                    discountAmount = discount;
                }
                const totalWithDiscount = this.formData.total_price - discountAmount;
                this.formData.final_price = totalWithDiscount - prepayment;

                // Форматирование
                this.formData.price_per_visitor = pricePerVisitor.toLocaleString('ru-RU').replace(/,/g, ' ');
                this.formData.prepayment = prepayment.toLocaleString('ru-RU').replace(/,/g, ' ');
            } catch (error) {
                console.error('Error calculating totals:', error);
            }
        },
        formatPrice(price) {
            return price?.toLocaleString('ru-RU').replace(/,/g, ' ') || '0';
        },
        formatInputPrice(event) {
            const value = event.target.value.replace(/\s/g, '');
            if (value === '') {
                event.target.value = '';
                return;
            }
            
            const numericValue = parseInt(value.replace(/[^\d]/g, ''));
            if (!isNaN(numericValue)) {
                event.target.value = numericValue.toLocaleString('ru-RU').replace(/,/g, ' ');
            }
        },
        formatDate(date) {
            try {
                if (!date) return '';
                if (typeof date === 'string') {
                    // Если дата пришла строкой, пробуем её распарсить
                    return format(parseISO(date), 'yyyy-MM-dd');
                }
                // Если дата пришла как объект Date
                return format(date, 'yyyy-MM-dd');
            } catch (error) {
                console.error('Error in formatDate:', error);
                return '';
            }
        }
    }
}
</script>

<style scoped>
.modal-overlay {
    position: fixed;
    inset: 0;
    background-color: var(--bg-overlay);
    backdrop-filter: blur(4px);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 1rem;
    z-index: 1100;
}

.modal-content {
    background: var(--bg-surface);
    color: var(--text-primary);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-md);
    box-shadow: var(--shadow-lg);
    width: 100%;
    max-width: 600px;
    max-height: 90vh;
    overflow-y: auto;
    position: relative;
    display: flex;
    flex-direction: column;
}

.modal-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 1.1rem 1.35rem;
    background: var(--bg-surface);
    border-bottom: 1px solid var(--border-color);
    position: sticky;
    top: 0;
    z-index: 10;
}

.modal-header h3 {
    margin: 0;
    font-size: 1.15rem;
    color: var(--text-primary);
}

.close-button {
    background: transparent;
    border: none;
    font-size: 1.5rem;
    line-height: 1;
    cursor: pointer;
    color: var(--text-muted);
    padding: 0.25rem 0.45rem;
    border-radius: 6px;
}

.close-button:hover {
    color: var(--text-primary);
    background: var(--bg-hover);
}

.booking-form {
    display: grid;
    gap: 0.9rem;
    padding: 1.25rem 1.35rem 1.75rem;
    position: relative;
}

.booking-form label {
    display: flex;
    flex-direction: column;
    gap: 0.35rem;
    font-size: 0.88rem;
    font-weight: 500;
    color: var(--text-secondary);
}

.booking-form input,
.booking-form select,
.booking-form textarea {
    padding: 0.65rem 0.8rem;
    border: 1px solid var(--border-strong);
    border-radius: var(--radius-sm);
    background: var(--bg-input);
    color: var(--text-primary);
    font-size: 0.92rem;
}

.form-totals {
    margin-top: 0.5rem;
    padding: 0.95rem 1rem;
    background: var(--bg-surface-2);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-sm);
    font-size: 0.9rem;
}

.total-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 0.35rem 0;
    font-weight: 500;
    color: var(--text-secondary);
}

.total-row span:last-child {
    font-weight: 600;
    color: var(--text-primary);
}

.total-row:first-child {
    border-bottom: 1px solid var(--border-color);
    margin-bottom: 0.25rem;
    padding-bottom: 0.5rem;
}

.total-row:last-child {
    color: var(--success);
    font-size: 1.05rem;
    margin-top: 0.25rem;
    padding-top: 0.5rem;
    border-top: 1px solid var(--border-color);
}

.total-row:last-child span {
    font-weight: 700;
    color: var(--success);
}

.booking-form button[type="submit"] {
    height: 46px;
    background: var(--accent);
    color: #ffffff;
    border: none;
    border-radius: var(--radius-sm);
    font-size: 0.96rem;
    font-weight: 600;
    cursor: pointer;
    transition: all 0.18s ease;
    position: sticky;
    bottom: 1rem;
    margin-top: 0.75rem;
    box-shadow: 0 6px 18px rgba(79, 70, 229, 0.28);
}

.booking-form button[type="submit"]:hover:not(:disabled) {
    background: var(--accent-hover);
}

.booking-form button[type="submit"]:disabled {
    opacity: 0.55;
    cursor: not-allowed;
}

.error {
    color: var(--danger-text);
    padding: 0.7rem 0.85rem;
    margin: 0.5rem 0;
    border-radius: var(--radius-sm);
    background: var(--danger-soft);
    font-size: 0.88rem;
}

@media (max-width: 768px) {
    .modal-header {
        padding: 0.95rem 1rem;
    }

    .booking-form {
        padding: 1rem 1rem 1.5rem;
    }
}
</style> 