<template>
  <div class="calendar-page">
    <!-- Шапка страницы -->
    <div class="page-header">
      <div class="header-left">
        <div class="title-row">
          <h1 class="page-heading">Календарь бронирований</h1>
          <span class="count-pill">{{ monthBookingsCount }} в мес.</span>
        </div>
        <p class="page-subtitle">
          Клик по дате открывает события дня, двойной клик создаёт новую заявку
        </p>
      </div>

      <div class="header-right">
        <select
          v-if="isSuperAdmin"
          v-model="selectedCafeId"
          class="modern-select"
          @change="onCafeChange"
        >
          <option :value="null">Все заведения</option>
          <option v-for="cafe in cafes" :key="cafe.id" :value="cafe.id">
            {{ cafe.name }}
          </option>
        </select>

        <IikoEditPolicyToggle
          v-if="(isAdmin || isSuperAdmin) && activeIikoCafe"
          :cafe-id="activeIikoCafe.id"
          :iiko-enabled="activeIikoCafe.iiko_enabled"
          :allow-edit="activeIikoCafe.iiko_allow_edit_imported"
          @updated="onIikoEditPolicyUpdated"
          @error="handleError"
        />

        <button
          v-if="(isAdmin || isSuperAdmin) && activeIikoCafe"
          type="button"
          class="btn-outline accent"
          @click="showManualSyncModal = true"
          :title="`Ручная синхронизация из iikoCloud (${activeIikoCafe.name})`"
        >
          <i class="fas fa-sync-alt"></i>
          <span>Синхронизировать с iiko</span>
        </button>

        <button
          v-if="isAdmin || isAssistant"
          type="button"
          class="btn-primary"
          @click="openCreateForDate(new Date())"
        >
          <i class="fas fa-plus"></i>
          <span>Новая заявка</span>
        </button>
      </div>
    </div>

    <!-- Панель фильтров залов и статуса -->
    <div v-if="availableHalls.length || isAdmin || isSuperAdmin" class="toolbar-card">
      <div v-if="availableHalls.length" class="hall-filter-bar">
        <button
          type="button"
          :class="['hall-filter-pill', { active: selectedHallId === null }]"
          @click="selectedHallId = null"
        >
          Все залы
        </button>
        <button
          v-for="hall in availableHalls"
          :key="hall.id"
          type="button"
          :class="['hall-filter-pill', { active: selectedHallId === hall.id }]"
          :style="
            selectedHallId === hall.id
              ? { borderColor: hall.color, backgroundColor: hall.color + '20' }
              : {}
          "
          @click="selectedHallId = hall.id"
        >
          <span class="hall-color-dot" :style="{ backgroundColor: hall.color }"></span>
          <span>{{ hall.name }}</span>
        </button>
      </div>

      <div class="toolbar-right">
        <div class="legend-inline">
          <span class="legend-item">
            <span class="legend-dot confirmed"></span>
            <span>Подтверждено</span>
          </span>
          <span class="legend-item">
            <span class="legend-dot pending"></span>
            <span>Ожидает</span>
          </span>
        </div>

        <label v-if="isAdmin || isSuperAdmin" class="toggle-check">
          <input type="checkbox" v-model="showCancelled" />
          <span>Показать отменённые</span>
        </label>
      </div>
    </div>

    <!-- Состояния загрузки / ошибки -->
    <div v-if="loading" class="state-box">
      <i class="fas fa-spinner fa-spin"></i>
      <span>Загрузка бронирований...</span>
    </div>
    <div v-if="error" class="state-box error">
      <i class="fas fa-exclamation-triangle"></i>
      <span>{{ error }}</span>
    </div>

    <!-- Основная карточка календаря -->
    <div v-if="!loading" class="calendar-card">
      <!-- Навигация по месяцам -->
      <div class="month-toolbar">
        <div class="month-nav-group">
          <button type="button" class="nav-icon-btn" @click="previousMonth" aria-label="Предыдущий месяц">
            <i class="fas fa-chevron-left"></i>
          </button>

          <div class="date-selector">
            <select v-model="selectedMonth" class="modern-select month-select" @change="onDateChange">
              <option v-for="(month, index) in months" :key="index" :value="index">
                {{ month }}
              </option>
            </select>
            <select v-model="selectedYear" class="modern-select year-select" @change="onDateChange">
              <option v-for="year in yearRange" :key="year" :value="year">
                {{ year }}
              </option>
            </select>
          </div>

          <button type="button" class="nav-icon-btn" @click="nextMonth" aria-label="Следующий месяц">
            <i class="fas fa-chevron-right"></i>
          </button>
        </div>

        <button type="button" class="btn-outline sm" @click="goToToday">
          <i class="fas fa-calendar-day"></i>
          <span>Сегодня</span>
        </button>
      </div>

      <!-- Дни недели -->
      <div class="calendar-weekdays">
        <div
          v-for="(day, idx) in weekDays"
          :key="day"
          :class="['weekday', { weekend: idx >= 5 }]"
        >
          {{ day }}
        </div>
      </div>

      <!-- Сетка дней -->
      <div class="calendar-days">
        <div
          v-for="day in calendarDays"
          :key="day.iso"
          class="calendar-day"
          :class="{
            'other-month': day.isOtherMonth,
            today: day.isToday,
            'has-events': day.events.length > 0,
            weekend: day.isWeekend,
          }"
          @click="onDayClick(day)"
          @dblclick="onDayDoubleClick(day)"
        >
          <div class="day-header">
            <span class="day-number">{{ day.dayNumber }}</span>
            <span v-if="day.events.length > 0" class="day-count-badge">
              {{ day.events.length }}
            </span>
          </div>

          <div class="day-events-list">
            <div
              v-for="event in day.events"
              :key="event.id"
              class="event-chip"
              :class="[
                event.event_status,
                { 'mobile-view': isMobileView },
              ]"
              :style="
                event.hall_data?.color
                  ? { borderLeftColor: event.hall_data.color }
                  : {}
              "
              :title="buildEventTooltip(event)"
              @click.stop="showEventDetails(event, day)"
            >
              <span
                v-if="event.hall_data?.color"
                class="event-hall-dot"
                :style="{ backgroundColor: event.hall_data.color }"
              ></span>
              <span class="event-chip-time">{{ formatTime(event.time) }}</span>
              <span v-if="!isMobileView" class="event-chip-title">
                {{ event.event_name || event.client_name || 'Без названия' }}
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Модальное окно событий выбранного дня -->
    <Teleport to="body">
      <div v-if="showEventsModal" class="cal-modal-overlay" @click.self="closeModal">
        <div class="cal-modal-card" role="dialog" aria-modal="true">
          <div class="cal-modal-header">
            <div class="cal-modal-title-wrap">
              <h3>События на {{ formatSelectedDate }}</h3>
              <span class="count-pill">{{ selectedDayEvents.length }}</span>
            </div>
            <div class="cal-modal-header-actions">
              <button
                v-if="isAdmin || isAssistant"
                type="button"
                class="btn-primary sm"
                @click="openCreateForDate(selectedDate)"
              >
                <i class="fas fa-plus"></i>
                <span>Добавить</span>
              </button>
              <button type="button" class="cal-modal-close" @click="closeModal" aria-label="Закрыть">
                <i class="fas fa-times"></i>
              </button>
            </div>
          </div>

          <div class="cal-modal-body">
            <div v-if="selectedDayEvents.length === 0" class="empty-day-box">
              <i class="fas fa-calendar-times"></i>
              <p>На эту дату бронирований пока нет</p>
              <button
                v-if="isAdmin || isAssistant"
                type="button"
                class="btn-primary"
                @click="openCreateForDate(selectedDate)"
              >
                <i class="fas fa-plus"></i>
                <span>Создать заявку на {{ formatSelectedDate }}</span>
              </button>
            </div>

            <div v-else class="modal-events-stack">
              <article
                v-for="event in selectedDayEvents"
                :key="event.id"
                class="event-detail-card"
                :class="event.event_status"
                :style="{ '--card-accent': event.hall_data?.color || 'var(--accent)' }"
              >
                <!-- Шапка карточки события -->
                <div class="ev-card-top">
                  <div class="ev-title-block">
                    <h4>{{ event.event_name || 'Без названия' }}</h4>
                    <div class="ev-badges-row">
                      <span v-if="event.source === 'iiko'" class="source-pill">
                        <i v-if="event.can_edit === false" class="fas fa-lock"></i>
                        iiko
                      </span>
                      <button
                        v-else-if="event.external_id"
                        type="button"
                        class="source-pill pushed"
                        title="Отправлено в iikoCloud — нажмите, чтобы проверить статус"
                        @click.stop="openPushToIikoModal(event)"
                      >
                        <i class="fas fa-cloud-upload-alt"></i>
                        Отправлено в iiko
                      </button>
                      <span v-if="event.external_number" class="meta-tag">
                        № {{ event.external_number }}
                      </span>
                      <span v-if="event.iiko_status_label || event.iiko_status" :class="['iiko-status-pill', event.event_status === 'cancelled' ? 'cancelled' : (event.iiko_status || '').toLowerCase()]">
                        <i class="fas fa-cash-register"></i>
                        {{ event.iiko_status_label || event.iiko_status }}
                      </span>
                      <span v-if="isSuperAdmin && event.cafe?.name" class="meta-tag">
                        <i class="fas fa-store"></i>
                        {{ event.cafe.name }}
                      </span>
                    </div>
                  </div>

                  <span :class="['status-pill', event.event_status]">
                    <i
                      :class="
                        event.event_status === 'confirmed'
                          ? 'fas fa-check-circle'
                          : event.event_status === 'cancelled'
                          ? 'fas fa-ban'
                          : 'fas fa-hourglass-half'
                      "
                    ></i>
                    <span>{{ statusLabel(event.event_status) }}</span>
                  </span>
                </div>

                <!-- Время, гости, блюда -->
                <div class="ev-chips-row">
                  <span class="info-chip primary-chip">
                    <i class="fas fa-clock"></i>
                    <strong>{{ formatTime(event.time) }} – {{ calculateEndTime(event) }}</strong>
                    <span v-if="event.duration_hours">({{ event.duration_hours }} ч.)</span>
                  </span>
                  <span class="info-chip">
                    <i class="fas fa-users"></i>
                    <span>{{ event.number_of_people || 0 }} чел.</span>
                  </span>
                  <span v-if="event.items && event.items.length" class="info-chip accent-chip">
                    <i class="fas fa-utensils"></i>
                    <span>Блюд: {{ event.items.length }}</span>
                  </span>
                </div>

                <!-- Контакт и зал/столы -->
                <div class="ev-meta-stack">
                  <div class="client-row">
                    <div class="client-name-wrap">
                      <i class="fas fa-user"></i>
                      <span class="client-name-text">{{ event.client_name || 'Гость' }}</span>
                    </div>
                    <div class="phone-wrap" @click.stop>
                      <PhoneActions
                        v-if="event.client_phone"
                        :phone-number="event.client_phone"
                        @copied="showCopiedMessage"
                        @error="handleError"
                      />
                      <span v-else class="muted-value">Нет телефона</span>
                    </div>
                  </div>

                  <div
                    v-if="event.hall_data || event.section_name || event.hall_info || event.table_info"
                    class="venue-box"
                  >
                    <div v-if="event.hall_data" class="venue-hall-pill">
                      <span class="hall-color-dot" :style="{ backgroundColor: event.hall_data.color }"></span>
                      <span>{{ event.hall_data.name }}</span>
                    </div>
                    <div v-else-if="event.section_name || event.hall_info" class="venue-hall-text">
                      <i class="fas fa-door-open"></i>
                      <span>{{ event.section_name || event.hall_info }}</span>
                    </div>

                    <div v-if="event.table_info" class="venue-tables-text">
                      <i class="fas fa-chair"></i>
                      <span>{{ event.table_info }}</span>
                    </div>
                  </div>
                </div>

                <!-- Финансовая сводка -->
                <div class="finance-strip">
                  <div class="finance-cell">
                    <span class="finance-label">Итого</span>
                    <strong class="finance-value">{{ formatPrice(getFinalPrice(event)) }}</strong>
                  </div>
                  <div class="finance-cell">
                    <span class="finance-label">Предоплата</span>
                    <strong class="finance-value success">{{ formatPrice(event.prepayment) }}</strong>
                  </div>
                  <div class="finance-cell">
                    <span class="finance-label">Остаток</span>
                    <strong class="finance-value accent">{{ formatPrice(event.remaining_payment) }}</strong>
                  </div>
                </div>

                <!-- Доп. поля и финансы -->
                <div class="ev-extra-grid">
                  <div v-if="event.price_per_visitor">
                    <span class="detail-label">Цена / гость</span>
                    <span class="detail-value">{{ formatPrice(event.price_per_visitor) }}</span>
                  </div>
                  <div v-if="Number(event.discount) > 0">
                    <span class="detail-label">Скидка</span>
                    <span class="detail-value">
                      {{
                        event.discount_type === 'percent'
                          ? `${event.discount}%`
                          : formatPrice(event.discount)
                      }}
                    </span>
                  </div>
                  <div v-if="event.client_email">
                    <span class="detail-label">Email</span>
                    <span class="detail-value">{{ event.client_email }}</span>
                  </div>
                  <div v-if="event.guests_coming_time">
                    <span class="detail-label">Приход гостей</span>
                    <span class="detail-value">{{ formatDateTime(event.guests_coming_time) }}</span>
                  </div>
                  <div v-if="event.cancel_reason" class="full-span">
                    <span class="detail-label">Причина отмены</span>
                    <span class="detail-value">{{ event.cancel_reason }}</span>
                  </div>
                </div>

                <!-- Комментарий -->
                <div v-if="event.client_comment" class="ev-comment-box">
                  <div class="detail-label">Комментарий</div>
                  <p class="ev-comment-text">{{ event.client_comment }}</p>
                  <div class="ev-comment-meta">
                    <span>Автор: {{ event.assistant_name || (event.source === 'iiko' ? 'iikoCloud' : 'Не указан') }}</span>
                    <span v-if="event.modified_at">Изменено: {{ formatDateTime(event.modified_at) }}</span>
                  </div>
                </div>

                <!-- Состав блюд -->
                <BookingItemsBlock :items="event.items" />

                <!-- Кнопки действий -->
                <div v-if="(isAdmin || isAssistant) && event.event_status !== 'cancelled'" class="ev-actions-bar">
                  <button
                    v-if="event.event_status === 'not_confirmed'"
                    type="button"
                    class="action-pill success"
                    @click="showConfirmationForm(event)"
                  >
                    <i class="fas fa-check"></i>
                    <span>Подтвердить</span>
                  </button>
                  <button
                    v-if="(isAdmin || isSuperAdmin) && event.cafe?.iiko_enabled && !event.external_id"
                    type="button"
                    class="action-pill iiko-push"
                    @click.stop="openPushToIikoModal(event)"
                  >
                    <i class="fas fa-paper-plane"></i>
                    <span>Отправить в iiko</span>
                  </button>
                  <button
                    v-if="event.can_edit !== false"
                    type="button"
                    class="action-pill info"
                    @click="openPrepaymentModal(event)"
                  >
                    <i class="fas fa-money-bill-wave"></i>
                    <span>Предоплата</span>
                  </button>
                  <button
                    v-if="isAdmin && event.can_edit !== false"
                    type="button"
                    class="action-pill warning"
                    @click="editBooking(event)"
                  >
                    <i class="fas fa-edit"></i>
                    <span>Изменить</span>
                  </button>
                  <button
                    v-if="isAdmin && event.can_edit !== false"
                    type="button"
                    class="action-pill danger"
                    @click.stop="showCancelConfirmation(event.id)"
                  >
                    <i class="fas fa-ban"></i>
                    <span>Отменить</span>
                  </button>
                </div>
              </article>
            </div>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- Модалка создания / редактирования (BookingForm сам рендерит overlay) -->
    <BookingForm
      v-if="showCreateModal || showEditModal"
      :initial-date="selectedDate"
      :selected-time="selectedTime || '10:00'"
      :editing-booking="editingBooking"
      :is-editing="showEditModal"
      @submit-success="showEditModal ? onBookingUpdated() : onBookingCreated()"
      @close="closeModal"
    />

    <!-- Отмена -->
    <BookingCancellation
      :show="showCancelConfirmModal"
      :booking-id="bookingToCancel"
      @close="closeCancelConfirmation"
      @booking-cancelled="onBookingCancelled"
      @error="handleError"
    />

    <!-- Подтверждение -->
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

    <!-- Предоплата -->
    <PrepaymentModal
      :show="showPrepaymentModal"
      :booking="prepaymentBooking"
      @close="closePrepaymentModal"
      @success="onPrepaymentSuccess"
    />

    <!-- Ручная синхронизация iiko -->
    <IikoManualSyncModal
      :show="showManualSyncModal"
      :cafe-id="activeIikoCafe ? activeIikoCafe.id : null"
      :cafe-name="activeIikoCafe ? activeIikoCafe.name : ''"
      @close="showManualSyncModal = false"
      @synced="onManualSyncTriggered"
    />

    <!-- Отправка заявки в iiko -->
    <IikoPushBookingModal
      :show="showPushModal"
      :booking="pushBooking"
      @close="closePushToIikoModal"
      @pushed="onBookingPushedToIiko"
    />

    <Transition name="fade">
      <div v-if="showSuccessMessage" class="toast-success">
        <i class="fas fa-check-circle"></i>
        <span>{{ successMessage }}</span>
      </div>
    </Transition>
  </div>
