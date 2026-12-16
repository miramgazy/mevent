<template>
  <div class="bookings-page">
    <!-- Шапка страницы -->
    <div class="page-header">
      <div class="header-left">
        <div class="title-row">
          <h1 class="page-heading">Действующие заявки</h1>
          <span class="count-pill">{{ visibleBookings.length }}</span>
        </div>
        <p class="page-subtitle">Предстоящие банкеты, резервы и контроль предоплат</p>
      </div>

      <div class="header-right">
        <select
          v-if="isSuperAdmin"
          v-model="selectedCafeId"
          class="modern-select"
          @change="selectedHallId = null"
        >
          <option :value="null">Все заведения</option>
          <option v-for="cafe in cafes" :key="cafe.id" :value="cafe.id">
            {{ cafe.name }}
          </option>
        </select>

        <select v-if="availableHalls.length" v-model="selectedHallId" class="modern-select">
          <option :value="null">Все залы</option>
          <option v-for="hall in availableHalls" :key="hall.id" :value="hall.id">
            {{ hall.name }}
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
          @click="openCreateForm"
        >
          <i class="fas fa-plus"></i>
          <span>Новая заявка</span>
        </button>
      </div>
    </div>

    <!-- Панель поиска и фильтра статуса -->
    <div class="toolbar-card">
      <div class="search-field">
        <i class="fas fa-search"></i>
        <input
          v-model="searchQuery"
          type="text"
          placeholder="Поиск по клиенту, мероприятию, телефону, залу или столу..."
        />
        <button
          v-if="searchQuery"
          type="button"
          class="clear-search-btn"
          @click="searchQuery = ''"
          aria-label="Очистить поиск"
        >
          <i class="fas fa-times"></i>
        </button>
      </div>

      <div class="status-pills">
        <button
          v-for="opt in statusFilterOptions"
          :key="opt.value"
          type="button"
          :class="['pill-btn', { active: statusFilter === opt.value }]"
          @click="statusFilter = opt.value"
        >
          {{ opt.label }}
        </button>
      </div>
    </div>

    <!-- Состояния загрузки / ошибки -->
    <div v-if="loading" class="state-box">
      <i class="fas fa-spinner fa-spin"></i>
      <span>Загрузка заявок...</span>
    </div>
    <div v-if="error" class="state-box error">
      <i class="fas fa-exclamation-triangle"></i>
      <span>{{ error }}</span>
    </div>

    <!-- Сетка современных карточек -->
    <div v-if="!loading && visibleBookings.length" class="bookings-grid">
      <article
        v-for="booking in visibleBookings"
        :key="booking.id"
        class="booking-card"
        :style="{ '--card-accent': booking.hall_data?.color || 'var(--accent)' }"
      >
        <!-- Верхняя шапка карточки -->
        <div class="card-top" @click="toggleBookingDetails(booking)">
          <div class="card-title-block">
            <div class="card-title-line">
              <h3 class="card-title">{{ booking.event_name || 'Без названия' }}</h3>
            </div>
            <div class="card-badges-row">
              <span v-if="booking.source === 'iiko'" class="source-pill">
                <i v-if="booking.can_edit === false" class="fas fa-lock"></i>
                iiko
              </span>
              <button
                v-else-if="booking.external_id"
                type="button"
                class="source-pill pushed"
                title="Отправлено в iikoCloud — нажмите, чтобы проверить статус"
                @click.stop="openPushToIikoModal(booking)"
              >
                <i class="fas fa-cloud-upload-alt"></i>
                Отправлено в iiko
              </button>
              <span v-if="booking.external_number" class="meta-tag">
                № {{ booking.external_number }}
              </span>
              <span v-if="isSuperAdmin && booking.cafe?.name" class="meta-tag cafe-tag">
                <i class="fas fa-store"></i>
                {{ booking.cafe.name }}
              </span>
            </div>
          </div>

          <div class="card-statuses-col">
            <span :class="['status-pill', booking.event_status]" title="Подтверждение заявки клиентом через код">
              <i
                :class="
                  booking.event_status === 'confirmed'
                    ? 'fas fa-shield-alt'
                    : booking.event_status === 'cancelled'
                    ? 'fas fa-ban'
                    : 'fas fa-hourglass-half'
                "
              ></i>
              <span>{{ booking.event_status === 'confirmed' ? 'Подтверждён кодом' : booking.event_status === 'cancelled' ? 'Отменён' : 'Ожидает код' }}</span>
            </span>
            <span
              v-if="booking.iiko_status_label"
              :class="['iiko-status-pill', booking.event_status === 'cancelled' ? 'cancelled' : (booking.iiko_status || '').toLowerCase()]"
              title="Статус банкета на кассе iiko"
            >
              <i class="fas fa-cash-register"></i>
              <span>{{ booking.iiko_status_label }}</span>
            </span>
          </div>
        </div>

        <!-- Дата, время, гости, блюда -->
        <div class="schedule-strip">
          <span class="info-chip primary-chip">
            <i class="fas fa-calendar-day"></i>
            <strong>{{ formatDate(booking.date) }}</strong>
          </span>
          <span class="info-chip">
            <i class="fas fa-clock"></i>
            <span>{{ formatTime(booking.time) }} · {{ booking.duration_hours || 0 }} ч.</span>
          </span>
          <span class="info-chip">
            <i class="fas fa-users"></i>
            <span>{{ booking.number_of_people || 0 }} чел.</span>
          </span>
          <span v-if="booking.items && booking.items.length" class="info-chip accent-chip">
            <i class="fas fa-utensils"></i>
            <span>Блюд: {{ booking.items.length }}</span>
          </span>
        </div>

        <!-- Контакт и зал/столы -->
        <div class="card-meta-stack">
          <div class="meta-row client-row">
            <div class="client-name-wrap">
              <i class="fas fa-user"></i>
              <span class="client-name-text" :title="booking.client_name">{{ booking.client_name || 'Гость' }}</span>
            </div>
            <div class="phone-wrap" @click.stop>
              <PhoneActions
                v-if="booking.client_phone"
                :phone-number="booking.client_phone"
                @copied="showCopiedMessage"
                @error="handleError"
              />
              <span v-else class="muted-value">Нет телефона</span>
            </div>
          </div>

          <div
            v-if="booking.hall_data || booking.section_name || booking.hall_info || booking.table_info"
            class="venue-box"
          >
            <div v-if="booking.hall_data" class="venue-hall-pill">
              <span class="hall-dot-sm" :style="{ backgroundColor: booking.hall_data.color }"></span>
              <span>{{ booking.hall_data.name }}</span>
            </div>
            <div v-else-if="booking.section_name || booking.hall_info" class="venue-hall-text">
              <i class="fas fa-door-open"></i>
              <span>{{ booking.section_name || booking.hall_info }}</span>
            </div>

            <div v-if="booking.table_info" class="venue-tables-text">
              <i class="fas fa-chair"></i>
              <span>{{ booking.table_info }}</span>
            </div>
          </div>
        </div>

        <!-- Компактная финансовая сводка -->
        <div class="finance-strip">
          <div class="finance-cell">
            <span class="finance-label">Итого</span>
            <strong class="finance-value">{{ formatPrice(getFinalPrice(booking)) }}</strong>
          </div>
          <div class="finance-cell">
            <span class="finance-label">Предоплата</span>
            <strong class="finance-value success">{{ formatPrice(booking.prepayment) }}</strong>
          </div>
          <div class="finance-cell">
            <span class="finance-label">Остаток</span>
            <strong class="finance-value accent">{{ formatPrice(booking.remaining_payment) }}</strong>
          </div>
        </div>

        <!-- Раскрываемые детали -->
        <div v-if="booking.isExpanded" class="booking-details">
          <div class="details-grid">
            <div class="detail-item">
              <span class="detail-label">Зал</span>
              <span class="detail-value">{{ booking.hall_data?.name || booking.section_name || booking.hall_info || 'Не указан' }}</span>
            </div>
            <div class="detail-item">
              <span class="detail-label">Стол(ы)</span>
              <span class="detail-value">{{ booking.table_info || 'Не указаны' }}</span>
            </div>
            <div class="detail-item">
              <span class="detail-label">Email</span>
              <span class="detail-value">{{ booking.client_email || 'Не указан' }}</span>
            </div>
            <div class="detail-item">
              <span class="detail-label">Автор / Источник</span>
              <span class="detail-value">{{ booking.assistant_name || (booking.source === 'iiko' ? 'iikoCloud' : 'Не указан') }}</span>
            </div>
            <div v-if="booking.iiko_status_label || booking.iiko_status" class="detail-item">
              <span class="detail-label">Статус в iiko</span>
              <span class="detail-value">{{ booking.iiko_status_label || booking.iiko_status }}</span>
            </div>
            <div v-if="booking.guests_coming_time" class="detail-item">
              <span class="detail-label">Приход гостей</span>
              <span class="detail-value">{{ formatDateTime(booking.guests_coming_time) }}</span>
            </div>
            <div v-if="booking.cancel_reason" class="detail-item full-span">
              <span class="detail-label">Причина отмены</span>
              <span class="detail-value">{{ booking.cancel_reason }}</span>
            </div>
            <div class="detail-item full-span">
              <span class="detail-label">Комментарий</span>
              <span class="detail-value">{{ booking.client_comment || 'Нет комментария' }}</span>
            </div>
          </div>

          <BookingItemsBlock :items="booking.items" />

          <div class="price-breakdown">
            <div class="price-row">
              <span>Цена за гостя</span>
              <strong>{{ formatPrice(booking.price_per_visitor) }}</strong>
            </div>
            <div class="price-row">
              <span>Сумма без скидки</span>
              <strong>{{ formatPrice(booking.total_price) }}</strong>
            </div>
            <div class="price-row">
              <span>Скидка ({{ booking.discount_type === 'percent' ? '%' : 'фикс.' }})</span>
              <strong>
                {{
                  booking.discount_type === 'percent'
                    ? `${booking.discount || 0}%`
                    : formatPrice(booking.discount)
                }}
              </strong>
            </div>
            <div class="price-row highlight">
              <span>Остаток к оплате</span>
              <strong>{{ formatPrice(booking.remaining_payment) }}</strong>
            </div>
          </div>
        </div>

        <!-- Подвал карточки с действиями -->
        <div class="card-footer" @click.stop>
          <button
            type="button"
            class="expand-toggle-btn"
            @click="toggleBookingDetails(booking)"
          >
            <i :class="['fas fa-chevron-down', { rotated: booking.isExpanded }]"></i>
            <span>{{ booking.isExpanded ? 'Свернуть' : 'Подробнее' }}</span>
          </button>

          <div class="card-icon-actions">
            <button
              v-if="booking.event_status === 'not_confirmed' && (isAdmin || isAssistant)"
              type="button"
              class="icon-btn success"
              title="Подтвердить"
              @click="showConfirmationForm(booking)"
            >
              <i class="fas fa-check"></i>
            </button>

            <button
              v-if="(isAdmin || isSuperAdmin) && booking.cafe?.iiko_enabled && !booking.external_id && booking.event_status !== 'cancelled'"
              type="button"
              class="icon-btn iiko-push"
              title="Отправить в iiko"
              @click="openPushToIikoModal(booking)"
            >
              <i class="fas fa-paper-plane"></i>
            </button>

            <button
              v-if="(isAssistant || isAdmin) && booking.can_edit !== false"
              type="button"
              class="icon-btn info"
              title="Предоплата"
              @click="openPrepaymentModal(booking)"
            >
              <i class="fas fa-money-bill-wave"></i>
            </button>

            <template v-if="isAdmin && booking.can_edit !== false">
              <button
                type="button"
                class="icon-btn warning"
                title="Редактировать"
                @click="editBooking(booking)"
              >
                <i class="fas fa-edit"></i>
              </button>
              <button
                type="button"
                class="icon-btn danger"
                title="Отменить"
                @click="showCancelConfirmation(booking.id)"
              >
                <i class="fas fa-ban"></i>
              </button>
            </template>
          </div>
        </div>
      </article>
    </div>

    <div v-else-if="!loading" class="state-box empty">
      <i class="fas fa-calendar-check"></i>
      <span>Действующих заявок по выбранным фильтрам нет.</span>
    </div>

    <!-- Модальные окна -->
    <BookingForm
      v-if="showForm"
      :is-editing="isEditing"
      :editing-booking="editingBooking"
      :initial-date="new Date()"
      :selected-time="'10:00'"
      @close="closeForm"
      @submit-success="onSubmitSuccess"
    />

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

    <BookingCancellation
      :show="showCancelConfirmModal"
      :booking-id="bookingToCancel"
      @close="closeCancelConfirmation"
      @booking-cancelled="onBookingCancelled"
      @error="handleError"
    />

    <PrepaymentModal
      :show="showPrepaymentModal"
      :booking="prepaymentBooking"
      @close="closePrepaymentModal"
      @success="onPrepaymentSuccess"
    />

    <IikoManualSyncModal
      :show="showManualSyncModal"
      :cafe-id="activeIikoCafe ? activeIikoCafe.id : null"
      :cafe-name="activeIikoCafe ? activeIikoCafe.name : ''"
      @close="showManualSyncModal = false"
      @synced="onManualSyncTriggered"
    />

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
import BookingConfirmation from '../components/BookingConfirmation.vue'
import BookingCancellation from '../components/BookingCancellation.vue'
import PhoneActions from '../components/PhoneActions.vue'
import PrepaymentModal from '../components/PrepaymentModal.vue'
import BookingItemsBlock from '../modules/iiko/BookingItemsBlock.vue'
import IikoEditPolicyToggle from '../modules/iiko/IikoEditPolicyToggle.vue'
import IikoManualSyncModal from '../modules/iiko/IikoManualSyncModal.vue'
import IikoPushBookingModal from '../modules/iiko/IikoPushBookingModal.vue'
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
    IikoEditPolicyToggle,
    IikoManualSyncModal,
    IikoPushBookingModal,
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
      searchQuery: '',
      statusFilter: 'all',
      statusFilterOptions: [
        { value: 'all', label: 'Все активные' },
        { value: 'confirmed', label: 'Подтверждён кодом' },
        { value: 'not_confirmed', label: 'Ожидает код' },
      ],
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
      showManualSyncModal: false,
      showPushModal: false,
      pushBooking: null,
    }
  },
  async created() {
    await this.fetchUserRole()
    await Promise.all([this.fetchBookings(), this.fetchCafes()])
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
      let cafe = null
      if (this.isSuperAdmin) {
        if (this.selectedCafeId !== null) {
          cafe = this.cafes.find((c) => c.id === this.selectedCafeId)
        } else if (this.cafes.length === 1) {
          cafe = this.cafes[0]
        }
      } else {
        cafe = this.cafes[0]
      }
      if (!cafe || !Array.isArray(cafe.halls)) return []
      return cafe.halls.filter((h) => h.is_active)
    },
    visibleBookings() {
      const now = new Date()
      now.setHours(0, 0, 0, 0)
      const q = this.searchQuery.trim().toLowerCase()

      return this.bookings
        .filter((booking) => {
          if (this.isSuperAdmin && this.selectedCafeId !== null) {
            if (!booking.cafe || booking.cafe.id !== this.selectedCafeId) {
              return false
            }
          }

          if (this.selectedHallId !== null && booking.hall !== this.selectedHallId) {
            return false
          }

          if (booking.event_status === 'cancelled') {
            return false
          }

          if (this.statusFilter !== 'all' && booking.event_status !== this.statusFilter) {
            return false
          }

          const bookingDate = new Date(booking.date)
          bookingDate.setHours(0, 0, 0, 0)
          if (bookingDate < now) {
            return false
          }

          if (q) {
            const hay = [
              booking.event_name,
              booking.client_name,
              booking.client_phone,
              booking.client_email,
              booking.hall_data?.name,
              booking.section_name,
              booking.hall_info,
              booking.table_info,
              booking.external_number,
              booking.client_comment,
              booking.cafe?.name,
            ]
              .filter(Boolean)
              .join(' ')
              .toLowerCase()
            if (!hay.includes(q)) return false
          }

          return true
        })
        .sort((a, b) => {
          const da = `${a.date || ''} ${a.time || ''}`
          const db = `${b.date || ''} ${b.time || ''}`
          return da.localeCompare(db)
        })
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
    async fetchBookings() {
      this.loading = true
      this.error = null
      try {
        const token = localStorage.getItem('access')
        if (!token) throw new Error('Не авторизован')
        const response = await axios.get('/api/bookings/')
        this.bookings = response.data
      } catch (error) {
        this.error = error.response?.data?.detail || error.message || 'Не удалось загрузить заявки'
      } finally {
        this.loading = false
      }
    },
    async fetchCafes() {
      try {
        const response = await axios.get('/api/cafes/')
        this.cafes = response.data
      } catch (error) {
        console.error('Error fetching cafes:', error)
      }
    },
    async fetchUserRole() {
      try {
        const response = await axios.get('/api/user/')
        this.isAdmin = response.data.role === 'admin'
        this.isAssistant = response.data.role === 'assistant'
        this.isSuperAdmin = response.data.is_superuser
        this.userRole = response.data.role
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
    openCreateForm() {
      this.isEditing = false
      this.editingBooking = null
      this.showForm = true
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
    async onSubmitSuccess() {
      const wasEditing = this.isEditing
      this.closeForm()
      await this.fetchBookings()
      this.notify(wasEditing ? 'Заявка успешно обновлена' : 'Заявка успешно создана')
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
    cancelDelete() {
      this.showDeleteModal = false
      this.bookingToDelete = null
    },
    onBookingConfirmed(bookingId) {
      const booking = this.bookings.find((b) => b.id === bookingId)
      if (booking) {
        booking.event_status = 'confirmed'
      }
      this.notify('Заявка подтверждена')
    },
    onBookingDeleted(bookingId) {
      const booking = this.bookings.find((b) => b.id === bookingId)
      if (booking) {
        booking.event_status = 'cancelled'
      }
    },
    handleError(message) {
      this.error = message
    },
    getFinalPrice(booking) {
      if (Number(booking.discount || 0) === 0 && booking.total_price != null) {
        return Number(booking.total_price) || 0
      }
      return Number(booking.final_price ?? booking.total_price_with_discount ?? booking.total_price) || 0
    },
    formatPrice(price) {
      return `${Number(price || 0).toLocaleString()} ₸`
    },
    formatDate(date) {
      if (!date) return '—'
      const [year, month, day] = date.split('-')
      return `${day}.${month}.${year}`
    },
    formatTime(time) {
      if (!time) return '—'
      return time.slice(0, 5)
    },
    formatDateTime(dt) {
      if (!dt) return '—'
      return new Date(dt).toLocaleString('ru-RU', {
        day: '2-digit',
        month: '2-digit',
        year: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
      })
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
      this.fetchBookings()
      this.notify('Заявка отменена')
    },
    showCopiedMessage() {
      this.notify('Номер телефона скопирован')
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
      this.notify(res?.message || 'Синхронизация с iikoCloud запущена. Обновляем список...')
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
  },
}
</script>

<style scoped>
.bookings-page {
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
  padding: 0 0.55rem;
  border-radius: 999px;
  background: var(--accent-soft, rgba(79, 70, 229, 0.12));
  color: var(--accent-text, var(--accent));
  font-size: 0.8rem;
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
  padding: 0.55rem 0.85rem;
  border-radius: var(--radius-sm, 8px);
  border: 1px solid var(--border-strong, var(--border-color));
  background: var(--bg-surface);
  color: var(--text-primary);
  font-size: 0.88rem;
}

.btn-primary,
.btn-outline {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  padding: 0.56rem 0.95rem;
  border-radius: var(--radius-sm, 8px);
  font-size: 0.88rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.18s ease;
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

/* Тулбар поиска и фильтров */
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

.search-field {
  flex: 1;
  min-width: 240px;
  display: flex;
  align-items: center;
  gap: 0.55rem;
  padding: 0.45rem 0.75rem;
  background: var(--bg-surface-2);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm, 8px);
  color: var(--text-muted);
}

.search-field:focus-within {
  border-color: var(--accent);
}

.search-field input {
  flex: 1;
  min-width: 0;
  border: none;
  background: transparent;
  color: var(--text-primary);
  font-size: 0.88rem;
  outline: none;
}

.clear-search-btn {
  border: none;
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
  padding: 2px 4px;
}

.status-pills {
  display: flex;
  align-items: center;
  gap: 0.35rem;
  flex-wrap: wrap;
}

.pill-btn {
  border: 1px solid var(--border-color);
  background: var(--bg-surface-2);
  color: var(--text-secondary);
  padding: 0.42rem 0.78rem;
  border-radius: 999px;
  font-size: 0.82rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.15s ease;
}

.pill-btn:hover {
  border-color: var(--accent);
  color: var(--text-primary);
}

.pill-btn.active {
  background: var(--accent);
  border-color: var(--accent);
  color: #ffffff;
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
  font-size: 0.94rem;
}

.state-box.error {
  background: var(--danger-soft);
  border-color: var(--danger);
  color: var(--danger-text);
  padding: 0.9rem 1.1rem;
  justify-content: flex-start;
}

/* Сетка карточек */
.bookings-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(350px, 1fr));
  gap: 1.05rem;
  align-items: start;
}

.booking-card {
  display: flex;
  flex-direction: column;
  gap: 0.85rem;
  min-width: 0;
  background: var(--bg-surface);
  border: 1px solid var(--border-color);
  border-top: 3px solid var(--card-accent, var(--accent));
  border-radius: var(--radius-md, 12px);
  padding: 1.05rem 1.15rem;
  box-shadow: var(--shadow-sm);
  transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease;
}

.booking-card:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-md);
}

