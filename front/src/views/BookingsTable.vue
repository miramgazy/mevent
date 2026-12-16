<template>
  <div class="table-page">
    <!-- Заголовок и быстрые действия -->
    <div class="page-header">
      <div class="header-left">
        <h1 class="page-heading">Таблица заявок</h1>
        <p class="page-subtitle">Сортировка, фильтрация, настройка колонок и экспорт в Excel</p>
      </div>
      <div class="header-right">
        <select v-if="isSuperAdmin" v-model="selectedCafeId" class="modern-select" @change="selectedHallId = null">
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
          :title="`Ручная синхронизация банкетов и резервов из iikoCloud (${activeIikoCafe.name})`"
        >
          <i class="fas fa-sync-alt"></i>
          <span>Синхронизировать с iiko</span>
        </button>

        <button
          v-if="filteredData.length"
          type="button"
          class="btn-outline success"
          @click="exportToExcel"
          title="Экспорт в Excel"
        >
          <i class="fas fa-file-excel"></i>
          <span>Excel</span>
        </button>

        <button
          v-if="isAdmin || isAssistant"
          type="button"
          class="btn-primary"
          @click="showCreateForm"
        >
          <i class="fas fa-plus"></i>
          <span>Новая заявка</span>
        </button>
      </div>
    </div>

    <!-- KPI сводка -->
    <div class="kpi-grid">
      <div class="kpi-card">
        <span class="kpi-label">Всего заявок</span>
        <strong class="kpi-value">{{ filteredData.length }}</strong>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">Сумма со скидкой</span>
        <strong class="kpi-value">{{ formatPrice(tableTotals.discountedSum) }}</strong>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">Внесено предоплат</span>
        <strong class="kpi-value success">{{ formatPrice(tableTotals.prepayment) }}</strong>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">Остаток к оплате</span>
        <strong class="kpi-value accent">{{ formatPrice(tableTotals.remainingPayment) }}</strong>
      </div>
    </div>

    <!-- Панель фильтров и настройки колонок -->
    <div class="toolbar-card">
      <div class="toolbar-row">
        <div class="search-field">
          <i class="fas fa-search"></i>
          <input
            v-model="searchQuery"
            type="text"
            placeholder="Поиск по клиенту, мероприятию, телефону или залу..."
          />
        </div>

        <div class="date-range">
          <label class="date-chip">
            <span>с</span>
            <input v-model="startDate" type="date" />
          </label>
          <label class="date-chip">
            <span>по</span>
            <input v-model="endDate" type="date" />
          </label>
        </div>

        <div class="status-pills">
          <button
            v-for="opt in statusOptions"
            :key="opt.value"
            type="button"
            :class="['pill-btn', { active: statusFilter === opt.value }]"
            @click="statusFilter = opt.value"
          >
            {{ opt.label }}
          </button>
        </div>

        <div class="toolbar-actions">
          <div class="columns-dropdown-wrap">
            <button type="button" class="btn-outline" @click="showColumnsMenu = !showColumnsMenu">
              <i class="fas fa-columns"></i>
              <span>Колонки</span>
            </button>
            <div v-if="showColumnsMenu" class="columns-menu" @click.stop>
              <div class="columns-menu-title">Отображаемые колонки</div>
              <label
                v-for="col in toggleableColumns"
                :key="col.id"
                class="column-check"
              >
                <input
                  type="checkbox"
                  :checked="col.getIsVisible()"
                  @change="col.toggleVisibility($event.target.checked)"
                />
                <span>{{ col.columnDef.meta?.label || col.id }}</span>
              </label>
            </div>
          </div>

          <button type="button" class="btn-outline" @click="resetFilters" title="Сбросить фильтры">
            <i class="fas fa-rotate-left"></i>
          </button>
        </div>
      </div>
    </div>

    <div v-if="loading" class="state-box">
      <i class="fas fa-spinner fa-spin"></i>
      <span>Загрузка заявок...</span>
    </div>
    <div v-else-if="error" class="state-box error">
      <i class="fas fa-exclamation-triangle"></i>
      <span>{{ error }}</span>
    </div>

    <!-- Современная таблица @tanstack/vue-table -->
    <div v-else-if="filteredData.length" class="table-card">
      <div class="table-scroll">
        <table class="data-table">
          <thead>
            <tr v-for="headerGroup in table.getHeaderGroups()" :key="headerGroup.id">
              <th
                v-for="header in headerGroup.headers"
                :key="header.id"
                :class="[
                  header.column.columnDef.meta?.align === 'right' ? 'text-right' : '',
                  header.column.getCanSort() ? 'sortable' : '',
                ]"
                @click="header.column.getCanSort() ? header.column.toggleSorting() : null"
              >
                <div class="th-inner">
                  <span>{{ header.column.columnDef.header }}</span>
                  <span v-if="header.column.getCanSort()" class="sort-icon">
                    <i
                      v-if="header.column.getIsSorted() === 'asc'"
                      class="fas fa-sort-up active"
                    ></i>
                    <i
                      v-else-if="header.column.getIsSorted() === 'desc'"
                      class="fas fa-sort-down active"
                    ></i>
                    <i v-else class="fas fa-sort"></i>
                  </span>
                </div>
              </th>
            </tr>
          </thead>

          <tbody>
            <template v-for="row in table.getRowModel().rows" :key="row.id">
              <tr
                class="data-row"
                :class="{ expanded: row.getIsExpanded(), cancelled: row.original.event_status === 'cancelled' }"
                @click="row.toggleExpanded()"
              >
                <td
                  v-for="cell in row.getVisibleCells()"
                  :key="cell.id"
                  :class="cell.column.columnDef.meta?.align === 'right' ? 'text-right' : ''"
                >
                  <!-- Кнопка раскрытия -->
                  <template v-if="cell.column.id === 'expand'">
                    <button
                      type="button"
                      class="expand-chevron"
                      :class="{ open: row.getIsExpanded() }"
                      @click.stop="row.toggleExpanded()"
                      aria-label="Детали"
                    >
                      <i class="fas fa-chevron-right"></i>
                    </button>
                  </template>

                  <!-- Дата и время -->
                  <template v-else-if="cell.column.id === 'date'">
                    <div class="cell-primary">{{ formatDate(row.original.date) }}</div>
                    <div class="cell-sub">{{ formatTime(row.original.time) }} · {{ row.original.duration_hours || 0 }} ч.</div>
                  </template>

                  <!-- Мероприятие + бейдж iiko -->
                  <template v-else-if="cell.column.id === 'event_name'">
                    <div class="event-cell">
                      <span class="cell-primary">{{ row.original.event_name || 'Без названия' }}</span>
                      <span v-if="row.original.source === 'iiko'" class="source-pill">
                        <i v-if="row.original.can_edit === false" class="fas fa-lock"></i>
                        iiko
                      </span>
                      <button
                        v-else-if="row.original.external_id"
                        type="button"
                        class="source-pill pushed"
                        title="Отправлено в iikoCloud — нажмите, чтобы проверить статус"
                        @click.stop="openPushToIikoModal(row.original)"
                      >
                        <i class="fas fa-cloud-upload-alt"></i>
                        В iiko
                      </button>
                    </div>
                    <div v-if="row.original.external_number" class="cell-sub">
                      № {{ row.original.external_number }}
                    </div>
                    <div v-if="row.original.items && row.original.items.length" class="cell-sub items-hint">
                      <i class="fas fa-utensils"></i> Блюд: {{ row.original.items.length }}
                    </div>
                  </template>

                  <!-- Объединённая колонка: Зал / Столы -->
                  <template v-else-if="cell.column.id === 'hall_tables'">
                    <div class="hall-tables-cell">
                      <div v-if="row.original.hall_data" class="table-hall-pill">
                        <span class="table-hall-dot" :style="{ backgroundColor: row.original.hall_data.color }"></span>
                        <span>{{ row.original.hall_data.name }}</span>
                      </div>
                      <div v-else-if="row.original.section_name" class="cell-primary">
                        {{ row.original.section_name }}
                      </div>
                      <div v-else-if="row.original.hall_info" class="cell-primary">
                        {{ row.original.hall_info }}
                      </div>
                      <div v-if="row.original.table_info" class="cell-sub table-num-line">
                        <i class="fas fa-chair"></i>
                        <span>{{ row.original.table_info }}</span>
                      </div>
                      <span
                        v-if="!row.original.hall_data && !row.original.section_name && !row.original.hall_info && !row.original.table_info"
                        class="cell-sub"
                      >—</span>
                    </div>
                  </template>

                  <!-- Источник -->
                  <template v-else-if="cell.column.id === 'source'">
                    <span v-if="row.original.source === 'iiko'" class="source-pill">iikoCloud</span>
                    <span v-else-if="row.original.external_id" class="source-pill pushed">Отправлено в iiko</span>
                    <span v-else class="cell-sub">Вручную</span>
                  </template>

                  <!-- Клиент -->
                  <template v-else-if="cell.column.id === 'client_name'">
                    <div class="cell-primary">{{ row.original.client_name || '—' }}</div>
                    <div v-if="row.original.cafe?.name && isSuperAdmin" class="cell-sub">
                      {{ row.original.cafe.name }}
                    </div>
                  </template>

                  <!-- Телефон -->
                  <template v-else-if="cell.column.id === 'client_phone'">
                    <div @click.stop>
                      <PhoneActions
                        v-if="row.original.client_phone"
                        :phone-number="row.original.client_phone"
                        @copied="showCopiedMessage"
                        @error="handleError"
                      />
                      <span v-else class="cell-sub">—</span>
                    </div>
                  </template>

                  <!-- Статус в iiko -->
                  <template v-else-if="cell.column.id === 'iiko_status'">
                    <span
                      v-if="row.original.iiko_status_label"
                      :class="[
                        'iiko-status-pill',
                        row.original.event_status === 'cancelled'
                          ? 'cancelled'
                          : (row.original.iiko_status || '').toLowerCase(),
                      ]"
                    >
                      <i class="fas fa-cash-register"></i>
                      {{ row.original.iiko_status_label }}
                    </span>
                    <span v-else class="cell-sub">—</span>
                  </template>

                  <!-- Подтверждение гостем -->
                  <template v-else-if="cell.column.id === 'event_status'">
                    <span :class="['status-pill', row.original.event_status]" title="Подтверждение заявки клиентом через код">
                      <i
                        :class="
                          row.original.event_status === 'confirmed'
                            ? 'fas fa-shield-alt'
                            : row.original.event_status === 'cancelled'
                            ? 'fas fa-ban'
                            : 'fas fa-hourglass-half'
                        "
                      ></i>
                      {{ statusLabel(row.original.event_status) }}
                    </span>
                  </template>

                  <!-- Действия -->
                  <template v-else-if="cell.column.id === 'actions'">
                    <div class="row-actions" @click.stop>
                      <button
                        v-if="(isAdmin || isSuperAdmin) && row.original.cafe?.iiko_enabled && !row.original.external_id && row.original.event_status !== 'cancelled'"
                        type="button"
                        class="icon-btn iiko-push"
                        @click="openPushToIikoModal(row.original)"
                        title="Отправить в iiko"
                      >
                        <i class="fas fa-paper-plane"></i>
                      </button>

                      <template v-if="isAdmin">
                        <button
                          v-if="row.original.can_edit !== false"
                          type="button"
                          class="icon-btn warning"
                          @click="editBooking(row.original)"
                          title="Редактировать"
                        >
                          <i class="fas fa-edit"></i>
                        </button>
                        <button
                          v-if="row.original.event_status !== 'cancelled' && row.original.can_edit !== false"
                          type="button"
                          class="icon-btn danger"
                          @click="showCancelConfirmation(row.original.id)"
                          title="Отменить"
                        >
                          <i class="fas fa-ban"></i>
                        </button>
                        <button
                          v-if="row.original.event_status === 'not_confirmed'"
                          type="button"
                          class="icon-btn success"
                          @click="showConfirmationForm(row.original)"
                          title="Подтвердить"
                        >
                          <i class="fas fa-check"></i>
                        </button>
                        <button
                          v-if="row.original.can_edit !== false"
                          type="button"
                          class="icon-btn info"
                          @click="openPrepaymentModal(row.original)"
                          title="Предоплата"
                        >
                          <i class="fas fa-money-bill-wave"></i>
                        </button>
                      </template>

                      <button
                        v-if="isAssistant && !isAdmin && row.original.can_edit !== false"
                        type="button"
                        class="icon-btn info"
                        @click="openPrepaymentModal(row.original)"
                        title="Предоплата"
                      >
                        <i class="fas fa-money-bill-wave"></i>
                      </button>

                      <button
                        v-if="isSuperAdmin"
                        type="button"
                        class="icon-btn danger"
                        @click="handleSuperAdminDelete(row.original.id)"
                        title="Удалить"
                      >
                        <i class="fas fa-trash"></i>
                      </button>
                    </div>
                  </template>

                  <!-- Обычное отформатированное значение -->
                  <template v-else>
                    <span :class="cell.column.columnDef.meta?.cellClass || ''">
                      {{ formatCellValue(cell) }}
                    </span>
                  </template>
                </td>
              </tr>

              <!-- Раскрытые детали заявки и блюда -->
              <tr v-if="row.getIsExpanded()" class="detail-row">
                <td :colspan="row.getVisibleCells().length">
                  <div class="expanded-panel">
                    <div class="expanded-grid">
                      <div>
                        <span class="detail-label">Зал</span>
                        <p>{{ row.original.hall_data?.name || row.original.section_name || row.original.hall_info || 'Не указан' }}</p>
                      </div>
                      <div>
                        <span class="detail-label">Стол(ы)</span>
                        <p>{{ row.original.table_info || 'Не указаны' }}</p>
                      </div>
                      <div>
                        <span class="detail-label">Email</span>
                        <p>{{ row.original.client_email || 'Не указан' }}</p>
                      </div>
                      <div>
                        <span class="detail-label">Автор / Источник</span>
                        <p>
                          {{ row.original.assistant_name || (row.original.source === 'iiko' ? 'iikoCloud' : 'Не указан') }}
                          <template v-if="row.original.external_number"> · № {{ row.original.external_number }}</template>
                        </p>
                      </div>
                      <div>
                        <span class="detail-label">Скидка</span>
                        <p>
                          {{
                            row.original.discount_type === 'percent'
                              ? `${row.original.discount || 0}%`
                              : formatPrice(row.original.discount)
                          }}
                        </p>
                      </div>
                      <div v-if="row.original.iiko_status">
                        <span class="detail-label">Статус в iiko</span>
                        <p>{{ row.original.iiko_status }}</p>
                      </div>
                      <div v-if="row.original.guests_coming_time">
                        <span class="detail-label">Время прихода гостей</span>
                        <p>{{ formatDateTime(row.original.guests_coming_time) }}</p>
                      </div>
                      <div v-if="row.original.cancel_reason">
                        <span class="detail-label">Причина отмены</span>
                        <p>{{ row.original.cancel_reason }}</p>
                      </div>
                      <div v-if="row.original.source === 'iiko'">
                        <span class="detail-label">Напоминание iiko</span>
                        <p>{{ row.original.should_remind ? 'Да' : 'Нет' }}</p>
                      </div>
                      <div class="comment-span">
                        <span class="detail-label">Комментарий</span>
                        <p>{{ row.original.client_comment || 'Нет комментария' }}</p>
                      </div>
                    </div>

                    <BookingItemsBlock :items="row.original.items" />
                  </div>
                </td>
              </tr>
            </template>
          </tbody>
        </table>
      </div>

      <!-- Пагинация -->
      <div class="pagination-bar">
        <div class="pagination-info">
          Показано
          <strong>{{ pageStart }}–{{ pageEnd }}</strong>
          из <strong>{{ filteredData.length }}</strong>
        </div>

        <div class="pagination-controls">
          <select
            class="page-size-select"
            :value="table.getState().pagination.pageSize"
            @change="table.setPageSize(Number($event.target.value))"
          >
            <option :value="10">10 / стр</option>
            <option :value="25">25 / стр</option>
            <option :value="50">50 / стр</option>
            <option :value="100">100 / стр</option>
          </select>

          <button
            type="button"
            class="page-btn"
            :disabled="!table.getCanPreviousPage()"
            @click="table.previousPage()"
          >
            <i class="fas fa-chevron-left"></i>
          </button>
          <span class="page-indicator">
            {{ table.getState().pagination.pageIndex + 1 }} / {{ Math.max(1, table.getPageCount()) }}
          </span>
          <button
            type="button"
            class="page-btn"
            :disabled="!table.getCanNextPage()"
            @click="table.nextPage()"
          >
            <i class="fas fa-chevron-right"></i>
          </button>
        </div>
      </div>
    </div>

    <div v-else class="state-box">
      <i class="fas fa-inbox"></i>
      <span>По выбранным фильтрам заявок не найдено.</span>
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
      :loading="prepaymentLoading"
      :error="prepaymentError"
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

    <div v-if="showSuccessMessage" class="toast-success">
      <i class="fas fa-check-circle"></i>
      <span>{{ successMessage }}</span>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import {
  useVueTable,
  getCoreRowModel,
  getSortedRowModel,
  getPaginationRowModel,
  getExpandedRowModel,
} from '@tanstack/vue-table'
import * as XLSX from 'xlsx'
import axios from '../plugins/axios'
import BookingForm from '../components/BookingForm.vue'
import BookingConfirmation from '../components/BookingConfirmation.vue'
import BookingCancellation from '../components/BookingCancellation.vue'
import PhoneActions from '../components/PhoneActions.vue'
import PrepaymentModal from '../components/PrepaymentModal.vue'
import BookingItemsBlock from '../modules/iiko/BookingItemsBlock.vue'
import IikoEditPolicyToggle from '../modules/iiko/IikoEditPolicyToggle.vue'
import IikoManualSyncModal from '../modules/iiko/IikoManualSyncModal.vue'
import IikoPushBookingModal from '../modules/iiko/IikoPushBookingModal.vue'