</template>

<script>
import BookingForm from '../components/BookingForm.vue'
import axios from '../plugins/axios'
import {
  format,
  startOfMonth,
  endOfMonth,
  eachDayOfInterval,
  isToday,
  isSameMonth,
  getDay,
  addDays,
  subDays,
} from 'date-fns'
import { ru } from 'date-fns/locale'
import BookingConfirmation from '../components/BookingConfirmation.vue'
import BookingCancellation from '../components/BookingCancellation.vue'
import PhoneActions from '../components/PhoneActions.vue'
import PrepaymentModal from '../components/PrepaymentModal.vue'
import BookingItemsBlock from '../modules/iiko/BookingItemsBlock.vue'
import IikoEditPolicyToggle from '../modules/iiko/IikoEditPolicyToggle.vue'
import IikoManualSyncModal from '../modules/iiko/IikoManualSyncModal.vue'
import IikoPushBookingModal from '../modules/iiko/IikoPushBookingModal.vue'

export default {
  name: 'CalendarView',
  components: {
    BookingForm,
    BookingConfirmation,
    BookingCancellation,
    PhoneActions,
    PrepaymentModal,
    BookingItemsBlock,
    IikoEditPolicyToggle,
    IikoManualSyncModal,
    IikoPushBookingModal,
  },
  data() {
    const now = new Date()
    const currentYear = now.getFullYear()
    return {
      bookings: [],
      loading: true,
      error: null,
      selectedDate: new Date(),
      currentDate: new Date(currentYear, now.getMonth(), 1),
      selectedTime: '10:00',
      cafes: [],
      selectedCafeId: null,
      selectedHallId: null,
      isAdmin: false,
      isAssistant: false,
      isSuperAdmin: false,
      userRole: null,
      weekDays: ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'],
      isMobileView: false,
      mobileBreakpoint: 768,
      selectedMonth: now.getMonth(),
      selectedYear: currentYear,
      showCancelled: false,
      months: [
        'Январь', 'Февраль', 'Март', 'Апрель',
        'Май', 'Июнь', 'Июль', 'Август',
        'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь',
      ],
      yearRange: Array.from({ length: 5 }, (_, i) => currentYear - 1 + i),
      showEventsModal: false,
      showCreateModal: false,
      showEditModal: false,
      selectedDayEvents: [],
      clickTimeout: null,
      editingBooking: null,
      showCancelConfirmModal: false,
      bookingToCancel: null,
      confirmationBooking: null,
      showDeleteModal: false,
      bookingToDelete: null,
      successMessage: '',
      showSuccessMessage: false,
      showPrepaymentModal: false,
      prepaymentBooking: null,
      showManualSyncModal: false,
      showPushModal: false,
      pushBooking: null,
    }
  },
  computed: {
    activeIikoCafe() {
      if (this.isSuperAdmin) {
        if (this.selectedCafeId !== null) {
          const cafe = this.cafes.find((c) => c.id === this.selectedCafeId)
          return cafe && cafe.iiko_enabled ? cafe : null
        }
        const enabledCafes = this.cafes.filter((c) => c.iiko_enabled)
        return enabledCafes.length === 1 ? enabledCafes[0] : null
      }
      const ownCafe = this.cafes[0]
      return ownCafe && ownCafe.iiko_enabled ? ownCafe : null
    },
    availableHalls() {
      let targetCafe = null
      if (this.isSuperAdmin) {
        if (this.selectedCafeId) {
          targetCafe = this.cafes.find((c) => c.id === this.selectedCafeId)
        } else if (this.cafes.length === 1) {
          targetCafe = this.cafes[0]
        }
      } else {
        targetCafe = this.cafes[0]
      }
      if (!targetCafe || !Array.isArray(targetCafe.halls)) return []
      return targetCafe.halls.filter((h) => h.is_active)
    },
    calendarDays() {
      const firstDayOfMonth = startOfMonth(this.currentDate)
      const end = endOfMonth(this.currentDate)

      let startDate = firstDayOfMonth
      const dayOfWeek = getDay(firstDayOfMonth)
      if (dayOfWeek !== 1) {
        startDate = subDays(firstDayOfMonth, dayOfWeek === 0 ? 6 : dayOfWeek - 1)
      }

      let endDate = end
      const lastDayOfWeek = getDay(end)
      if (lastDayOfWeek !== 0) {
        endDate = addDays(end, 7 - lastDayOfWeek)
      }

      const days = eachDayOfInterval({ start: startDate, end: endDate })

      return days.map((date) => {
        const dayIso = format(date, 'yyyy-MM-dd')
        const dayEvents = this.bookings
          .filter((booking) => {
            if (!this.showCancelled && booking.event_status === 'cancelled') {
              return false
            }
            if (this.selectedHallId !== null && booking.hall !== this.selectedHallId) {
              return false
            }
            return booking.date === dayIso
          })
          .sort((a, b) => (a.time || '').localeCompare(b.time || ''))

        const dow = getDay(date)
        return {
          iso: dayIso,
          date,
          dayNumber: date.getDate(),
          isToday: isToday(date),
          isOtherMonth: !isSameMonth(date, this.currentDate),
          isWeekend: dow === 0 || dow === 6,
          events: dayEvents,
        }
      })
    },
    monthBookingsCount() {
      return this.calendarDays
        .filter((d) => !d.isOtherMonth)
        .reduce((sum, d) => sum + d.events.length, 0)
    },
    formatSelectedDate() {
      return format(this.selectedDate, 'd MMMM yyyy', { locale: ru })
    },
  },
  methods: {
    notify(msg) {
      this.successMessage = msg
      this.showSuccessMessage = true
      setTimeout(() => {
        this.showSuccessMessage = false
        this.successMessage = ''
      }, 3000)
    },
    async fetchUserRole() {
      try {
        const response = await axios.get('/api/user/')
        this.isAdmin = response.data.role === 'admin'
        this.isAssistant = response.data.role === 'assistant'
        this.isSuperAdmin = response.data.is_superuser
        this.userRole = response.data.role
        await this.fetchCafes()
      } catch (error) {
        console.error('Error fetching user role:', error)
        this.error = 'Ошибка при получении роли пользователя'
      }
    },
    onCafeChange() {
      this.selectedHallId = null
      this.fetchBookings()
    },
    async fetchCafes() {
      try {
        const response = await axios.get('/api/cafes/')
        this.cafes = response.data
      } catch (error) {
        console.error('Error fetching cafes:', error)
      }
    },
    async fetchBookings() {
      try {
        this.loading = true
        this.error = null
        let url = '/api/bookings/'
        if (this.selectedCafeId) {
          url += `?cafe=${this.selectedCafeId}`
        }
        const response = await axios.get(url)
        this.bookings = response.data
      } catch (error) {
        if (error.response?.status === 404) {
          this.error = 'Сервис бронирований недоступен'
        } else if (error.response?.status === 401) {
          this.error = 'Требуется авторизация'
        } else {
          this.error = 'Ошибка при загрузке бронирований'
        }
      } finally {
        this.loading = false
      }
    },
    buildEventTooltip(event) {
      const parts = [this.formatTime(event.time)]
      const hall = event.hall_data?.name || event.section_name || event.hall_info
      if (hall) parts.push(hall)
      if (event.table_info) parts.push(event.table_info)
      parts.push(event.event_name || event.client_name || 'Без названия')
      return parts.filter(Boolean).join(' · ')
    },
    statusLabel(st) {
      if (st === 'confirmed') return 'Подтверждён кодом'
      if (st === 'cancelled') return 'Отменён'
      return 'Ожидает код'
    },
    getFinalPrice(booking) {
      if (Number(booking.discount || 0) === 0 && booking.total_price != null) {
        return Number(booking.total_price) || 0
      }
      return Number(booking.final_price ?? booking.total_price_with_discount ?? booking.total_price) || 0
    },
    formatTime(time) {
      if (!time) return ''
      return time.slice(0, 5)
    },
    calculateEndTime(booking) {
      if (!booking.time || !booking.duration_hours) return ''
      const [hours, minutes] = booking.time.split(':').map(Number)
      const date = new Date(2000, 0, 1, hours, minutes)
      date.setHours(date.getHours() + booking.duration_hours)
      return `${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}`
    },
    formatPrice(price) {
      return `${Number(price || 0).toLocaleString()} ₸`
    },
    formatDateTime(datetime) {
      if (!datetime) return '—'
      return new Date(datetime).toLocaleString('ru-RU', {
        day: '2-digit',
        month: '2-digit',
        year: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
      })
    },
    onDayClick(day) {
      if (this.clickTimeout) {
        clearTimeout(this.clickTimeout)
        this.clickTimeout = null
        return
      }
      this.clickTimeout = setTimeout(() => {
        this.clickTimeout = null
        this.showDayEvents(day)
      }, 240)
    },
    showEventDetails(event, day) {
      if (this.clickTimeout) {
        clearTimeout(this.clickTimeout)
        this.clickTimeout = null
      }
      this.selectedDate = day.date
      this.selectedDayEvents = [event]
      this.showEventsModal = true
      this.showCreateModal = false
    },
    showDayEvents(day) {
      this.selectedDate = day.date
      this.selectedDayEvents = day.events
      this.showEventsModal = true
      this.showCreateModal = false
    },
    onDayDoubleClick(day) {
      if (this.clickTimeout) {
        clearTimeout(this.clickTimeout)
        this.clickTimeout = null
      }
      if (!this.isAdmin && !this.isAssistant) return
      this.openCreateForDate(day.date)
    },
    openCreateForDate(date) {
      this.selectedDate = date || new Date()
      this.selectedTime = '10:00'
      this.editingBooking = null
      this.showEventsModal = false
      this.showEditModal = false
      this.showCreateModal = true
    },
    previousMonth() {
      if (this.selectedMonth === 0) {
        this.selectedYear--
        this.selectedMonth = 11
      } else {
        this.selectedMonth--
      }
      if (!this.yearRange.includes(this.selectedYear)) {
        this.yearRange.unshift(this.selectedYear)
      }
      this.onDateChange()
    },
    nextMonth() {
      if (this.selectedMonth === 11) {
        this.selectedYear++
        this.selectedMonth = 0
      } else {
        this.selectedMonth++
      }
      if (!this.yearRange.includes(this.selectedYear)) {
        this.yearRange.push(this.selectedYear)
      }
      this.onDateChange()
    },
    goToToday() {
      const now = new Date()
      this.selectedYear = now.getFullYear()
      this.selectedMonth = now.getMonth()
      this.onDateChange()
    },
    onDateChange() {
      this.currentDate = new Date(this.selectedYear, this.selectedMonth, 1)
    },
    closeModal() {
      this.showEventsModal = false
      this.showCreateModal = false
      this.showEditModal = false
      this.editingBooking = null
      this.selectedDayEvents = []
    },
    editBooking(event) {
      this.editingBooking = { ...event }
      this.selectedDate = new Date(event.date)
      this.selectedTime = event.time
      this.showEventsModal = false
      this.showCreateModal = false
      this.showEditModal = true
    },
    showConfirmationForm(booking) {
      if (!this.isAdmin && !this.isAssistant) {
        this.error = 'Только администратор или ассистент могут подтверждать заявки'
        return
      }
      if (booking.event_status === 'confirmed') {
        this.error = 'Заявка уже подтверждена'
        return
      }
      this.error = null
      this.confirmationBooking = booking
    },
    closeConfirmationForm() {
      this.confirmationBooking = null
    },
    onBookingConfirmed(bookingId) {
      const booking = this.bookings.find((b) => b.id === bookingId)
      if (booking) {
        booking.event_status = 'confirmed'
      }
      this.closeConfirmationForm()
      this.closeModal()
      this.fetchBookings()
      this.notify('Заявка подтверждена')
    },
    cancelDelete() {
      this.showDeleteModal = false
      this.bookingToDelete = null
    },
    async onBookingCreated() {
      this.closeModal()
      await this.fetchBookings()
      this.notify('Заявка создана')
    },
    async onBookingUpdated() {
      this.closeModal()
      await this.fetchBookings()
      this.notify('Заявка обновлена')
    },
    onBookingDeleted() {
      this.fetchBookings()
    },
    showCancelConfirmation(bookingId) {
      this.bookingToCancel = bookingId
      this.showCancelConfirmModal = true
    },
    closeCancelConfirmation() {
      this.showCancelConfirmModal = false
      this.bookingToCancel = null
    },
    onBookingCancelled(data) {
      const booking = this.bookings.find((b) => b.id === data.id)
      if (booking) {
        booking.event_status = 'cancelled'
        booking.client_comment = data.client_comment
        booking.modified_at = data.modified_at
      }
      this.closeModal()
      this.fetchBookings()
      this.notify('Заявка отменена')
    },
    openPrepaymentModal(booking) {
      this.prepaymentBooking = booking
      this.showPrepaymentModal = true
    },
    closePrepaymentModal() {
      this.showPrepaymentModal = false
      this.prepaymentBooking = null
    },
    async onPrepaymentSuccess() {
      this.showPrepaymentModal = false
      this.prepaymentBooking = null
      await this.fetchBookings()
      this.notify('Предоплата обновлена')
    },
    async onIikoEditPolicyUpdated(newValue) {
      if (this.activeIikoCafe) {
        this.activeIikoCafe.iiko_allow_edit_imported = newValue
      }
      await this.fetchBookings()
      this.notify(
        newValue
          ? 'Редактирование заявок из iiko разрешено'
          : 'Заявки из iiko переведены в режим только чтение'
      )
    },
    onManualSyncTriggered(res) {
      this.notify(res?.message || 'Синхронизация с iikoCloud запущена. Обновляем календарь...')
      setTimeout(() => {
        this.fetchBookings()
      }, 3500)
    },
    openPushToIikoModal(booking) {
      this.pushBooking = booking
      this.showPushModal = true
    },
    closePushToIikoModal() {
      this.showPushModal = false
      this.pushBooking = null
    },
    async onBookingPushedToIiko(res) {
      this.notify(res?.message || 'Банкет отправлен в iikoCloud')
      await this.fetchBookings()
    },
    handleError(errorMessage) {
      this.error = errorMessage
    },
    showCopiedMessage() {
      this.notify('Номер телефона скопирован')
    },
    checkMobileView() {
      this.isMobileView = window.innerWidth <= this.mobileBreakpoint
    },
  },
  async created() {
    await this.fetchUserRole()
    await this.fetchBookings()
    this.checkMobileView()
    window.addEventListener('resize', this.checkMobileView)
  },
  beforeUnmount() {
    window.removeEventListener('resize', this.checkMobileView)
  },
}
</script>