/* Шапка карточки */
.card-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 0.65rem;
  cursor: pointer;
  min-width: 0;
}

.card-title-block {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  min-width: 0;
  flex: 1;
}

.card-title {
  margin: 0;
  font-size: 1.05rem;
  font-weight: 700;
  line-height: 1.3;
  color: var(--text-primary);
  word-break: break-word;
}

.card-badges-row {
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

.icon-btn.iiko-push {
  background: var(--accent-soft, rgba(59, 130, 246, 0.14));
  color: var(--accent);
}

.icon-btn.iiko-push:hover {
  background: var(--accent);
  color: #ffffff;
}

.card-statuses-col {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 0.3rem;
  flex-shrink: 0;
}

.iiko-status-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  padding: 0.16rem 0.52rem;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 600;
  background: var(--info-soft, rgba(14, 165, 233, 0.14));
  color: var(--info-text, #0284c7);
  white-space: nowrap;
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
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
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

/* Полоса даты / времени / гостей */
.schedule-strip {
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
  line-height: 1.2;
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

/* Блок клиента и зала/столов */
.card-meta-stack {
  display: flex;
  flex-direction: column;
  gap: 0.55rem;
  min-width: 0;
}

.meta-row.client-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem 0.75rem;
  flex-wrap: wrap;
  padding: 0.5rem 0.65rem;
  background: var(--bg-surface-2);
  border: 1px solid var(--border-color);
  border-radius: 9px;
  min-width: 0;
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
  flex-shrink: 0;
}

.client-name-text {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.phone-wrap {
  display: inline-flex;
  align-items: center;
  flex-shrink: 0;
  font-size: 0.85rem;
  color: var(--accent-text, var(--accent));
  font-weight: 500;
}

.muted-value {
  color: var(--text-muted);
  font-size: 0.8rem;
  font-weight: 400;
}

.venue-box {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  padding: 0.5rem 0.65rem;
  border-radius: 9px;
  background: var(--bg-surface-2);
  border: 1px solid var(--border-color);
  min-width: 0;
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
  font-size: 0.8rem;
  flex-shrink: 0;
}

.hall-dot-sm {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  flex-shrink: 0;
  display: inline-block;
}

.venue-tables-text {
  display: flex;
  align-items: flex-start;
  gap: 0.42rem;
  font-size: 0.8rem;
  color: var(--text-muted);
  line-height: 1.35;
  word-break: break-word;
}

.venue-tables-text i {
  margin-top: 2px;
  font-size: 0.74rem;
  flex-shrink: 0;
}

/* Финансовая полоса */
.finance-strip {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.45rem;
}

.finance-cell {
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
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
  letter-spacing: 0.02em;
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

/* Раскрываемые детали */
.booking-details {
  display: flex;
  flex-direction: column;
  gap: 0.85rem;
  padding: 0.85rem;
  border-radius: 10px;
  background: var(--bg-surface-2);
  border: 1px solid var(--border-color);
}

.details-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.65rem 0.85rem;
}

.detail-item {
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
  min-width: 0;
}

.detail-item.full-span {
  grid-column: 1 / -1;
}

.detail-label {
  font-size: 0.72rem;
  font-weight: 600;
  color: var(--text-muted);
  text-transform: uppercase;
  letter-spacing: 0.02em;
}

.detail-value {
  font-size: 0.84rem;
  color: var(--text-primary);
  word-break: break-word;
  line-height: 1.35;
}

.price-breakdown {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  padding-top: 0.65rem;
  border-top: 1px solid var(--border-color);
}

.price-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.5rem;
  font-size: 0.82rem;
  color: var(--text-secondary);
}

.price-row strong {
  color: var(--text-primary);
  font-variant-numeric: tabular-nums;
}

.price-row.highlight {
  padding-top: 0.35rem;
  border-top: 1px dashed var(--border-color);
  color: var(--accent-text, var(--accent));
  font-weight: 600;
}

.price-row.highlight strong {
  color: var(--accent-text, var(--accent));
  font-size: 0.9rem;
}

/* Подвал карточки */
.card-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  padding-top: 0.65rem;
  border-top: 1px solid var(--border-color);
}

.expand-toggle-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  padding: 0.42rem 0.72rem;
  border-radius: 8px;
  border: 1px solid var(--border-color);
  background: var(--bg-surface-2);
  color: var(--text-secondary);
  font-size: 0.82rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.15s ease;
}

