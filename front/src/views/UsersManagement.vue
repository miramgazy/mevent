<template>
  <div class="management-page">
    <!-- Шапка страницы -->
    <div class="page-header">
      <div class="header-left">
        <div class="title-row">
          <h1 class="page-heading">Управление пользователями</h1>
          <span class="count-pill">{{ filteredUsers.length }}</span>
        </div>
        <p class="page-subtitle">Учётные записи сотрудников, роли доступа и привязка к заведениям</p>
      </div>

      <div class="header-right">
        <button type="button" class="btn-primary" @click="openCreateForm">
          <i class="fas fa-user-plus"></i>
          <span>Добавить пользователя</span>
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
          placeholder="Поиск по логину, email, телефону или заведению..."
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

      <select v-if="cafes.length" v-model="selectedCafeFilter" class="modern-select">
        <option :value="null">Все заведения</option>
        <option v-for="cafe in cafes" :key="cafe.id" :value="cafe.id">
          {{ cafe.name }}
        </option>
      </select>

      <div class="filter-pills">
        <button
          v-for="opt in roleFilterOptions"
          :key="opt.value"
          type="button"
          :class="['pill-btn', { active: selectedRoleFilter === opt.value }]"
          @click="selectedRoleFilter = opt.value"
        >
          {{ opt.label }}
        </button>
      </div>
    </div>

    <!-- Состояния -->
    <div v-if="loading && !users.length" class="state-box">
      <i class="fas fa-spinner fa-spin"></i>
      <span>Загрузка пользователей...</span>
    </div>

    <div v-if="pageError" class="state-box error">
      <i class="fas fa-exclamation-triangle"></i>
      <span>{{ pageError }}</span>
    </div>

    <!-- Таблица-список пользователей -->
    <div v-if="filteredUsers.length" class="table-card">
      <div class="table-scroll">
        <table class="data-table">
          <thead>
            <tr>
              <th>Пользователь</th>
              <th>Роль</th>
              <th>Заведение</th>
              <th>Телефон</th>
              <th>Создан</th>
              <th class="text-right">Действия</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="user in filteredUsers" :key="user.id" class="data-row">
              <td>
                <div class="user-cell">
                  <span :class="['user-avatar', user.role]">
                    {{ (user.username || '?').slice(0, 1).toUpperCase() }}
                  </span>
                  <div class="user-info">
                    <span class="cell-primary">{{ user.username }}</span>
                    <span class="cell-sub">{{ user.email || 'Email не указан' }}</span>
                  </div>
                </div>
              </td>

              <td>
                <span :class="['role-pill', user.role]">
                  <i :class="roleIcon(user.role)"></i>
                  <span>{{ roleLabel(user.role) }}</span>
                </span>
              </td>

              <td>
                <router-link
                  v-if="user.cafe?.id"
                  :to="`/cafes/${user.cafe.id}/settings`"
                  class="venue-link"
                >
                  <i class="fas fa-store"></i>
                  <span>{{ user.cafe.name }}</span>
                </router-link>
                <span v-else-if="user.role === 'superadmin'" class="cell-sub">Все заведения</span>
                <span v-else class="cell-sub">Не привязано</span>
              </td>

              <td>
                <span v-if="user.phone_number" class="cell-mono">{{ user.phone_number }}</span>
                <span v-else class="cell-sub">—</span>
              </td>

              <td>
                <span class="cell-sub">{{ formatDate(user.date_joined) }}</span>
              </td>

              <td class="text-right">
                <div class="row-actions">
                  <button
                    type="button"
                    class="icon-btn warning"
                    title="Редактировать"
                    @click="editUser(user)"
                  >
                    <i class="fas fa-edit"></i>
                  </button>
                  <button
                    type="button"
                    class="icon-btn danger"
                    title="Удалить"
                    @click="confirmDeleteUser(user)"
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
      <i class="fas fa-users-slash"></i>
      <span>Пользователей по выбранным фильтрам не найдено.</span>
    </div>

    <!-- Модалка создания / редактирования пользователя -->
    <Teleport to="body">
      <div v-if="showForm" class="mgmt-modal-overlay" @click.self="closeForm">
        <div class="mgmt-modal-card" role="dialog" aria-modal="true">
          <div class="mgmt-modal-header">
            <h3>{{ form.id ? 'Редактировать пользователя' : 'Новый пользователь' }}</h3>
            <button type="button" class="mgmt-modal-close" @click="closeForm" aria-label="Закрыть">
              <i class="fas fa-times"></i>
            </button>
          </div>

          <form class="mgmt-modal-body" @submit.prevent="saveUser">
            <div class="form-grid">
              <div class="field">
                <label for="u-username">Логин *</label>
                <input
                  id="u-username"
                  v-model.trim="form.username"
                  type="text"
                  required
                  placeholder="ivan_admin"
                  autocomplete="off"
                />
                <small class="field-hint">Латиница, цифры и знак «_»</small>
              </div>

              <div class="field">
                <label for="u-email">Email *</label>
                <input
                  id="u-email"
                  v-model.trim="form.email"
                  type="email"
                  required
                  placeholder="user@example.com"
                />
              </div>

              <div class="field">
                <label for="u-phone">Телефон *</label>
                <input
                  id="u-phone"
                  v-model="form.phone_number"
                  v-mask="'+7 ### ### ## ##'"
                  type="tel"
                  placeholder="+7 ___ ___ __ __"
                  required
                  @focus="handlePhoneFocus"
                />
                <small class="field-hint">Формат: +7 777 888 99 00</small>
              </div>

              <div class="field">
                <label for="u-password">Пароль {{ form.id ? '(опционально)' : '*' }}</label>
                <input
                  id="u-password"
                  v-model="form.password"
                  type="password"
                  :required="!form.id"
                  autocomplete="new-password"
                  :placeholder="form.id ? 'Оставьте пустым, чтобы не менять' : 'Введите пароль'"
                />
                <small class="field-hint">
                  {{ form.id ? 'Оставьте пустым, чтобы сохранить текущий' : 'Латиница, цифры и знак «_»' }}
                </small>
              </div>

              <div class="field" :class="{ 'full-span': form.role_input === 'superadmin' }">
                <label for="u-role">Роль *</label>
                <select id="u-role" v-model="form.role_input" required>
                  <option value="superadmin">Супер-администратор</option>
                  <option value="admin">Администратор заведения</option>
                  <option value="assistant">Ассистент</option>
                </select>
              </div>

              <div v-if="form.role_input !== 'superadmin'" class="field">
                <label for="u-cafe">Заведение *</label>
                <select id="u-cafe" v-model="form.cafe" required>
                  <option disabled value="">— Выберите заведение —</option>
                  <option v-for="cafe in cafes" :key="cafe.id" :value="cafe.id">
                    {{ cafe.name }}
                  </option>
                </select>
              </div>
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
                <span>{{ saving ? 'Сохранение...' : form.id ? 'Сохранить' : 'Создать' }}</span>
              </button>
            </div>
          </form>
        </div>
      </div>
    </Teleport>

    <!-- Модалка подтверждения удаления -->
    <Teleport to="body">
      <div v-if="userToDelete" class="mgmt-modal-overlay" @click.self="userToDelete = null">
        <div class="mgmt-modal-card sm" role="dialog" aria-modal="true">
          <div class="mgmt-modal-header">
            <h3>Удалить пользователя?</h3>
            <button type="button" class="mgmt-modal-close" @click="userToDelete = null">
              <i class="fas fa-times"></i>
            </button>
          </div>
          <div class="mgmt-modal-body">
            <p class="confirm-text">
              Вы уверены, что хотите удалить пользователя «<strong>{{ userToDelete.username }}</strong>»?
            </p>
            <div class="mgmt-modal-footer">
              <button type="button" class="btn-outline" :disabled="saving" @click="userToDelete = null">
                Отмена
              </button>
              <button type="button" class="btn-danger" :disabled="saving" @click="performDeleteUser">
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
import axios from '../plugins/axios'