<style scoped>
.calendar-page {
  display: flex;
  flex-direction: column;
  gap: 1.15rem;
}

/* Шапка */
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  gap: 1rem;
  flex-wrap: wrap;
}

.title-row {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  flex-wrap: wrap;
}

.page-heading {
  font-size: 1.5rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--text-primary);
  margin: 0;
}

.count-pill {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 28px;
  height: 24px;
  padding: 0 0.6rem;
  border-radius: 999px;
  background: var(--accent-soft, rgba(79, 70, 229, 0.12));
  color: var(--accent-text, var(--accent));
  font-size: 0.78rem;
  font-weight: 700;
}

.page-subtitle {
  margin: 0.25rem 0 0;
  font-size: 0.88rem;
  color: var(--text-muted);
}

.header-right {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  flex-wrap: wrap;
}

.modern-select {
  padding: 0.52rem 0.82rem;
  border-radius: var(--radius-sm, 8px);
  border: 1px solid var(--border-strong, var(--border-color));
  background: var(--bg-surface);
  color: var(--text-primary);
  font-size: 0.88rem;
  cursor: pointer;
}

.btn-primary,
.btn-outline {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  padding: 0.54rem 0.92rem;
  border-radius: var(--radius-sm, 8px);
  font-size: 0.88rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.18s ease;
}