const bookings = ref([])
const cafes = ref([])
const selectedCafeId = ref(null)
const selectedHallId = ref(null)
const loading = ref(false)
const error = ref(null)

const isAdmin = ref(false)
const isAssistant = ref(false)
const isSuperAdmin = ref(false)
const userRole = ref(null)

const searchQuery = ref('')
const startDate = ref('')
const endDate = ref('')
const statusFilter = ref('active')
const showColumnsMenu = ref(false)

const showForm = ref(false)
const isEditing = ref(false)
const editingBooking = ref(null)
const confirmationBooking = ref(null)
const showDeleteModal = ref(false)
const bookingToDelete = ref(null)
const showCancelConfirmModal = ref(false)
const bookingToCancel = ref(null)
const showPrepaymentModal = ref(false)
const showManualSyncModal = ref(false)
const showPushModal = ref(false)
const pushBooking = ref(null)
const prepaymentBooking = ref(null)
const prepaymentLoading = ref(false)
const prepaymentError = ref('')
const showSuccessMessage = ref(false)
const successMessage = ref('')

const statusOptions = [
  { value: 'active', label: 'Активные' },
  { value: 'confirmed', label: 'Подтверждён кодом' },
  { value: 'not_confirmed', label: 'Ожидает код' },
  { value: 'cancelled', label: 'Отменён' },
  { value: 'all', label: 'Все' },
]

