<template>
    <div class="calendar-view">
        <div class="calendar-header">
            <div class="header-content">
                <h1 class="calendar-title">{{ cafeInfo?.name || 'Загрузка...' }}</h1>
                <div class="cafe-info">
                    <img v-if="cafeInfo?.logo_link" :src="cafeInfo.logo_link" alt="Логотип" class="cafe-logo">
                    <a v-if="cafeInfo?.instagram_account" 
                       :href="'https://instagram.com/' + cafeInfo.instagram_account"
                       target="_blank" 
                       class="instagram-link">
                        <i class="fab fa-instagram"></i>
                    </a>
                    <ThemeToggle variant="navbar" />
                </div>
            </div>
            <div class="month-controls">
                <button @click="previousMonth" class="month-button" aria-label="Предыдущий месяц">
                    <i class="fas fa-chevron-left"></i>
                </button>
                <h2 class="current-month">{{ currentMonthName }} {{ currentYear }}</h2>
                <button @click="nextMonth" class="month-button" aria-label="Следующий месяц">
                    <i class="fas fa-chevron-right"></i>
                </button>
            </div>
            <div v-if="halls.length" class="public-hall-filter">
                <button
                    type="button"
                    :class="['public-hall-pill', { active: selectedHallId === null }]"
                    @click="selectedHallId = null"
                >
                    Все залы
                </button>
                <button
                    v-for="hall in halls"
                    :key="hall.id"
                    type="button"
                    :class="['public-hall-pill', { active: selectedHallId === hall.id }]"
                    :style="selectedHallId === hall.id ? { borderColor: hall.color, backgroundColor: hall.color + '22' } : {}"
                    @click="selectedHallId = hall.id"
                >
                    <span class="public-hall-dot" :style="{ backgroundColor: hall.color }"></span>
                    <span>{{ hall.name }}</span>
                    <span v-if="hall.capacity" class="public-hall-cap">({{ hall.capacity }})</span>
                </button>
            </div>
        </div>

        <div class="calendar-container">
            <div v-if="loading" class="loading">
                <i class="fas fa-spinner fa-spin"></i>
                <span>Загрузка...</span>
            </div>
            <div v-else-if="error" class="error">
                {{ error }}
            </div>
            <div v-else class="calendar">
                <div class="weekdays">
                    <div v-for="(day, index) in weekDays" 
                         :key="day" 
                         :class="{ 'weekend': index >= 5 }"
                         class="weekday">{{ day }}</div>
                </div>
                <div class="days">
                    <div v-for="day in calendarDays" 
                         :key="day.date"
                         class="day"
                         :class="{
                             'other-month': !day.isCurrentMonth,
                             'has-bookings': day.bookings && day.bookings.filter(b => b.status !== 'cancelled').length > 0,
                             'today': isToday(day.date),
                             'weekend': isWeekend(day.date)
                         }">
                        <span class="day-number">{{ day.dayNumber }}</span>
                        <div v-if="day.bookings && day.bookings.filter(b => b.status !== 'cancelled').length > 0" class="bookings-list">
                            <div v-for="(booking, index) in day.bookings.filter(b => b.status !== 'cancelled')" 
                                 :key="index"
                                 class="booking-item"
                                 :class="[booking.status, { 'has-hall-color': Boolean(booking.hall_color) }]"
                                 :style="booking.hall_color ? { backgroundColor: booking.hall_color, color: '#ffffff' } : {}"
                                 :title="booking.hall_name ? `${booking.time} · ${booking.hall_name}` : booking.time">
                                <span class="booking-time">{{ booking.time }}</span>
                                <span v-if="booking.hall_name" class="booking-hall-label">{{ booking.hall_name }}</span>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>
</template>

<script>
import { ref, computed, onMounted } from 'vue'
import axios from '../plugins/axios'
import { useRoute } from 'vue-router'
import ThemeToggle from '../components/ThemeToggle.vue'