.btn-primary.sm,
.btn-outline.sm {
  padding: 0.4rem 0.72rem;
  font-size: 0.82rem;
}

.btn-primary {
  background: var(--accent);
  color: #ffffff;
  border: 1px solid transparent;
  box-shadow: 0 2px 8px rgba(79, 70, 229, 0.25);
}

.btn-primary:hover {
  background: var(--accent-hover, var(--accent));
  transform: translateY(-1px);
}

.btn-outline {
  background: var(--bg-surface);
  color: var(--text-primary);
  border: 1px solid var(--border-strong, var(--border-color));
}

.btn-outline:hover {
  background: var(--bg-hover);
  border-color: var(--accent);
}

.btn-outline.accent {
  color: var(--accent-text, var(--accent));
  border-color: var(--accent);
  background: var(--accent-soft, rgba(79, 70, 229, 0.08));
}

/* Тулбар залов и легенды */
.toolbar-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.85rem;
  flex-wrap: wrap;
  padding: 0.75rem 0.95rem;
  background: var(--bg-surface);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md, 12px);
  box-shadow: var(--shadow-sm);
}

.hall-filter-bar {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  flex-wrap: wrap;
}

.hall-filter-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  padding: 0.36rem 0.75rem;
  border-radius: 999px;
  border: 1px solid var(--border-color);
  background: var(--bg-surface-2);
  color: var(--text-secondary);
  font-size: 0.82rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.15s ease;
}

