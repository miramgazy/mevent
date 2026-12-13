<template>
  <div class="management-page">
    <!-- Шапка страницы -->
    <div class="page-header">
      <div class="header-left">
        <div class="title-row">
          <h1 class="page-heading">Управление заведениями</h1>
          <span class="count-pill">{{ filteredCafes.length }}</span>
        </div>
        <p class="page-subtitle">
          Нажмите на заведение или кнопку «Настроить», чтобы открыть залы, расписание и подключение iikoCloud API
        </p>
      </div>

      <div class="header-right">
        <button type="button" class="btn-primary" @click="openForm">
          <i class="fas fa-plus"></i>
          <span>Добавить заведение</span>
        </button>
      </div>
    </div>

    <!-- Тулбар поиска и фильтров -->
    <div class="toolbar-card">
      <div class="search-field">
        <i class="fas fa-search"></i>
        <input
          v-model="searchQuery"
          type="text"
          placeholder="Поиск по названию, адресу, телефону или ID..."
        />
        <button
          v-if="searchQuery"
          type="button"
          class="clear-btn"
          @click="searchQuery = ''"
          aria-label="Очистить"
        >
          <i class="fas fa-times"></i>
        </button>
      </div>

      <div class="filter-pills">
        <button
          v-for="opt in filterOptions"
          :key="opt.value"
          type="button"
          :class="['pill-btn', { active: activeFilter === opt.value }]"
          @click="activeFilter = opt.value"
        >
          {{ opt.label }}
        </button>
      </div>
    </div>

    <!-- Состояния -->
    <div v-if="loading && !cafes.length" class="state-box">
      <i class="fas fa-spinner fa-spin"></i>
      <span>Загрузка заведений...</span>
    </div>

    <div v-if="pageError" class="state-box error">
      <i class="fas fa-exclamation-triangle"></i>
      <span>{{ pageError }}</span>
    </div>

    <!-- Таблица-список заведений -->
    <div v-if="filteredCafes.length" class="table-card">
      <div class="table-scroll">
        <table class="data-table">
          <thead>
            <tr>
              <th>Заведение</th>
              <th>Адрес и контакты</th>
              <th>Залы</th>
              <th>iikoCloud</th>
              <th>Публичный календарь</th>
              <th class="text-right">Действия</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="cafe in filteredCafes"
              :key="cafe.id"
              class="clickable-row"
              @click="openSettings(cafe)"
            >
              <td>
                <div class="venue-cell">
                  <div class="venue-avatar">
                    <img v-if="cafe.logo_link" :src="cafe.logo_link" :alt="cafe.name" />
                    <i v-else class="fas fa-store"></i>
                  </div>
                  <div class="venue-info">
                    <span class="cell-primary">{{ cafe.name }}</span>
                    <div class="venue-sub-tags">
                      <span v-if="cafe.organization_id" class="code-tag">ID: {{ cafe.organization_id }}</span>
                      <a
                        v-if="cafe.instagram_account"
                        :href="'https://instagram.com/' + cafe.instagram_account"
                        target="_blank"
                        class="insta-tag"
                        @click.stop
                      >
                        <i class="fab fa-instagram"></i>
                        @{{ cafe.instagram_account }}
                      </a>
                    </div>
                  </div>
                </div>
              </td>

              <td>
                <div class="cell-primary">{{ cafe.address || '—' }}</div>
                <div v-if="cafe.phone_number" class="cell-sub">
                  <i class="fas fa-phone"></i> {{ cafe.phone_number }}
                </div>
              </td>

              <td>
                <div v-if="activeHallsFor(cafe).length" class="halls-preview">
                  <span
                    v-for="hall in activeHallsFor(cafe).slice(0, 3)"
                    :key="hall.id"
                    class="hall-mini-pill"
                  >
                    <span class="hall-dot" :style="{ backgroundColor: hall.color || '#4f46e5' }"></span>
                    <span>{{ hall.name }}</span>
                  </span>
                  <span v-if="activeHallsFor(cafe).length > 3" class="cell-sub">
                    +{{ activeHallsFor(cafe).length - 3 }}
                  </span>
                </div>
                <span v-else class="cell-sub">Не настроены</span>
              </td>

              <td>
                <span :class="['status-pill', cafe.iiko_enabled ? 'active' : 'muted']">
                  <i class="fas fa-plug"></i>
                  <span>{{ cafe.iiko_enabled ? 'Подключён' : 'Выключен' }}</span>
                </span>
              </td>

              <td>
                <div v-if="cafe.public_calendar && cafe.public_url" class="public-link-cell" @click.stop>
                  <a :href="cafe.public_url" target="_blank" class="public-link">
                    <i class="fas fa-external-link-alt"></i>
                    <span>Открыть</span>
                  </a>
                  <button
                    type="button"
                    class="mini-icon-btn"
                    title="Скопировать ссылку"
                    @click="copyPublicUrl(cafe.public_url)"
                  >
                    <i class="fas fa-copy"></i>
                  </button>
                </div>
                <span v-else class="cell-sub">Выключен</span>
              </td>

              <td class="text-right" @click.stop>
                <div class="row-actions">
                  <router-link
                    :to="`/cafes/${cafe.id}/settings`"
                    class="btn-outline sm accent"
                    title="Открыть настройки заведения, залов и iikoCloud"
                  >
                    <i class="fas fa-sliders-h"></i>
                    <span>Настроить</span>
                  </router-link>
                  <button
                    type="button"
                    class="icon-btn warning"
                    title="Редактировать основные данные"
                    @click="editCafe(cafe)"
                  >
                    <i class="fas fa-edit"></i>
                  </button>
                  <button
                    type="button"
                    class="icon-btn danger"
                    title="Удалить заведение"
                    @click="confirmDelete(cafe)"
                  >
                    <i class="fas fa-trash"></i>
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <div v-else-if="!loading" class="state-box">
      <i class="fas fa-store-slash"></i>
      <span>Заведений по выбранным фильтрам не найдено.</span>
    </div>

    <!-- Модальное окно создания / редактирования заведения -->
    <Teleport to="body">
      <div v-if="showForm" class="mgmt-modal-overlay" @click.self="closeForm">
        <div class="mgmt-modal-card" role="dialog" aria-modal="true">
          <div class="mgmt-modal-header">
            <h3>{{ editingCafe ? 'Редактировать заведение' : 'Новое заведение' }}</h3>
            <button type="button" class="mgmt-modal-close" @click="closeForm" aria-label="Закрыть">
              <i class="fas fa-times"></i>
            </button>
          </div>

          <form class="mgmt-modal-body" @submit.prevent="saveCafe">
            <div class="form-grid">
              <div class="field full-span">
                <label for="cafe-name">Название заведения *</label>
                <input
                  id="cafe-name"
                  v-model.trim="formData.name"
                  type="text"
                  required
                  placeholder="Например: Банкетный зал Астана Холл"
                />
              </div>

              <div class="field full-span">
                <label for="cafe-address">Адрес *</label>
                <input
                  id="cafe-address"
                  v-model.trim="formData.address"
                  type="text"
                  required
                  placeholder="Введите адрес заведения"
                />
              </div>

              <div class="field">
                <label for="cafe-phone">Телефон *</label>
                <input
                  id="cafe-phone"
                  v-model.trim="formData.phone_number"
                  type="tel"
                  required
                  placeholder="+7 700 000 00 00"
                />
              </div>

              <div class="field">
                <label for="cafe-instagram">Instagram аккаунт</label>
                <input
                  id="cafe-instagram"
                  v-model.trim="formData.instagram_account"
                  type="text"
                  placeholder="Без символа @"
                />
              </div>
            </div>

            <label class="switch-row">
              <input v-model="formData.public_calendar" type="checkbox" />
              <span>Включить публичный календарь для клиентов</span>
            </label>

            <div v-if="formData.public_calendar" class="public-config-box">
              <div class="field">
                <label for="cafe-logo">URL логотипа</label>
                <input
                  id="cafe-logo"
                  v-model.trim="formData.logo_link"
                  type="url"
                  placeholder="https://example.com/logo.png"
                />
              </div>

              <div v-if="formData.name" class="preview-url-box">
                <span class="preview-label">Ссылка публичного календаря:</span>
                <div class="preview-url-row">
                  <code>{{ getPublicUrl(formData.name) }}</code>
                  <button
                    v-if="editingCafe && editingCafe.public_url"
                    type="button"
                    class="btn-outline sm"
                    @click="previewCalendar"
                  >
                    <i class="fas fa-external-link-alt"></i>
                    <span>Открыть</span>
                  </button>
                </div>
              </div>
            </div>

            <div v-if="editingCafe" class="settings-shortcut-banner">
              <div>
                <strong>Залы, расписание и iikoCloud API</strong>
                <p>Настраиваются на отдельной странице этого заведения.</p>
              </div>
              <router-link
                :to="`/cafes/${editingCafe.id}/settings`"
                class="btn-outline sm accent"
                @click="closeForm"
              >
                <i class="fas fa-sliders-h"></i>
                <span>Перейти в настройки</span>
              </router-link>
            </div>

            <div v-if="modalError" class="modal-error-box">
              <i class="fas fa-exclamation-circle"></i>
              <span>{{ modalError }}</span>
            </div>

            <div class="mgmt-modal-footer">
              <button type="button" class="btn-outline" :disabled="saving" @click="closeForm">
                Отмена
              </button>
              <button type="submit" class="btn-primary" :disabled="saving">
                <i :class="saving ? 'fas fa-spinner fa-spin' : 'fas fa-check'"></i>
                <span>{{ saving ? 'Сохранение...' : editingCafe ? 'Сохранить' : 'Создать заведение' }}</span>
              </button>
            </div>
          </form>
        </div>
      </div>
    </Teleport>

    <!-- Модальное окно подтверждения удаления -->
    <Teleport to="body">
      <div v-if="showDeleteConfirm" class="mgmt-modal-overlay" @click.self="showDeleteConfirm = false">
        <div class="mgmt-modal-card sm" role="dialog" aria-modal="true">
          <div class="mgmt-modal-header">
            <h3>Удалить заведение?</h3>
            <button type="button" class="mgmt-modal-close" @click="showDeleteConfirm = false">
              <i class="fas fa-times"></i>
            </button>
          </div>
          <div class="mgmt-modal-body">
            <p class="confirm-text">
              Вы уверены, что хотите удалить заведение «<strong>{{ cafeToDelete?.name }}</strong>»? Это действие удалит связанные залы и заявки.
            </p>
            <div class="mgmt-modal-footer">
              <button type="button" class="btn-outline" :disabled="saving" @click="showDeleteConfirm = false">
                Отмена
              </button>
              <button type="button" class="btn-danger" :disabled="saving" @click="deleteCafe">
                <i :class="saving ? 'fas fa-spinner fa-spin' : 'fas fa-trash'"></i>
                <span>{{ saving ? 'Удаление...' : 'Удалить' }}</span>
              </button>
            </div>
          </div>
        </div>
      </div>
    </Teleport>

    <Transition name="fade">
      <div v-if="toastMessage" class="toast-success">
        <i class="fas fa-check-circle"></i>
        <span>{{ toastMessage }}</span>
      </div>
    </Transition>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import axios from '../plugins/axios'