export default {
    name: 'PublicCalendar',
    components: {
        ThemeToggle,
    },
    setup() {
        const route = useRoute()
        const loading = ref(true)
        const error = ref('')
        const currentDate = ref(new Date())
        const bookings = ref({})
        const cafeInfo = ref(null)
        const selectedHallId = ref(null)

        const halls = computed(() => cafeInfo.value?.halls || [])

        const weekDays = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс']

        const currentMonthName = computed(() => {
            return new Intl.DateTimeFormat('ru-RU', { month: 'long' }).format(currentDate.value)
        })

        const currentYear = computed(() => {
            return currentDate.value.getFullYear()
        })

        const getStatusIcon = (status) => {
            switch (status) {
                case 'confirmed':
                    return 'fa-check-circle'
                case 'cancelled':
                    return 'fa-times-circle'
                default:
                    return 'fa-clock'
            }
        }

        const calendarDays = computed(() => {
            const year = currentDate.value.getFullYear()
            const month = currentDate.value.getMonth()
            
            const firstDay = new Date(year, month, 1)
            const lastDay = new Date(year, month + 1, 0)
            
            // Получаем день недели для первого дня месяца (0 = воскресенье, 1-6 = пн-сб)
            let firstDayOfWeek = firstDay.getDay()
            // Преобразуем в формат, где понедельник = 0, воскресенье = 6
            firstDayOfWeek = firstDayOfWeek === 0 ? 6 : firstDayOfWeek - 1
            
            const days = []
            
            // Дни предыдущего месяца
            const prevMonth = new Date(year, month, 0)
            const prevMonthDays = prevMonth.getDate()
            
            for (let i = firstDayOfWeek; i > 0; i--) {
                const date = new Date(year, month - 1, prevMonthDays - i + 1)
                days.push({
                    date: date,
                    dayNumber: prevMonthDays - i + 1,
                    isCurrentMonth: false,
                    bookings: getBookingsForDate(date)
                })
            }
            
            // Дни текущего месяца
            for (let i = 1; i <= lastDay.getDate(); i++) {
                const date = new Date(year, month, i)
                days.push({
                    date: date,
                    dayNumber: i,
                    isCurrentMonth: true,
                    bookings: getBookingsForDate(date)
                })
            }
            
            // Дни следующего месяца
            const daysNeeded = 42 - days.length // 6 недель по 7 дней
            for (let i = 1; i <= daysNeeded; i++) {
                const date = new Date(year, month + 1, i)
                days.push({
                    date: date,
                    dayNumber: i,
                    isCurrentMonth: false,
                    bookings: getBookingsForDate(date)
                })
            }
            
            return days
        })

        const getBookingsForDate = (date) => {
            // Форматируем дату в YYYY-MM-DD с учетом временной зоны
            const dateStr = date.toLocaleDateString('sv').split('T')[0] // sv локаль даёт формат YYYY-MM-DD
            const list = bookings.value[dateStr] || []
            if (selectedHallId.value === null) return list
            return list.filter((b) => b.hall_id === selectedHallId.value)
        }

        const fetchCafeInfo = async () => {
            try {
                loading.value = true
                const response = await axios.get(`/api/cafes/public/${route.params.slug}/`)
                cafeInfo.value = response.data
                console.log('Полученные данные о кафе:', cafeInfo.value)
            } catch (err) {
                console.error('Ошибка при загрузке информации о кафе:', err)
                error.value = 'Кафе не найдено'
            } finally {
                loading.value = false
            }
        }

        const fetchBookings = async () => {
            try {
                loading.value = true
                error.value = ''
                
                const startDate = new Date(currentDate.value.getFullYear(), currentDate.value.getMonth(), 1)
                const endDate = new Date(currentDate.value.getFullYear(), currentDate.value.getMonth() + 1, 0)
                
                console.log('Запрашиваем бронирования:', {
                    slug: route.params.slug,
                    startDate: startDate.toISOString().split('T')[0],
                    endDate: endDate.toISOString().split('T')[0]
                })

                const response = await axios.get(`/api/cafes/public/${route.params.slug}/`, {
                    params: {
                        start_date: startDate.toISOString().split('T')[0],
                        end_date: endDate.toISOString().split('T')[0]
                    }
                })
                
                console.log('Полученные данные:', response.data)
                
                if (response.data.bookings) {
                    bookings.value = response.data.bookings
                } else {
                    console.warn('Бронирования отсутствуют в ответе')
                    bookings.value = {}
                }
                
                // Обновляем информацию о кафе, если она изменилась
                if (response.data.name) {
                    cafeInfo.value = {
                        name: response.data.name,
                        instagram_account: response.data.instagram_account,
                        logo_link: response.data.logo_link,
                        halls: response.data.halls || cafeInfo.value?.halls || []
                    }
                }
            } catch (err) {
                console.error('Ошибка при загрузке бронирований:', err)
                error.value = 'Не удалось загрузить бронирования'
            } finally {
                loading.value = false
            }
        }

        const isToday = (date) => {
            const today = new Date()
            return date.toDateString() === today.toDateString()
        }

        const previousMonth = () => {
            currentDate.value = new Date(currentDate.value.getFullYear(), currentDate.value.getMonth() - 1)
            fetchBookings()
        }

        const nextMonth = () => {
            currentDate.value = new Date(currentDate.value.getFullYear(), currentDate.value.getMonth() + 1)
            fetchBookings()
        }

        const isWeekend = (date) => {
            const day = date.getDay();
            return day === 6 || day === 0; // 6 = суббота, 0 = воскресенье
        }

        onMounted(async () => {
            await fetchCafeInfo()
            await fetchBookings()
        })

        return {
            loading,
            error,
            weekDays,
            currentMonthName,
            currentYear,
            calendarDays,
            cafeInfo,
            halls,
            selectedHallId,
            isToday,
            previousMonth,
            nextMonth,
            isWeekend
        }
    }
}
</script>