.hall-filter-pill:hover {
  border-color: var(--accent);
  color: var(--text-primary);
}

.hall-filter-pill.active {
  border-color: var(--accent);
  background: var(--accent-soft, rgba(79, 70, 229, 0.12));
  color: var(--text-primary);
  font-weight: 600;
}

.hall-color-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  flex-shrink: 0;
  display: inline-block;
}

.toolbar-right {
  display: flex;
  align-items: center;
  gap: 1rem;
  flex-wrap: wrap;
  margin-left: auto;
}

.legend-inline {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  font-size: 0.8rem;
  color: var(--text-muted);
}

.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
}

.legend-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
}

.legend-dot.confirmed {
  background: var(--success, #16a34a);
}

.legend-dot.pending {
  background: var(--warning, #f59e0b);
}

.toggle-check {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  font-size: 0.84rem;
  color: var(--text-secondary);
  cursor: pointer;
  user-select: none;
}

.toggle-check input[type='checkbox'] {
  width: 1rem;
  height: 1rem;
  accent-color: var(--accent);
}

/* Состояния */
.state-box {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.6rem;
  padding: 2.25rem 1.25rem;
  background: var(--bg-surface);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md, 12px);
  color: var(--text-muted);
}

.state-box.error {
  background: var(--danger-soft);
  border-color: var(--danger);
  color: var(--danger-text);
  padding: 0.9rem 1.1rem;
  justify-content: flex-start;
}

/* Карточка календаря */
.calendar-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md, 12px);
  box-shadow: var(--shadow-sm);
  padding: 1rem 1.15rem 1.15rem;
  display: flex;
  flex-direction: column;
  gap: 0.85rem;
}