const sorting = ref([{ id: 'date', desc: false }])
const expanded = ref({})
const columnVisibility = ref({
  source: false,
  iiko_status: true,
  external_number: false,
  guests_coming_time: false,
  cancel_reason: false,
  client_comment: false,
  client_email: false,
  price_per_visitor: false,
  total_price: false,
  discount: false,
  assistant_name: false,
  created_at: false,
})

const activeIikoCafe = computed(() => {
  if (isSuperAdmin.value) {
    if (selectedCafeId.value !== null) {
      const cafe = cafes.value.find((c) => c.id === selectedCafeId.value)
      return cafe && cafe.iiko_enabled ? cafe : null
    }
    const enabledCafes = cafes.value.filter((c) => c.iiko_enabled)
    return enabledCafes.length === 1 ? enabledCafes[0] : null
  }
  const ownCafe = cafes.value[0]
  return ownCafe && ownCafe.iiko_enabled ? ownCafe : null
})

const availableHalls = computed(() => {
  let cafe = null
  if (isSuperAdmin.value) {
    if (selectedCafeId.value !== null) {
      cafe = cafes.value.find((c) => c.id === selectedCafeId.value)
    } else if (cafes.value.length === 1) {
      cafe = cafes.value[0]
    }
  } else {
    cafe = cafes.value[0]
  }
  if (!cafe || !Array.isArray(cafe.halls)) return []
  return cafe.halls.filter((h) => h.is_active)
})