const router = useRouter()

const cafes = ref([])
const loading = ref(false)
const saving = ref(false)
const pageError = ref('')
const modalError = ref('')
const toastMessage = ref('')

const searchQuery = ref('')
const activeFilter = ref('all')
const filterOptions = [
  { value: 'all', label: 'Все' },
  { value: 'iiko', label: 'С iikoCloud' },
  { value: 'public', label: 'С публичным календарём' },
]

const showForm = ref(false)
const editingCafe = ref(null)
const showDeleteConfirm = ref(false)
const cafeToDelete = ref(null)

const emptyForm = () => ({
  name: '',
  address: '',
  public_calendar: false,
  instagram_account: '',
  logo_link: '',
  phone_number: '',
})

const formData = ref(emptyForm())

const notify = (msg) => {
  toastMessage.value = msg
  setTimeout(() => {
    toastMessage.value = ''
  }, 3000)
}

const activeHallsFor = (cafe) => {
  if (!cafe || !Array.isArray(cafe.halls)) return []
  return cafe.halls.filter((h) => h.is_active)
}

const filteredCafes = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  return cafes.value.filter((cafe) => {
    if (activeFilter.value === 'iiko' && !cafe.iiko_enabled) return false
    if (activeFilter.value === 'public' && !cafe.public_calendar) return false
    if (q) {
      const hay = [
        cafe.name,
        cafe.address,
        cafe.phone_number,
        cafe.organization_id,
        cafe.instagram_account,
      ]
        .filter(Boolean)
        .join(' ')
        .toLowerCase()
      if (!hay.includes(q)) return false
    }
    return true
  })
})