<style scoped>
.calendar-view {
    padding: 16px;
    max-width: 1400px;
    margin: 0 auto;
    background: #fff;
}

.calendar-header {
    margin-bottom: 16px;
    background: white;
    border-radius: 8px;
    padding: 12px;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
}

.header-content {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
}

.calendar-title {
    font-size: 1.5rem;
    margin: 0;
    color: #2c3e50;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.month-controls {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 1.5rem;
    margin: 1rem 0;
}

.month-button {
    background: none;
    border: none;
    color: #2c3e50;
    font-size: 1rem;
    cursor: pointer;
    padding: 0.8rem;
    transition: all 0.2s ease;
    border-radius: 50%;
    width: 40px;
    height: 40px;
    display: flex;
    align-items: center;
    justify-content: center;
}

.month-button:hover {
    background: rgba(44, 62, 80, 0.1);
    transform: scale(1.1);
}

.current-month {
    font-size: 1.2rem;
    color: #2c3e50;
    font-weight: 400;
    text-transform: capitalize;
    margin: 0;
    min-width: 200px;
    text-align: center;
}

.calendar-container {
    background: white;
    border-radius: 12px;
    box-shadow: 0 2px 12px rgba(0, 0, 0, 0.1);
    overflow: hidden;
    padding: 16px;
}

.calendar {
    display: flex;
    flex-direction: column;
    gap: 16px;
}

.weekdays {
    display: grid;
    grid-template-columns: repeat(7, 1fr);
    text-align: center;
    font-weight: 600;
    background: #f8f9fa;
    padding: 1rem 0;
    color: #2c3e50;
    gap: 6px;
}

.weekday {
    padding: 0.5rem;
    color: #64748b;
    font-size: 0.9rem;
}

.weekday.weekend {
    color: #dc3545;
    font-weight: 700;
}

.days {
    display: grid;
    grid-template-columns: repeat(7, 1fr);
    gap: 6px;
    padding: 0;
}

.day {
    aspect-ratio: 1;
    padding: 4px;
    border: 1px solid #e2e8f0;
    cursor: pointer;
    border-radius: 8px;
    transition: all 0.2s;
    display: flex;
    flex-direction: column;
    width: 100%;
    max-width: 100%;
    margin: 0;
    background: white;
    position: relative;
    min-height: 100px;
}

.day-number {
    font-size: 0.9rem;
    font-weight: 500;
    color: #2c3e50;
    position: absolute;
    top: 0.5rem;
    right: 0.5rem;
}

.other-month {
    background: #f8f9fa;
    opacity: 0.5;
}

.has-bookings {
    background: #f8f9fa;
}

.today {
    background: #e3f2fd;
    border-color: #90caf9;
}

.today .day-number {
    color: #2c3e50;
    font-weight: 600;
}

.weekend {
    background-color: #f8f9fa;
}

.weekend .day-number {
    color: #dc3545;
    font-weight: 600;
}

.bookings-list {
    margin-top: 2rem;
    display: flex;
    flex-direction: column;
    gap: 0.5rem;
    overflow-y: auto;
}

.booking-item {
    padding: 2px 4px;
    border-radius: 4px;
    font-size: 0.75rem;
    cursor: pointer;
    transition: transform 0.2s, background-color 0.2s;
    background-color: #FFC107;
    color: #000;
    display: flex;
    align-items: center;
    justify-content: center;
    z-index: 2;
}

.booking-item:hover {
    transform: scale(1.02);
}

.booking-item.confirmed {
    background-color: #4CAF50;
    color: white;
}

.booking-item.cancelled {
    background-color: #dc3545;
    opacity: 0.7;
    color: white;
}

.booking-time {
    font-weight: 600;
    text-align: center;
    flex-shrink: 0;
}