.month-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  flex-wrap: wrap;
}

.month-nav-group {
  display: flex;
  align-items: center;
  gap: 0.55rem;
}

.nav-icon-btn {
  width: 36px;
  height: 36px;
  border-radius: 9px;
  border: 1px solid var(--border-color);
  background: var(--bg-surface-2);
  color: var(--text-primary);
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: all 0.15s ease;
}

.nav-icon-btn:hover {
  border-color: var(--accent);
  color: var(--accent-text, var(--accent));
}

.date-selector {
  display: flex;
  align-items: center;
  gap: 0.45rem;
}

.month-select {
  min-width: 130px;
  font-weight: 600;
}

.year-select {
  min-width: 84px;
  font-weight: 600;
}

/* Дни недели */
.calendar-weekdays {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 0.45rem;
}

.weekday {
  text-align: center;
  font-size: 0.78rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--text-muted);
  padding: 0.35rem 0;
}

.weekday.weekend {
  color: var(--accent-text, var(--accent));
}

/* Сетка дней */
.calendar-days {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 0.45rem;
}

.calendar-day {
  min-height: 112px;
  min-width: 0;
  padding: 0.45rem;
  border-radius: 10px;
  border: 1px solid var(--border-color);
  background: var(--bg-surface);
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease, box-shadow 0.15s ease;
}

.calendar-day.weekend {
  background: var(--bg-surface-2);
}

.calendar-day:hover {
  border-color: var(--accent);
  box-shadow: 0 2px 8px rgba(79, 70, 229, 0.1);
}

.calendar-day.other-month {
  opacity: 0.42;
}

.calendar-day.today {
  border-color: var(--accent);
  background: var(--accent-soft, rgba(79, 70, 229, 0.07));
}

.day-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.25rem;
}