const getPublicUrl = (name) => {
  if (!name) return ''
  const ru = 'а б в г д е ё ж з и й к л м н о п р с т у ф х ц ч ш щ ъ ы ь э ю я'.split(' ')
  const en = 'a b v g d e e zh z i y k l m n o p r s t u f h ts ch sh sch - y - e yu ya'.split(' ')
  const lower = name.toLowerCase()
  let result = ''
  for (let i = 0; i < lower.length; i++) {
    const idx = ru.indexOf(lower[i])
    result += idx >= 0 ? en[idx] : lower[i]
  }
  const slug = result.replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '')
  return `${window.location.origin}/calendar/${slug}`
}

const previewCalendar = () => {
  if (editingCafe.value?.public_url) {
    window.open(editingCafe.value.public_url, '_blank')
  }
}

const copyPublicUrl = async (url) => {
  try {
    await navigator.clipboard.writeText(url)
    notify('Ссылка публичного календаря скопирована')
  } catch {
    pageError.value = 'Не удалось скопировать ссылку'
  }
}

const openSettings = (cafe) => {
  router.push(`/cafes/${cafe.id}/settings`)
}

const fetchCafes = async () => {
  loading.value = true
  pageError.value = ''
  try {
    const { data } = await axios.get('/api/cafes/')
    cafes.value = data
  } catch (err) {
    if (err.response?.status === 403) {
      pageError.value = 'У вас нет доступа к управлению заведениями'
    } else {
      pageError.value = 'Не удалось загрузить список заведений'
    }
  } finally {
    loading.value = false
  }
}