const users = ref([])
const cafes = ref([])
const loading = ref(false)
const saving = ref(false)
const pageError = ref('')
const modalError = ref('')
const toastMessage = ref('')

const searchQuery = ref('')
const selectedCafeFilter = ref(null)
const selectedRoleFilter = ref('all')

const roleFilterOptions = [
  { value: 'all', label: 'Все роли' },
  { value: 'superadmin', label: 'Суперадмины' },
  { value: 'admin', label: 'Администраторы' },
  { value: 'assistant', label: 'Ассистенты' },
]

const showForm = ref(false)
const userToDelete = ref(null)

const emptyForm = () => ({
  id: null,
  username: '',
  email: '',
  phone_number: '+7 ',
  password: '',
  role_input: 'assistant',
  cafe: '',
})

const form = ref(emptyForm())

const notify = (msg) => {
  toastMessage.value = msg
  setTimeout(() => {
    toastMessage.value = ''
  }, 3000)
}

const roleLabel = (role) => {
  if (role === 'superadmin') return 'Супер-администратор'
  if (role === 'admin') return 'Администратор заведения'
  return 'Ассистент'
}

const roleIcon = (role) => {
  if (role === 'superadmin') return 'fas fa-crown'
  if (role === 'admin') return 'fas fa-user-shield'
  return 'fas fa-user'
}