.day-number {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 24px;
  height: 24px;
  padding: 0 4px;
  border-radius: 999px;
  font-size: 0.84rem;
  font-weight: 600;
  color: var(--text-primary);
}

.calendar-day.today .day-number {
  background: var(--accent);
  color: #ffffff;
  font-weight: 700;
}

.day-count-badge {
  font-size: 0.7rem;
  font-weight: 700;
  padding: 1px 6px;
  border-radius: 999px;
  background: var(--bg-surface-2);
  border: 1px solid var(--border-color);
  color: var(--text-muted);
}

.day-events-list {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  max-height: 92px;
  overflow-y: auto;
  min-width: 0;
}

.event-chip {
  display: flex;
  align-items: center;
  gap: 0.28rem;
  padding: 0.22rem 0.38rem;
  border-radius: 6px;
  border-left: 3px solid transparent;
  font-size: 0.74rem;
  line-height: 1.2;
  min-width: 0;
  cursor: pointer;
  transition: transform 0.12s ease, filter 0.12s ease;
}

.event-chip:hover {
  transform: translateY(-1px);
  filter: brightness(0.96);
}

.event-chip.confirmed {
  background: var(--success-soft);
  color: var(--success-text);
  border-left-color: var(--success, #16a34a);
}

.event-chip.not_confirmed {
  background: var(--warning-soft);
  color: var(--warning-text);
  border-left-color: var(--warning, #f59e0b);
}

.event-chip.cancelled {
  background: var(--bg-surface-2);
  color: var(--text-muted);
  border-left-color: var(--border-strong, #94a3b8);
  text-decoration: line-through;
  opacity: 0.75;
}

.event-hall-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  flex-shrink: 0;
}

.event-chip-time {
  font-weight: 700;
  flex-shrink: 0;
  font-variant-numeric: tabular-nums;
}

.event-chip-title {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  min-width: 0;
}

/* Модальное окно событий дня */
.cal-modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.58);
  backdrop-filter: blur(4px);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 1rem;
  z-index: 2000;
}

.cal-modal-card {
  width: 100%;
  max-width: 640px;
  max-height: 88vh;
  display: flex;
  flex-direction: column;
  background: var(--bg-surface);
  color: var(--text-primary);
  border: 1px solid var(--border-color);
  border-radius: 14px;
  box-shadow: 0 24px 48px rgba(15, 23, 42, 0.28);
  overflow: hidden;
}

.cal-modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  padding: 1rem 1.2rem;
  border-bottom: 1px solid var(--border-color);
  background: var(--bg-surface-2);
}

.cal-modal-title-wrap {
  display: flex;
  align-items: center;
  gap: 0.55rem;
  min-width: 0;
}

.cal-modal-title-wrap h3 {
  margin: 0;
  font-size: 1.05rem;
  font-weight: 700;
  color: var(--text-primary);
}

.cal-modal-header-actions {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  flex-shrink: 0;
}

.cal-modal-close {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  border: none;
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.cal-modal-close:hover {
  background: var(--border-color);
  color: var(--text-primary);
}

.cal-modal-body {
  padding: 1.1rem 1.2rem;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
}

.empty-day-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 0.75rem;
  padding: 2rem 1rem;
  color: var(--text-muted);
}

.empty-day-box i {
  font-size: 2rem;
  opacity: 0.55;
}

.empty-day-box p {
  margin: 0;
}

.modal-events-stack {
  display: flex;
  flex-direction: column;
  gap: 0.95rem;
}

.event-detail-card {
  display: flex;
  flex-direction: column;
  gap: 0.8rem;
  padding: 1rem 1.05rem;
  border-radius: 12px;
  background: var(--bg-surface);
  border: 1px solid var(--border-color);
  border-top: 3px solid var(--card-accent, var(--accent));
  box-shadow: var(--shadow-sm);
}

.event-detail-card.cancelled {
  opacity: 0.75;
}

.ev-card-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 0.65rem;
}

.ev-title-block {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  min-width: 0;
  flex: 1;
}

.ev-title-block h4 {
  margin: 0;
  font-size: 1rem;
  font-weight: 700;
  color: var(--text-primary);
  word-break: break-word;
}

.ev-badges-row {
  display: flex;
  align-items: center;
  gap: 0.35rem;
  flex-wrap: wrap;
}

.source-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  padding: 0.14rem 0.48rem;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 700;
  background: rgba(14, 165, 233, 0.15);
  color: #0284c7;
}

.source-pill.pushed {
  border: 1px solid rgba(16, 185, 129, 0.35);
  background: var(--success-soft, rgba(16, 185, 129, 0.14));
  color: var(--success, #059669);
  cursor: pointer;
}

.action-pill.iiko-push {
  background: var(--accent-soft, rgba(59, 130, 246, 0.14));
  color: var(--accent);
  border-color: rgba(59, 130, 246, 0.28);
}

.action-pill.iiko-push:hover {
  background: var(--accent);
  color: #ffffff;
}

.iiko-status-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.28rem;
  padding: 0.14rem 0.5rem;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 600;
  background: var(--info-soft, rgba(14, 165, 233, 0.14));
  color: var(--info-text, #0284c7);
}

.iiko-status-pill.started,
.iiko-status-pill.confirmed {
  background: rgba(99, 102, 241, 0.14);
  color: #4f46e5;
}

.iiko-status-pill.closed {
  background: var(--bg-surface-2, rgba(148, 163, 184, 0.18));
  color: var(--text-secondary);
}

.iiko-status-pill.cancelled {
  background: var(--danger-soft, rgba(239, 68, 68, 0.14));
  color: var(--danger, #dc2626);
}

.meta-tag {
  display: inline-flex;
  align-items: center;
  gap: 0.28rem;
  padding: 0.14rem 0.48rem;
  border-radius: 6px;
  font-size: 0.72rem;
  font-weight: 600;
  background: var(--bg-surface-2);
  border: 1px solid var(--border-color);
  color: var(--text-muted);
}

.status-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.32rem;
  padding: 0.24rem 0.6rem;
  border-radius: 999px;
  font-size: 0.75rem;
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
}

.status-pill.confirmed {
  background: var(--success-soft);
  color: var(--success-text);
}

.status-pill.not_confirmed {
  background: var(--warning-soft);
  color: var(--warning-text);
}

.status-pill.cancelled {
  background: var(--danger-soft);
  color: var(--danger-text);
}

.ev-chips-row {
  display: flex;
  align-items: center;
  gap: 0.42rem;
  flex-wrap: wrap;
}

.info-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.28rem 0.58rem;
  border-radius: 8px;
  background: var(--bg-surface-2);
  border: 1px solid var(--border-color);
  color: var(--text-secondary);
  font-size: 0.8rem;
}