const openForm = () => {
  editingCafe.value = null
  formData.value = emptyForm()
  modalError.value = ''
  showForm.value = true
}

const editCafe = (cafe) => {
  editingCafe.value = cafe
  formData.value = {
    name: cafe.name || '',
    address: cafe.address || '',
    public_calendar: Boolean(cafe.public_calendar),
    instagram_account: cafe.instagram_account || '',
    logo_link: cafe.logo_link || '',
    phone_number: cafe.phone_number || '',
  }
  modalError.value = ''
  showForm.value = true
}

const closeForm = () => {
  showForm.value = false
  editingCafe.value = null
  modalError.value = ''
  formData.value = emptyForm()
}

const saveCafe = async () => {
  saving.value = true
  modalError.value = ''
  try {
    if (editingCafe.value) {
      await axios.put(`/api/cafes/${editingCafe.value.id}/`, formData.value)
      await fetchCafes()
      closeForm()
      notify('Заведение обновлено')
    } else {
      const { data } = await axios.post('/api/cafes/', formData.value)
      await fetchCafes()
      closeForm()
      notify('Заведение создано')
      if (data?.id) {
        router.push(`/cafes/${data.id}/settings`)
      }
    }
  } catch (err) {
    const data = err.response?.data
    if (err.response?.status === 403) {
      modalError.value = 'У вас нет прав для создания/редактирования заведений'
    } else if (typeof data === 'object' && data !== null) {
      modalError.value = data.error || Object.values(data).flat()[0] || 'Не удалось сохранить заведение'
    } else {
      modalError.value = 'Не удалось сохранить заведение'
    }
  } finally {
    saving.value = false
  }
}

const confirmDelete = (cafe) => {
  cafeToDelete.value = cafe
  showDeleteConfirm.value = true
}

const deleteCafe = async () => {
  if (!cafeToDelete.value) return
  saving.value = true
  pageError.value = ''
  try {
    const name = cafeToDelete.value.name
    await axios.delete(`/api/cafes/${cafeToDelete.value.id}/`)
    await fetchCafes()
    showDeleteConfirm.value = false
    cafeToDelete.value = null
    notify(`Заведение «${name}» удалено`)
  } catch (err) {
    pageError.value = err.response?.data?.error || 'Не удалось удалить заведение'
  } finally {
    saving.value = false
  }
}

onMounted(fetchCafes)
</script>