const filteredData = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  return bookings.value.filter((b) => {
    if (isSuperAdmin.value && selectedCafeId.value !== null) {
      if (!b.cafe || b.cafe.id !== selectedCafeId.value) return false
    }

    if (selectedHallId.value !== null && b.hall !== selectedHallId.value) {
      return false
    }

    if (statusFilter.value === 'active') {
      if (b.event_status === 'cancelled') return false
    } else if (statusFilter.value !== 'all') {
      if (b.event_status !== statusFilter.value) return false
    }

    if (startDate.value && b.date < startDate.value) return false
    if (endDate.value && b.date > endDate.value) return false

    if (q) {
      const hay = [
        b.client_name,
        b.event_name,
        b.client_phone,
        b.client_email,
        b.hall_info,
        b.section_name,
        b.table_info,
        b.external_number,
        b.client_comment,
        b.iiko_status,
        b.hall_data?.name,
        b.cafe?.name,
      ]
        .filter(Boolean)
        .join(' ')
        .toLowerCase()
      if (!hay.includes(q)) return false
    }

    return true
  })
})

const tableTotals = computed(() =>
  filteredData.value.reduce(
    (acc, b) => {
      const discounted = Number(b.discount) === 0 ? Number(b.total_price) || 0 : Number(b.final_price) || 0
      acc.discountedSum += discounted
      acc.prepayment += Number(b.prepayment) || 0
      acc.remainingPayment += Number(b.remaining_payment) || 0
      return acc
    },
    { discountedSum: 0, prepayment: 0, remainingPayment: 0 }
  )
)