.booking-hall-label {
    margin-left: 4px;
    font-weight: 500;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.public-hall-filter {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 0.5rem;
    flex-wrap: wrap;
    padding-top: 0.75rem;
    margin-top: 0.5rem;
    border-top: 1px solid var(--border-color, #e2e8f0);
}

.public-hall-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.35rem 0.8rem;
    border-radius: 999px;
    border: 1.5px solid var(--border-color, #cbd5e1);
    background: var(--bg-surface-2, #f8fafc);
    color: var(--text-primary, #1e293b);
    font-size: 0.84rem;
    font-weight: 500;
    cursor: pointer;
    transition: all 0.15s ease;
}

.public-hall-pill:hover {
    border-color: var(--accent, #4f46e5);
}

.public-hall-pill.active {
    border-color: var(--accent, #4f46e5);
    background: var(--accent-soft, rgba(79, 70, 229, 0.12));
    font-weight: 600;
}

.public-hall-dot {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    flex-shrink: 0;
}

.public-hall-cap {
    font-size: 0.76rem;
    opacity: 0.72;
}

.cafe-info {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 1rem;
    margin-top: 1rem;
    padding: 0.5rem;
    background: rgba(255, 255, 255, 0.8);
    border-radius: 8px;
}

.cafe-logo {
    height: 32px;
    border-radius: 6px;
    object-fit: contain;
}

.instagram-link {
    display: flex;
    align-items: center;
    justify-content: center;
    color: #e1306c;
    text-decoration: none;
    width: 32px;
    height: 32px;
    border-radius: 50%;
    transition: all 0.2s ease;
    font-size: 1.2rem;
}

.instagram-link:hover {
    background: rgba(225, 48, 108, 0.1);
    transform: scale(1.1);
}

.loading {
    text-align: center;
    padding: 3rem;
    color: #6c757d;
    font-size: 1.1rem;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 1rem;
}

.error {
    text-align: center;
    padding: 3rem;
    color: #dc3545;
    font-size: 1.1rem;
    background-color: #ffebee;
    border-radius: 8px;
    margin: 1rem;
}

/* Медиа-запросы для адаптивности */
@media (max-width: 768px) {
    .calendar-view {
        padding: 8px;
    }

    .calendar-header {
        padding: 8px;
        margin-bottom: 8px;
    }

    .header-content {
        flex-direction: column;
        align-items: center;
        text-align: center;
    }

    .calendar-title {
        font-size: 1.2rem;
        text-align: center;
        margin-bottom: 8px;
    }

    .cafe-info {
        margin-top: 8px;
        width: 100%;
        justify-content: center;
    }

    .month-controls {
        gap: 0.5rem;
        width: 100%;
        margin: 8px 0;
    }

    .current-month {
        font-size: 1rem;
        min-width: 120px;
    }

    .month-button {
        width: 32px;
        height: 32px;
        padding: 4px;
    }

    .calendar-container {
        padding: 4px;
        margin: 0;
        border-radius: 8px;
    }

    .calendar {
        gap: 4px;
    }

    .weekdays {
        padding: 4px 0;
        gap: 2px;
    }

    .weekday {
        font-size: 0.75rem;
        padding: 4px 2px;
    }

    .days {
        gap: 2px;
    }

    .day {
        min-height: 60px;
        padding: 2px;
        aspect-ratio: auto;
        height: 60px;
    }

    .day-number {
        font-size: 0.75rem;
        top: 2px;
        right: 2px;
    }

    .bookings-list {
        margin-top: 1.5rem;
        gap: 2px;
        max-height: 35px;
        overflow-y: auto;
    }

    .booking-item {
        font-size: 0.65rem;
        padding: 1px 3px;
        height: 16px;
        min-height: 16px;
    }

    .booking-time {
        font-size: 0.65rem;
    }

    .booking-item i {
        font-size: 0.7rem;
    }

    /* Улучшаем скроллбар для мобильных устройств */
    .bookings-list::-webkit-scrollbar {
        width: 2px;
    }

    .bookings-list::-webkit-scrollbar-track {
        background: transparent;
    }

    .bookings-list::-webkit-scrollbar-thumb {
        background: #cbd5e1;
        border-radius: 2px;
    }
}

/* Дополнительные стили для очень маленьких экранов */
@media (max-width: 360px) {
    .calendar-view {
        padding: 4px;
    }

    .calendar-header {
        padding: 6px;
    }

    .calendar-title {
        font-size: 1rem;
    }

    .current-month {
        font-size: 0.9rem;
        min-width: 100px;
    }

    .month-button {
        width: 28px;
        height: 28px;
    }

    .day {
        min-height: 50px;
        height: 50px;
    }

    .booking-item {
        font-size: 0.6rem;
        height: 14px;
        min-height: 14px;
    }

    .bookings-list {
        margin-top: 1.2rem;
        max-height: 30px;
    }
}

/* Исправляем стили для альбомной ориентации */
@media (max-width: 768px) and (orientation: landscape) {
    .day {
        min-height: 80px;
        height: 80px;
    }

    .bookings-list {
        max-height: 50px;
    }
}

/* Анимации */
@keyframes fadeIn {
    from {
        opacity: 0;
        transform: translateY(-10px);
    }
    to {
        opacity: 1;
        transform: translateY(0);
    }
}

.calendar {
    animation: fadeIn 0.3s ease-out;
}
</style> 