.expand-toggle-btn:hover {
  border-color: var(--accent);
  color: var(--accent-text, var(--accent));
}

.expand-toggle-btn i {
  font-size: 0.72rem;
  transition: transform 0.2s ease;
}

.expand-toggle-btn i.rotated {
  transform: rotate(180deg);
}

.card-icon-actions {
  display: flex;
  align-items: center;
  gap: 0.4rem;
}

.icon-btn {
  width: 34px;
  height: 34px;
  border-radius: 8px;
  border: 1px solid var(--border-color);
  background: var(--bg-surface-2);
  color: var(--text-secondary);
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 0.86rem;
  transition: all 0.15s ease;
}

.icon-btn:hover {
  transform: translateY(-1px);
}

.icon-btn.success {
  color: var(--success-text, #16a34a);
  background: var(--success-soft);
  border-color: transparent;
}

.icon-btn.info {
  color: #0284c7;
  background: rgba(14, 165, 233, 0.14);
  border-color: transparent;
}

.icon-btn.warning {
  color: var(--warning-text, #b45309);
  background: var(--warning-soft);
  border-color: transparent;
}

.icon-btn.danger {
  color: var(--danger-text, #dc2626);
  background: var(--danger-soft);
  border-color: transparent;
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
  z-index: 2000;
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

@media (max-width: 768px) {
  .bookings-grid {
    grid-template-columns: 1fr;
  }

  .header-right {
    width: 100%;
  }

  .modern-select {
    flex: 1;
    min-width: 140px;
  }

  .details-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 440px) {
  .booking-card {
    padding: 0.9rem;
  }

  .finance-strip {
    grid-template-columns: 1fr;
  }
}
</style>