const columns = [
  { id: 'expand', header: '', enableSorting: false, enableHiding: false },
  {
    id: 'date',
    accessorKey: 'date',
    header: 'Дата и время',
    meta: { label: 'Дата и время' },
  },
  {
    id: 'event_name',
    accessorKey: 'event_name',
    header: 'Мероприятие',
    meta: { label: 'Мероприятие' },
  },
  {
    id: 'hall_tables',
    accessorFn: (row) =>
      [row.hall_data?.name || row.section_name || row.hall_info || '', row.table_info || '']
        .filter(Boolean)
        .join(' '),
    header: 'Зал / Столы',
    meta: { label: 'Зал / Столы' },
  },
  {
    id: 'source',
    accessorKey: 'source',
    header: 'Источник',
    meta: { label: 'Источник' },
  },
  {
    id: 'iiko_status',
    accessorKey: 'iiko_status',
    header: 'Статус iiko',
    meta: { label: 'Статус в iiko' },
  },
  {
    id: 'external_number',
    accessorKey: 'external_number',
    header: '№ в iiko',
    meta: { label: 'Внешний номер iiko' },
  },
  {
    id: 'guests_coming_time',
    accessorKey: 'guests_coming_time',
    header: 'Приход гостей',
    meta: { label: 'Время прихода гостей', type: 'datetime' },
  },
  {
    id: 'cancel_reason',
    accessorKey: 'cancel_reason',
    header: 'Причина отмены',
    meta: { label: 'Причина отмены (iiko)' },
  },
  {
    id: 'client_comment',
    accessorKey: 'client_comment',
    header: 'Комментарий',
    meta: { label: 'Комментарий' },
  },
  {
    id: 'client_name',
    accessorKey: 'client_name',
    header: 'Клиент',
    meta: { label: 'Клиент' },
  },
  {
    id: 'client_phone',
    accessorKey: 'client_phone',
    header: 'Телефон',
    meta: { label: 'Телефон' },
  },
  {
    id: 'client_email',
    accessorKey: 'client_email',
    header: 'Email',
    meta: { label: 'Email' },
  },
  {
    id: 'number_of_people',
    accessorFn: (row) => Number(row.number_of_people) || 0,
    header: 'Гости',
    meta: { label: 'Гости', align: 'right' },
  },
  {
    id: 'price_per_visitor',
    accessorFn: (row) => Number(row.price_per_visitor) || 0,
    header: 'Цена / гость',
    meta: { label: 'Цена за гостя', align: 'right', type: 'currency' },
  },
  {
    id: 'total_price',
    accessorFn: (row) => Number(row.total_price) || 0,
    header: 'Без скидки',
    meta: { label: 'Сумма без скидки', align: 'right', type: 'currency' },
  },
  {
    id: 'discount',
    accessorFn: (row) => Number(row.discount) || 0,
    header: 'Скидка',
    meta: { label: 'Скидка', align: 'right', type: 'discount' },
  },
  {
    id: 'final_price',
    accessorFn: (row) => Number(row.final_price) || 0,
    header: 'Итого',
    meta: { label: 'Сумма со скидкой', align: 'right', type: 'currency', cellClass: 'font-strong' },
  },
  {
    id: 'prepayment',
    accessorFn: (row) => Number(row.prepayment) || 0,
    header: 'Предоплата',
    meta: { label: 'Предоплата', align: 'right', type: 'currency', cellClass: 'text-success' },
  },
  {
    id: 'remaining_payment',
    accessorFn: (row) => Number(row.remaining_payment) || 0,
    header: 'Остаток',
    meta: { label: 'Остаток к оплате', align: 'right', type: 'currency', cellClass: 'text-accent' },
  },
  {
    id: 'assistant_name',
    accessorKey: 'assistant_name',
    header: 'Автор',
    meta: { label: 'Автор' },
  },
  {
    id: 'created_at',
    accessorKey: 'created_at',
    header: 'Создано',
    meta: { label: 'Дата создания', type: 'datetime' },
  },
  {
    id: 'event_status',
    accessorKey: 'event_status',
    header: 'Подтверждение',
    meta: { label: 'Подтверждение гостем' },
  },
  {
    id: 'actions',
    header: 'Действия',
    enableSorting: false,
    enableHiding: false,
    meta: { align: 'right' },
  },
]

const table = useVueTable({
  get data() {
    return filteredData.value
  },
  columns,
  state: {
    get sorting() {
      return sorting.value
    },
    get expanded() {
      return expanded.value
    },
    get columnVisibility() {
      return columnVisibility.value
    },
  },
  onSortingChange: (updater) => {
    sorting.value = typeof updater === 'function' ? updater(sorting.value) : updater
  },
  onExpandedChange: (updater) => {
    expanded.value = typeof updater === 'function' ? updater(expanded.value) : updater
  },
  onColumnVisibilityChange: (updater) => {
    columnVisibility.value = typeof updater === 'function' ? updater(columnVisibility.value) : updater
  },
  initialState: {
    pagination: {
      pageIndex: 0,
      pageSize: 25,
    },
  },
  getCoreRowModel: getCoreRowModel(),
  getSortedRowModel: getSortedRowModel(),
  getPaginationRowModel: getPaginationRowModel(),
  getExpandedRowModel: getExpandedRowModel(),
})

const toggleableColumns = computed(() =>
  table.getAllLeafColumns().filter((col) => col.getCanHide())
)

const pageStart = computed(() => {
  if (!filteredData.value.length) return 0
  const { pageIndex, pageSize } = table.getState().pagination
  return pageIndex * pageSize + 1
})

const pageEnd = computed(() => {
  const { pageIndex, pageSize } = table.getState().pagination
  return Math.min((pageIndex + 1) * pageSize, filteredData.value.length)
})

const notify = (msg) => {
  successMessage.value = msg
  showSuccessMessage.value = true
  setTimeout(() => {
    showSuccessMessage.value = false
    successMessage.value = ''
  }, 3000)
}