const formatDate = (date) => {
  if (!date) return '—'
  return new Date(date).toLocaleDateString('ru-RU')
}

const filteredUsers = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  const roleWeight = { superadmin: 0, admin: 1, assistant: 2 }

  return users.value
    .filter((u) => {
      if (selectedRoleFilter.value !== 'all' && u.role !== selectedRoleFilter.value) {
        return false
      }
      if (selectedCafeFilter.value !== null) {
        if (!u.cafe || u.cafe.id !== selectedCafeFilter.value) return false
      }
      if (q) {
        const hay = [u.username, u.email, u.phone_number, u.cafe?.name, roleLabel(u.role)]
          .filter(Boolean)
          .join(' ')
          .toLowerCase()
        if (!hay.includes(q)) return false
      }
      return true
    })
    .sort((a, b) => {
      const rw = (roleWeight[a.role] ?? 9) - (roleWeight[b.role] ?? 9)
      if (rw !== 0) return rw
      return (a.username || '').localeCompare(b.username || '')
    })
})

const fetchUsers = async () => {
  loading.value = true
  pageError.value = ''
  try {
    const { data } = await axios.get('/api/users/')
    users.value = data
  } catch (err) {
    pageError.value = err.response?.data?.detail || 'Ошибка загрузки пользователей'
  } finally {
    loading.value = false
  }
}

const fetchCafes = async () => {
  try {
    const { data } = await axios.get('/api/cafes/')
    cafes.value = data
  } catch (err) {
    console.error('Ошибка загрузки заведений:', err)
  }
}

const isValidLatinCharacters = (value) => /^[a-zA-Z0-9_]+$/.test(value)

const openCreateForm = () => {
  form.value = emptyForm()
  modalError.value = ''
  showForm.value = true
}

const editUser = (user) => {
  form.value = {
    id: user.id,
    username: user.username || '',
    email: user.email || '',
    phone_number: user.phone_number || '',
    password: '',
    role_input: user.role || 'assistant',
    cafe: user.cafe ? user.cafe.id : '',
  }
  modalError.value = ''
  showForm.value = true
}

const closeForm = () => {
  showForm.value = false
  form.value = emptyForm()
  modalError.value = ''
}

const handlePhoneFocus = () => {
  if (!form.value.phone_number) {
    form.value.phone_number = '+7 '
  }
}

const saveUser = async () => {
  saving.value = true
  modalError.value = ''
  try {
    const data = { ...form.value }

    if (data.phone_number) {
      data.phone_number = data.phone_number.replace(/\s/g, '')
    }

    if (!isValidLatinCharacters(data.username)) {
      modalError.value = 'Логин должен содержать только латинские буквы, цифры и знак подчёркивания'
      saving.value = false
      return
    }

    if (!form.value.id) {
      if (!data.password) {
        modalError.value = 'Пароль обязателен для нового пользователя'
        saving.value = false
        return
      }
      if (!isValidLatinCharacters(data.password)) {
        modalError.value = 'Пароль должен содержать только латинские буквы, цифры и знак подчёркивания'
        saving.value = false
        return
      }
    } else if (data.password && !isValidLatinCharacters(data.password)) {
      modalError.value = 'Пароль должен содержать только латинские буквы, цифры и знак подчёркивания'
      saving.value = false
      return
    }

    delete data.id
    if (form.value.id && !data.password) {
      delete data.password
    }
    if (data.role_input === 'superadmin') {
      delete data.cafe
    }

    if (form.value.id) {
      await axios.put(`/api/users/${form.value.id}/update/`, data)
      notify('Пользователь обновлён')
    } else {
      await axios.post('/api/users/create/', data)
      notify('Пользователь создан')
    }

    await fetchUsers()
    closeForm()
  } catch (err) {
    const resp = err.response?.data
    if (resp && typeof resp === 'object') {
      const messages = []
      for (const field in resp) {
        if (Array.isArray(resp[field])) {
          messages.push(...resp[field])
        } else {
          messages.push(resp[field])
        }
      }
      modalError.value = messages.join(', ') || 'Ошибка при сохранении пользователя'
    } else {
      modalError.value = 'Ошибка при сохранении пользователя'
    }
  } finally {
    saving.value = false
  }
}