<style scoped>
.management-page {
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

.title-row {
  display: flex;
  align-items: center;
  gap: 0.6rem;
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

.btn-primary,
.btn-outline,
.btn-danger {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  padding: 0.55rem 0.95rem;
  border-radius: var(--radius-sm, 8px);
  font-size: 0.88rem;
  font-weight: 500;
  cursor: pointer;
  text-decoration: none;
  transition: all 0.16s ease;
}

.btn-primary.sm,
.btn-outline.sm {
  padding: 0.38rem 0.72rem;
  font-size: 0.82rem;
}

.btn-primary {
  background: var(--accent);
  color: #ffffff;
  border: 1px solid transparent;
  box-shadow: 0 2px 8px rgba(79, 70, 229, 0.25);
}

.btn-primary:hover:not(:disabled) {
  background: var(--accent-hover, var(--accent));
  transform: translateY(-1px);
}

.btn-outline {
  background: var(--bg-surface);
  color: var(--text-primary);
  border: 1px solid var(--border-strong, var(--border-color));
}

.btn-outline:hover:not(:disabled) {
  background: var(--bg-hover);
  border-color: var(--accent);
}

.btn-outline.accent {
  color: var(--accent-text, var(--accent));
  border-color: var(--accent);
  background: var(--accent-soft, rgba(79, 70, 229, 0.08));
}

.btn-danger {
  background: var(--danger, #dc2626);
  color: #ffffff;
  border: 1px solid transparent;
}

.btn-primary:disabled,
.btn-outline:disabled,
.btn-danger:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

/* Тулбар */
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

.clear-btn {
  border: none;
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
}

.filter-pills {
  display: flex;
  align-items: center;
  gap: 0.35rem;
  flex-wrap: wrap;
}

.pill-btn {
  border: 1px solid var(--border-color);
  background: var(--bg-surface-2);
  color: var(--text-secondary);
  padding: 0.4rem 0.78rem;
  border-radius: 999px;
  font-size: 0.82rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.15s ease;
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
}

.state-box.error {
  background: var(--danger-soft);
  border-color: var(--danger);
  color: var(--danger-text);
  padding: 0.9rem 1.1rem;
  justify-content: flex-start;
}

/* Таблица */
.table-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md, 12px);
  box-shadow: var(--shadow-sm);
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

.data-table th {
  text-align: left;
  padding: 0.78rem 1rem;
  font-size: 0.74rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--text-muted);
  background: var(--bg-surface-2);
  border-bottom: 1px solid var(--border-color);
  white-space: nowrap;
}

.data-table td {
  padding: 0.85rem 1rem;
  border-bottom: 1px solid var(--border-color);
  color: var(--text-primary);
  vertical-align: middle;
}

.data-table tbody tr:last-child td {
  border-bottom: none;
}

.clickable-row {
  cursor: pointer;
  transition: background-color 0.15s ease;
}

.clickable-row:hover {
  background: var(--bg-hover, var(--bg-surface-2));
}

.text-right {
  text-align: right !important;
}

.venue-cell {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  min-width: 210px;
}

.venue-avatar {
  width: 40px;
  height: 40px;
  border-radius: 10px;
  background: var(--accent-soft, rgba(79, 70, 229, 0.12));
  color: var(--accent-text, var(--accent));
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  overflow: hidden;
  border: 1px solid var(--border-color);
}

.venue-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.venue-info {
  display: flex;
  flex-direction: column;
  gap: 0.22rem;
  min-width: 0;
}

.cell-primary {
  font-weight: 600;
  color: var(--text-primary);
}

.cell-sub {
  font-size: 0.78rem;
  color: var(--text-muted);
  margin-top: 2px;
}

.venue-sub-tags {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  flex-wrap: wrap;
}

.code-tag {
  font-size: 0.72rem;
  color: var(--text-muted);
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
}

.insta-tag {
  display: inline-flex;
  align-items: center;
  gap: 0.22rem;
  font-size: 0.75rem;
  color: #e1306c;
  text-decoration: none;
  font-weight: 500;
}

.insta-tag:hover {
  text-decoration: underline;
}

.halls-preview {
  display: flex;
  align-items: center;
  gap: 0.35rem;
  flex-wrap: wrap;
  max-width: 240px;
}

.hall-mini-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.32rem;
  padding: 0.18rem 0.5rem;
  border-radius: 999px;
  background: var(--bg-surface-2);
  border: 1px solid var(--border-color);
  font-size: 0.75rem;
  color: var(--text-secondary);
}

.hall-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.status-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.32rem;
  padding: 0.24rem 0.6rem;
  border-radius: 999px;
  font-size: 0.76rem;
  font-weight: 600;
  white-space: nowrap;
}

.status-pill.active {
  background: var(--success-soft);
  color: var(--success-text);
}

.status-pill.muted {
  background: var(--bg-surface-2);
  color: var(--text-muted);
  border: 1px solid var(--border-color);
}

.public-link-cell {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
}

.public-link {
  display: inline-flex;
  align-items: center;
  gap: 0.32rem;
  color: var(--accent-text, var(--accent));
  font-size: 0.82rem;
  font-weight: 600;
  text-decoration: none;
}

.public-link:hover {
  text-decoration: underline;
}