const formatPrice = (val) => `${Number(val || 0).toLocaleString()} ₸`

const formatDate = (date) => {
  if (!date) return '—'
  const [y, m, d] = date.split('-')
  return `${d}.${m}.${y}`
}

const formatTime = (time) => (time ? time.slice(0, 5) : '—')

const formatDateTime = (dt) => {
  if (!dt) return '—'
  return new Date(dt).toLocaleString('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    year: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  })
}

const statusLabel = (st) => {
  if (st === 'confirmed') return 'Подтверждён кодом'
  if (st === 'cancelled') return 'Отменён'
  return 'Ожидает код'
}

const formatCellValue = (cell) => {
  const val = cell.getValue()
  const type = cell.column.columnDef.meta?.type
  if (type === 'currency') return formatPrice(val)
  if (type === 'datetime') return formatDateTime(val)
  if (type === 'discount') {
    const row = cell.row.original
    return row.discount_type === 'percent' ? `${val || 0}%` : formatPrice(val)
  }
  return val ?? '—'
}

const fetchUserRole = async () => {
  try {
    const { data } = await axios.get('/api/user/')
    isAdmin.value = data.role === 'admin'
    isAssistant.value = data.role === 'assistant'
    isSuperAdmin.value = data.is_superuser
    userRole.value = data.role
  } catch (err) {
    console.error('Ошибка получения роли:', err)
  }
}

const fetchCafes = async () => {
  try {
    const { data } = await axios.get('/api/cafes/')
    cafes.value = data
  } catch (err) {
    console.error('Ошибка загрузки кафе:', err)
  }
}

const fetchBookings = async () => {
  loading.value = true
  error.value = null
  try {
    const { data } = await axios.get('/api/bookings/')
    bookings.value = data
  } catch (err) {
    error.value = err.response?.data?.detail || 'Не удалось загрузить заявки'
  } finally {
    loading.value = false
  }
}

const resetFilters = () => {
  searchQuery.value = ''
  startDate.value = ''
  endDate.value = ''
  statusFilter.value = 'active'
  selectedCafeId.value = null
  selectedHallId.value = null
}

const showCreateForm = () => {
  isEditing.value = false
  editingBooking.value = null
  showForm.value = true
}

const editBooking = (booking) => {
  isEditing.value = true
  editingBooking.value = { ...booking }
  showForm.value = true
}

const closeForm = () => {
  showForm.value = false
  isEditing.value = false
  editingBooking.value = null
}

const onSubmitSuccess = async () => {
  const wasEditing = isEditing.value
  closeForm()
  await fetchBookings()
  notify(wasEditing ? 'Заявка обновлена' : 'Заявка создана')
}

const showConfirmationForm = (booking) => {
  confirmationBooking.value = booking
}

const closeConfirmationForm = () => {
  confirmationBooking.value = null
}

const onBookingConfirmed = async () => {
  confirmationBooking.value = null
  await fetchBookings()
  notify('Заявка подтверждена')
}

const showCancelConfirmation = (bookingId) => {
  bookingToCancel.value = bookingId
  showCancelConfirmModal.value = true
}

const closeCancelConfirmation = () => {
  showCancelConfirmModal.value = false
  bookingToCancel.value = null
}

const onBookingCancelled = async () => {
  closeCancelConfirmation()
  await fetchBookings()
  notify('Заявка отменена')
}

const handleSuperAdminDelete = (bookingId) => {
  bookingToDelete.value = bookingId
  showDeleteModal.value = true
}

const cancelDelete = () => {
  showDeleteModal.value = false
  bookingToDelete.value = null
}

const onBookingDeleted = async () => {
  cancelDelete()
  await fetchBookings()
  notify('Заявка удалена')
}

const openPrepaymentModal = (booking) => {
  prepaymentBooking.value = booking
  showPrepaymentModal.value = true
}

const closePrepaymentModal = () => {
  showPrepaymentModal.value = false
  prepaymentBooking.value = null
}

const onPrepaymentSuccess = async () => {
  closePrepaymentModal()
  await fetchBookings()
  notify('Предоплата обновлена')
}

const onIikoEditPolicyUpdated = async (newValue) => {
  if (activeIikoCafe.value) {
    activeIikoCafe.value.iiko_allow_edit_imported = newValue
  }
  await fetchBookings()
  notify(
    newValue
      ? 'Редактирование заявок из iiko разрешено'
      : 'Заявки из iiko переведены в режим только чтение'
  )
}

const onManualSyncTriggered = (res) => {
  notify(res?.message || 'Синхронизация с iikoCloud запущена в фоне. Обновляем таблицу...')
  setTimeout(() => {
    fetchBookings()
  }, 3500)
}

const openPushToIikoModal = (booking) => {
  pushBooking.value = booking
  showPushModal.value = true
}

const closePushToIikoModal = () => {
  showPushModal.value = false
  pushBooking.value = null
}

const onBookingPushedToIiko = async (res) => {
  notify(res?.message || 'Банкет отправлен в iikoCloud')
  await fetchBookings()
}

const handleError = (msg) => {
  error.value = msg
}

const showCopiedMessage = () => {
  notify('Номер телефона скопирован')
}

const exportToExcel = () => {
  const rows = table.getSortedRowModel().rows.map((r) => {
    const b = r.original
    const itemsSummary = (b.items || [])
      .map((it) => `${it.name} x${Number(it.quantity || 1)}`)
      .join('; ')
    return {
      Дата: formatDate(b.date),
      Время: formatTime(b.time),
      'Длит. (ч)': b.duration_hours || 0,
      Мероприятие: b.event_name || '',
      Источник: b.source === 'iiko' ? 'iikoCloud' : 'Вручную',
      '№ в iiko': b.external_number || '',
      Зал: b.hall_data?.name || b.section_name || b.hall_info || '',
      Столы: b.table_info || '',
      Клиент: b.client_name || '',
      Телефон: b.client_phone || '',
      Email: b.client_email || '',
      Гости: b.number_of_people || 0,
      'Цена за гостя': Number(b.price_per_visitor) || 0,
      'Сумма без скидки': Number(b.total_price) || 0,
      Скидка: Number(b.discount) || 0,
      'Сумма со скидкой': Number(b.final_price) || 0,
      Предоплата: Number(b.prepayment) || 0,
      Остаток: Number(b.remaining_payment) || 0,
      Статус: statusLabel(b.event_status),
      'Статус iiko': b.iiko_status || '',
      'Приход гостей': b.guests_coming_time ? formatDateTime(b.guests_coming_time) : '',
      'Причина отмены': b.cancel_reason || '',
      Комментарий: b.client_comment || '',
      'Блюда (предзаказ)': itemsSummary,
      Автор: b.assistant_name || '',
    }
  })

  const ws = XLSX.utils.json_to_sheet(rows)
  const wb = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(wb, ws, 'Заявки')
  XLSX.writeFile(wb, `mevent-bookings-${new Date().toISOString().slice(0, 10)}.xlsx`)
}

const handleClickOutside = (e) => {
  if (showColumnsMenu.value && !e.target.closest('.columns-dropdown-wrap')) {
    showColumnsMenu.value = false
  }
}

onMounted(async () => {
  document.addEventListener('click', handleClickOutside)
  await fetchUserRole()
  await Promise.all([fetchBookings(), isSuperAdmin.value || isAdmin.value ? fetchCafes() : Promise.resolve()])
})

onBeforeUnmount(() => {
  document.removeEventListener('click', handleClickOutside)
})
</script>

<style scoped>
.table-page {
  display: flex;
  flex-direction: column;
  gap: 1.15rem;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  gap: 1rem;
  flex-wrap: wrap;
}

.page-heading {
  font-size: 1.5rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--text-primary);
  margin: 0;
}