const confirmDeleteUser = (user) => {
  userToDelete.value = user
}

const performDeleteUser = async () => {
  if (!userToDelete.value) return
  saving.value = true
  pageError.value = ''
  try {
    const name = userToDelete.value.username
    await axios.delete(`/api/users/${userToDelete.value.id}/`)
    userToDelete.value = null
    await fetchUsers()
    notify(`Пользователь «${name}» удалён`)
  } catch (err) {
    pageError.value = err.response?.data?.error || 'Ошибка удаления пользователя'
  } finally {
    saving.value = false
  }
}

onMounted(async () => {
  await Promise.all([fetchUsers(), fetchCafes()])
})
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
  transition: all 0.16s ease;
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
  gap: 0.75rem;
  flex-wrap: wrap;
  padding: 0.75rem 0.95rem;
  background: var(--bg-surface);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md, 12px);
  box-shadow: var(--shadow-sm);
}

.search-field {
  flex: 1;
  min-width: 230px;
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

.modern-select {
  padding: 0.48rem 0.8rem;
  border-radius: var(--radius-sm, 8px);
  border: 1px solid var(--border-strong, var(--border-color));
  background: var(--bg-surface-2);
  color: var(--text-primary);
  font-size: 0.86rem;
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
  padding: 0.4rem 0.75rem;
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
  padding: 0.82rem 1rem;
  border-bottom: 1px solid var(--border-color);
  color: var(--text-primary);
  vertical-align: middle;
}

.data-table tbody tr:last-child td {
  border-bottom: none;
}

.data-row:hover {
  background: var(--bg-hover, var(--bg-surface-2));
}

.text-right {
  text-align: right !important;
}

.user-cell {
  display: flex;
  align-items: center;
  gap: 0.7rem;
  min-width: 190px;
}

.user-avatar {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: 0.9rem;
  flex-shrink: 0;
}

.user-avatar.superadmin {
  background: rgba(139, 92, 246, 0.16);
  color: #7c3aed;
}

.user-avatar.admin {
  background: var(--accent-soft, rgba(79, 70, 229, 0.15));
  color: var(--accent-text, var(--accent));
}

.user-avatar.assistant {
  background: var(--success-soft);
  color: var(--success-text);
}

.user-info {
  display: flex;
  flex-direction: column;
  gap: 0.12rem;
  min-width: 0;
}

.cell-primary {
  font-weight: 600;
  color: var(--text-primary);
}

.cell-sub {
  font-size: 0.78rem;
  color: var(--text-muted);
}

.cell-mono {
  font-size: 0.84rem;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.role-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.24rem 0.62rem;
  border-radius: 999px;
  font-size: 0.76rem;
  font-weight: 600;
  white-space: nowrap;
}

.role-pill.superadmin {
  background: rgba(139, 92, 246, 0.16);
  color: #7c3aed;
}

.role-pill.admin {
  background: var(--accent-soft, rgba(79, 70, 229, 0.14));
  color: var(--accent-text, var(--accent));
}

.role-pill.assistant {
  background: var(--success-soft);
  color: var(--success-text);
}

.venue-link {
  display: inline-flex;
  align-items: center;
  gap: 0.38rem;
  color: var(--text-primary);
  font-weight: 500;
  text-decoration: none;
}

.venue-link i {
  color: var(--accent);
  font-size: 0.8rem;
}

.venue-link:hover {
  color: var(--accent-text, var(--accent));
  text-decoration: underline;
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
  gap: 0.32rem;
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
  padding: 0.56rem 0.75rem;
  border-radius: 8px;
  border: 1px solid var(--border-strong, var(--border-color));
  background: var(--bg-input, var(--bg-surface-2));
  color: var(--text-primary);
  font-size: 0.9rem;
}

.field input:focus,
.field select:focus {
  outline: none;
  border-color: var(--accent);
}

.field-hint {
  font-size: 0.74rem;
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