.mini-icon-btn {
  width: 28px;
  height: 28px;
  border-radius: 6px;
  border: 1px solid var(--border-color);
  background: var(--bg-surface-2);
  color: var(--text-muted);
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 0.75rem;
}

.mini-icon-btn:hover {
  border-color: var(--accent);
  color: var(--accent-text, var(--accent));
}

.row-actions {
  display: inline-flex;
  align-items: center;
  justify-content: flex-end;
  gap: 0.4rem;
}

.icon-btn {
  width: 34px;
  height: 34px;
  border-radius: 8px;
  border: 1px solid transparent;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 0.85rem;
  transition: transform 0.15s ease;
}

.icon-btn:hover {
  transform: translateY(-1px);
}

.icon-btn.warning {
  background: var(--warning-soft);
  color: var(--warning-text);
}

.icon-btn.danger {
  background: var(--danger-soft);
  color: var(--danger-text);
}

/* Модалки */
.mgmt-modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.58);
  backdrop-filter: blur(4px);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 1rem;
  z-index: 2100;
}

.mgmt-modal-card {
  width: 100%;
  max-width: 560px;
  max-height: 90vh;
  display: flex;
  flex-direction: column;
  background: var(--bg-surface);
  color: var(--text-primary);
  border: 1px solid var(--border-color);
  border-radius: 14px;
  box-shadow: 0 24px 48px rgba(15, 23, 42, 0.28);
  overflow: hidden;
}

.mgmt-modal-card.sm {
  max-width: 420px;
}

.mgmt-modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1rem 1.25rem;
  border-bottom: 1px solid var(--border-color);
  background: var(--bg-surface-2);
}

.mgmt-modal-header h3 {
  margin: 0;
  font-size: 1.05rem;
  font-weight: 700;
}

.mgmt-modal-close {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  border: none;
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
}

.mgmt-modal-close:hover {
  background: var(--border-color);
  color: var(--text-primary);
}

.mgmt-modal-body {
  padding: 1.25rem;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.85rem;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}

.field.full-span {
  grid-column: 1 / -1;
}

.field label {
  font-size: 0.82rem;
  font-weight: 600;
  color: var(--text-secondary);
}

.field input,
.field select {
  width: 100%;
  box-sizing: border-box;
  padding: 0.58rem 0.75rem;
  border-radius: 8px;
  border: 1px solid var(--border-strong, var(--border-color));
  background: var(--bg-input, var(--bg-surface-2));
  color: var(--text-primary);
  font-size: 0.9rem;
}

.field input:focus {
  outline: none;
  border-color: var(--accent);
}

.switch-row {
  display: inline-flex;
  align-items: center;
  gap: 0.55rem;
  font-size: 0.88rem;
  font-weight: 500;
  color: var(--text-primary);
  cursor: pointer;
}

.switch-row input[type='checkbox'] {
  width: 1.05rem;
  height: 1.05rem;
  accent-color: var(--accent);
}

.public-config-box {
  padding: 0.85rem;
  border-radius: 10px;
  background: var(--bg-surface-2);
  border: 1px solid var(--border-color);
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.preview-url-box {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}

.preview-label {
  font-size: 0.76rem;
  color: var(--text-muted);
}

.preview-url-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.preview-url-row code {
  font-size: 0.8rem;
  color: var(--accent-text, var(--accent));
  word-break: break-all;
}

.settings-shortcut-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  flex-wrap: wrap;
  padding: 0.8rem 0.95rem;
  border-radius: 10px;
  background: var(--bg-surface-2);
  border: 1px dashed var(--border-strong, var(--border-color));
}

.settings-shortcut-banner strong {
  font-size: 0.86rem;
  color: var(--text-primary);
}

.settings-shortcut-banner p {
  margin: 0.15rem 0 0;
  font-size: 0.78rem;
  color: var(--text-muted);
}

.modal-error-box {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.65rem 0.85rem;
  border-radius: 8px;
  background: var(--danger-soft);
  color: var(--danger-text);
  font-size: 0.85rem;
}

.confirm-text {
  margin: 0;
  font-size: 0.92rem;
  line-height: 1.5;
  color: var(--text-secondary);
}

.mgmt-modal-footer {
  display: flex;
  justify-content: flex-end;
  gap: 0.6rem;
  padding-top: 0.4rem;
}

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

@media (max-width: 640px) {
  .form-grid {
    grid-template-columns: 1fr;
  }
}
</style>