.page-subtitle {
  margin: 0.25rem 0 0;
  font-size: 0.88rem;
  color: var(--text-muted);
}

.header-right {
  display: flex;
  align-items: center;
  gap: 0.65rem;
  flex-wrap: wrap;
}

.modern-select {
  padding: 0.55rem 0.85rem;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-strong);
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
  border-radius: var(--radius-sm);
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
  background: var(--accent-hover);
  transform: translateY(-1px);
}

.btn-outline {
  background: var(--bg-surface);
  color: var(--text-primary);
  border: 1px solid var(--border-strong);
}

.btn-outline:hover {
  background: var(--bg-hover);
  border-color: var(--accent);
}

.btn-outline.success {
  color: var(--success-text);
  border-color: var(--success);
  background: var(--success-soft);
}

.btn-outline.accent {
  color: var(--accent-text, var(--accent));
  border-color: var(--accent);
  background: var(--accent-soft, rgba(79, 70, 229, 0.08));
}

.hall-tables-cell {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
  min-width: 110px;
}

.table-num-line {
  display: inline-flex;
  align-items: center;
  gap: 0.32rem;
}

.table-num-line i {
  font-size: 0.72rem;
  opacity: 0.75;
}

/* KPI Strip */
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 0.85rem;
}

.kpi-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  padding: 1rem 1.15rem;
  box-shadow: var(--shadow-sm);
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
}

.kpi-label {
  font-size: 0.8rem;
  font-weight: 500;
  color: var(--text-muted);
}

.kpi-value {
  font-size: 1.3rem;
  font-weight: 700;
  color: var(--text-primary);
  letter-spacing: -0.02em;
}

.kpi-value.success {
  color: var(--success);
}

.kpi-value.accent {
  color: var(--accent-text);
}

/* Toolbar */
.toolbar-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  padding: 0.9rem 1rem;
  box-shadow: var(--shadow-sm);
}

.toolbar-row {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  flex-wrap: wrap;
}

.search-field {
  position: relative;
  flex: 1;
  min-width: 240px;
}

.search-field i {
  position: absolute;
  left: 0.8rem;
  top: 50%;
  transform: translateY(-50%);
  color: var(--text-muted);
  font-size: 0.88rem;
}

.search-field input {
  width: 100%;
  padding: 0.56rem 0.85rem 0.56rem 2.2rem;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-strong);
  background: var(--bg-input);
  color: var(--text-primary);
  font-size: 0.88rem;
}

.date-range {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  flex-wrap: wrap;
}

.date-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  font-size: 0.82rem;
  color: var(--text-muted);
}

.date-chip input {
  padding: 0.48rem 0.6rem;
  font-size: 0.84rem;
}

.status-pills {
  display: inline-flex;
  background: var(--bg-surface-2);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-sm);
  padding: 3px;
  gap: 2px;
  flex-wrap: wrap;
}

.pill-btn {
  border: none;
  background: transparent;
  color: var(--text-secondary);
  padding: 0.38rem 0.7rem;
  border-radius: 6px;
  font-size: 0.82rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.15s ease;
}

.pill-btn.active {
  background: var(--bg-surface);
  color: var(--accent-text);
  box-shadow: var(--shadow-sm);
  font-weight: 600;
}

.toolbar-actions {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  margin-left: auto;
}

.columns-dropdown-wrap {
  position: relative;
}

.columns-menu {
  position: absolute;
  right: 0;
  top: calc(100% + 6px);
  z-index: 50;
  min-width: 220px;
  background: var(--bg-elevated);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm);
  box-shadow: var(--shadow-lg);
  padding: 0.75rem;
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
}