.info-chip i {
  font-size: 0.75rem;
  color: var(--text-muted);
}

.info-chip.primary-chip {
  color: var(--text-primary);
}

.info-chip.primary-chip i {
  color: var(--accent);
}

.info-chip.accent-chip {
  background: var(--accent-soft, rgba(79, 70, 229, 0.1));
  border-color: transparent;
  color: var(--accent-text, var(--accent));
  font-weight: 600;
}

.info-chip.accent-chip i {
  color: var(--accent-text, var(--accent));
}

.ev-meta-stack {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.client-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem 0.75rem;
  flex-wrap: wrap;
  padding: 0.48rem 0.65rem;
  background: var(--bg-surface-2);
  border: 1px solid var(--border-color);
  border-radius: 9px;
}

.client-name-wrap {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  min-width: 0;
  flex: 1 1 140px;
  color: var(--text-primary);
  font-size: 0.88rem;
  font-weight: 600;
}

.client-name-wrap i {
  color: var(--text-muted);
  font-size: 0.82rem;
}

.client-name-text {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.phone-wrap {
  font-size: 0.85rem;
  color: var(--accent-text, var(--accent));
  font-weight: 500;
}

.muted-value {
  color: var(--text-muted);
  font-size: 0.8rem;
}

.venue-box {
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
  padding: 0.48rem 0.65rem;
  border-radius: 9px;
  background: var(--bg-surface-2);
  border: 1px solid var(--border-color);
}

.venue-hall-pill,
.venue-hall-text {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  font-size: 0.85rem;
  font-weight: 600;
  color: var(--text-primary);
  word-break: break-word;
}

.venue-hall-text i {
  color: var(--accent);
}

.venue-tables-text {
  display: flex;
  align-items: flex-start;
  gap: 0.42rem;
  font-size: 0.8rem;
  color: var(--text-muted);
  word-break: break-word;
}

.venue-tables-text i {
  margin-top: 2px;
  font-size: 0.74rem;
}

.finance-strip {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.45rem;
}

.finance-cell {
  display: flex;
  flex-direction: column;
  gap: 0.12rem;
  padding: 0.48rem 0.55rem;
  border-radius: 8px;
  background: var(--bg-surface-2);
  border: 1px solid var(--border-color);
  min-width: 0;
}

.finance-label {
  font-size: 0.7rem;
  font-weight: 500;
  color: var(--text-muted);
  text-transform: uppercase;
}

.finance-value {
  font-size: 0.86rem;
  font-weight: 700;
  color: var(--text-primary);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.finance-value.success {
  color: var(--success-text, var(--success));
}

.finance-value.accent {
  color: var(--accent-text, var(--accent));
}

.ev-extra-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.55rem 0.75rem;
}

.ev-extra-grid > div {
  display: flex;
  flex-direction: column;
  gap: 0.12rem;
  min-width: 0;
}

.ev-extra-grid > div.full-span {
  grid-column: 1 / -1;
}

.detail-label {
  font-size: 0.7rem;
  font-weight: 600;
  color: var(--text-muted);
  text-transform: uppercase;
}

.detail-value {
  font-size: 0.84rem;
  color: var(--text-primary);
  word-break: break-word;
}

.ev-comment-box {
  padding: 0.65rem 0.75rem;
  border-radius: 9px;
  background: var(--bg-surface-2);
  border: 1px solid var(--border-color);
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
}

.ev-comment-text {
  margin: 0;
  font-size: 0.85rem;
  color: var(--text-primary);
  white-space: pre-wrap;
  word-break: break-word;
}

.ev-comment-meta {
  display: flex;
  justify-content: space-between;
  gap: 0.5rem;
  flex-wrap: wrap;
  font-size: 0.74rem;
  color: var(--text-muted);
}

.ev-actions-bar {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  flex-wrap: wrap;
  padding-top: 0.65rem;
  border-top: 1px solid var(--border-color);
}

.action-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.38rem;
  padding: 0.44rem 0.78rem;
  border-radius: 8px;
  border: none;
  font-size: 0.82rem;
  font-weight: 600;
  cursor: pointer;
  transition: transform 0.15s ease, opacity 0.15s ease;
}

.action-pill:hover {
  transform: translateY(-1px);
  opacity: 0.92;
}

.action-pill.success {
  background: var(--success-soft);
  color: var(--success-text);
}

.action-pill.info {
  background: rgba(14, 165, 233, 0.15);
  color: #0284c7;
}

.action-pill.warning {
  background: var(--warning-soft);
  color: var(--warning-text);
}

.action-pill.danger {
  background: var(--danger-soft);
  color: var(--danger-text);
}

/* Тост */
.toast-success {
  position: fixed;
  bottom: 1.5rem;
  right: 1.5rem;
  display: inline-flex;
  align-items: center;
  gap: 0.55rem;
  padding: 0.75rem 1.15rem;
  border-radius: 10px;
  background: var(--success, #16a34a);
  color: #ffffff;
  font-size: 0.88rem;
  font-weight: 600;
  box-shadow: var(--shadow-lg, 0 12px 28px rgba(0, 0, 0, 0.2));
  z-index: 2200;
}

.fade-enter-active,
.fade-leave-active {
  transition: all 0.25s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
  transform: translateY(10px);
}

@media (max-width: 900px) {
  .calendar-day {
    min-height: 86px;
    padding: 0.32rem;
  }
}

@media (max-width: 768px) {
  .calendar-card {
    padding: 0.75rem;
  }

  .calendar-weekdays,
  .calendar-days {
    gap: 0.25rem;
  }

  .calendar-day {
    min-height: 70px;
    padding: 0.25rem;
    border-radius: 7px;
  }

  .day-number {
    font-size: 0.76rem;
    min-width: 20px;
    height: 20px;
  }

  .day-count-badge {
    font-size: 0.62rem;
    padding: 0 4px;
  }

  .event-chip {
    padding: 0.15rem 0.25rem;
    font-size: 0.65rem;
    justify-content: center;
  }

  .toolbar-right {
    margin-left: 0;
  }

  .finance-strip {
    grid-template-columns: 1fr;
  }

  .ev-extra-grid {
    grid-template-columns: 1fr;
  }
}
</style>