.columns-menu-title {
  font-size: 0.76rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--text-muted);
  margin-bottom: 0.2rem;
}

.column-check {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 0.86rem;
  color: var(--text-primary);
  cursor: pointer;
}

/* Table Card */
.table-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-md);
  overflow: hidden;
}

.table-scroll {
  overflow-x: auto;
}

.data-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.88rem;
}

.data-table thead th {
  position: sticky;
  top: 0;
  background: var(--bg-surface-2);
  color: var(--text-muted);
  font-size: 0.76rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  padding: 0.85rem 0.9rem;
  text-align: left;
  border-bottom: 1px solid var(--border-color);
  white-space: nowrap;
  user-select: none;
}

.data-table thead th.sortable {
  cursor: pointer;
}

.data-table thead th.sortable:hover {
  color: var(--text-primary);
}

.th-inner {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
}

.sort-icon {
  opacity: 0.45;
  font-size: 0.78rem;
}

.sort-icon i.active {
  color: var(--accent);
  opacity: 1;
}

.data-table tbody td {
  padding: 0.85rem 0.9rem;
  border-bottom: 1px solid var(--border-color);
  color: var(--text-primary);
  vertical-align: middle;
}

.data-row {
  cursor: pointer;
  transition: background-color 0.15s ease;
}

.data-row:hover {
  background: var(--bg-hover);
}

.data-row.cancelled {
  opacity: 0.65;
}

.text-right {
  text-align: right !important;
}

.cell-primary {
  font-weight: 500;
  color: var(--text-primary);
}

.cell-sub {
  font-size: 0.78rem;
  color: var(--text-muted);
  margin-top: 2px;
}

.items-hint {
  color: var(--info-text);
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.font-strong {
  font-weight: 600;
}

.text-success {
  color: var(--success);
  font-weight: 500;
}

.text-accent {
  color: var(--accent-text);
  font-weight: 600;
}

.event-cell {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  flex-wrap: wrap;
}

.source-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 0.72rem;
  font-weight: 600;
  padding: 0.12rem 0.5rem;
  border-radius: 999px;
  background: var(--info-soft);
  color: var(--info-text);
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

.iiko-status-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  padding: 0.2rem 0.55rem;
  border-radius: 999px;
  font-size: 0.74rem;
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

.status-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.25rem 0.65rem;
  border-radius: 999px;
  font-size: 0.78rem;
  font-weight: 600;
  white-space: nowrap;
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

.expand-chevron {
  width: 26px;
  height: 26px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: transform 0.2s ease, background-color 0.15s ease;
}

.expand-chevron:hover {
  background: var(--bg-surface-2);
  color: var(--text-primary);
}

.expand-chevron.open {
  transform: rotate(90deg);
  color: var(--accent);
}

.row-actions {
  display: inline-flex;
  align-items: center;
  justify-content: flex-end;
  gap: 0.35rem;
}

.icon-btn {
  width: 30px;
  height: 30px;
  border-radius: 6px;
  border: 1px solid transparent;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  font-size: 0.82rem;
  transition: all 0.15s ease;
}

.icon-btn.warning {
  background: var(--warning-soft);
  color: var(--warning-text);
}

.icon-btn.danger {
  background: var(--danger-soft);
  color: var(--danger-text);
}

.icon-btn.success {
  background: var(--success-soft);
  color: var(--success-text);
}

.icon-btn.info {
  background: var(--info-soft);
  color: var(--info-text);
}

.icon-btn:hover {
  transform: translateY(-1px);
  filter: brightness(0.95);
}

/* Expanded Row */
.detail-row td {
  background: var(--bg-surface-2);
  padding: 1rem 1.25rem !important;
}

.expanded-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 0.85rem;
}

.detail-label {
  display: block;
  font-size: 0.74rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--text-muted);
  margin-bottom: 0.2rem;
}

.expanded-grid p {
  margin: 0;
  font-size: 0.88rem;
  color: var(--text-primary);
}

.comment-span {
  grid-column: 1 / -1;
}

/* Pagination */
.pagination-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.8rem 1rem;
  background: var(--bg-surface-2);
  border-top: 1px solid var(--border-color);
  gap: 0.75rem;
  flex-wrap: wrap;
}

.pagination-info {
  font-size: 0.84rem;
  color: var(--text-muted);
}

.pagination-info strong {
  color: var(--text-primary);
}

.pagination-controls {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.page-size-select {
  padding: 0.38rem 0.6rem;
  font-size: 0.84rem;
  border-radius: 6px;
}

.page-btn {
  width: 32px;
  height: 32px;
  border-radius: 6px;
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  color: var(--text-primary);
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.page-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.page-indicator {
  font-size: 0.84rem;
  font-weight: 500;
  color: var(--text-secondary);
  min-width: 52px;
  text-align: center;
}

.state-box {
  background: var(--bg-surface);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  padding: 2.5rem;
  text-align: center;
  color: var(--text-muted);
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.65rem;
}

.state-box.error {
  color: var(--danger-text);
  background: var(--danger-soft);
  border-color: var(--danger);
}

.toast-success {
  position: fixed;
  right: 1.5rem;
  bottom: 1.5rem;
  z-index: 1200;
  background: var(--success);
  color: #ffffff;
  padding: 0.75rem 1.15rem;
  border-radius: var(--radius-sm);
  box-shadow: var(--shadow-lg);
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 0.9rem;
  font-weight: 500;
}

.table-hall-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  font-size: 0.78rem;
  font-weight: 600;
  color: var(--text-secondary);
  margin-top: 0.2rem;
}

.table-hall-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  flex-shrink: 0;
  display: inline-block;
}

@media (max-width: 768px) {
  .toolbar-actions {
    margin-left: 0;
  }
}
</style>
