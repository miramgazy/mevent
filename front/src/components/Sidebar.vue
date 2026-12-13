<template>
  <!-- Мобильная верхняя панель -->
  <header class="mobile-topbar">
    <div class="mobile-left">
      <button type="button" class="mobile-menu-btn" @click="mobileOpen = true" aria-label="Открыть меню">
        <i class="fas fa-bars"></i>
      </button>
      <div class="mobile-brand">
        <span class="brand-logo sm"><i class="fas fa-calendar-check"></i></span>
        <span class="brand-name">mEvent</span>
      </div>
    </div>
    <ThemeToggle variant="navbar" />
  </header>

  <!-- Подложка для мобильного drawer -->
  <div v-if="mobileOpen" class="sidebar-backdrop" @click="mobileOpen = false"></div>

  <!-- Боковая панель -->
  <aside :class="['sidebar', { collapsed: isCollapsed, 'mobile-open': mobileOpen }]">
    <div class="sidebar-header">
      <div class="brand-wrap">
        <div class="brand-logo">
          <i class="fas fa-calendar-check"></i>
        </div>
        <div v-show="!isCollapsed || mobileOpen" class="brand-text">
          <span class="brand-name">mEvent</span>
          <span v-if="userCafe" class="brand-cafe" :title="userCafe">{{ userCafe }}</span>
          <span v-else class="brand-sub">Бронирование</span>
        </div>
      </div>

      <button
        type="button"
        class="collapse-btn desktop-only"
        @click="toggleCollapse"
        :title="isCollapsed ? 'Развернуть меню' : 'Свернуть меню'"
        :aria-label="isCollapsed ? 'Развернуть меню' : 'Свернуть меню'"
      >
        <i :class="isCollapsed ? 'fas fa-chevron-right' : 'fas fa-chevron-left'"></i>
      </button>

      <button
        type="button"
        class="collapse-btn mobile-only"
        @click="mobileOpen = false"
        aria-label="Закрыть меню"
      >
        <i class="fas fa-times"></i>
      </button>
    </div>

    <nav class="sidebar-nav">
      <div v-show="!isCollapsed || mobileOpen" class="nav-group-label">Основное</div>

      <router-link to="/bookings" class="side-link" :title="isCollapsed ? 'Заявки' : ''" @click="mobileOpen = false">
        <i class="fas fa-layer-group"></i>
        <span v-show="!isCollapsed || mobileOpen">Заявки</span>
      </router-link>

      <router-link to="/bookings-table" class="side-link" :title="isCollapsed ? 'Таблица данных' : ''" @click="mobileOpen = false">
        <i class="fas fa-table"></i>
        <span v-show="!isCollapsed || mobileOpen">Таблица данных</span>
      </router-link>

      <router-link to="/calendar" class="side-link" :title="isCollapsed ? 'Календарь' : ''" @click="mobileOpen = false">
        <i class="fas fa-calendar-alt"></i>
        <span v-show="!isCollapsed || mobileOpen">Календарь</span>
      </router-link>

      <template v-if="isAdmin && !isSuperAdmin && userCafeId">
        <div class="nav-divider"></div>
        <div v-show="!isCollapsed || mobileOpen" class="nav-group-label">Заведение</div>

        <router-link
          :to="`/cafes/${userCafeId}/settings`"
          class="side-link"
          :title="isCollapsed ? 'Настройки заведения' : ''"
          @click="mobileOpen = false"
        >
          <i class="fas fa-cog"></i>
          <span v-show="!isCollapsed || mobileOpen">Настройки заведения</span>
        </router-link>
      </template>

      <template v-if="isSuperAdmin">
        <div class="nav-divider"></div>
        <div v-show="!isCollapsed || mobileOpen" class="nav-group-label">Управление</div>

        <router-link to="/cafes" class="side-link" :title="isCollapsed ? 'Заведения' : ''" @click="mobileOpen = false">
          <i class="fas fa-store"></i>
          <span v-show="!isCollapsed || mobileOpen">Заведения</span>
        </router-link>

        <router-link to="/users" class="side-link" :title="isCollapsed ? 'Пользователи' : ''" @click="mobileOpen = false">
          <i class="fas fa-users"></i>
          <span v-show="!isCollapsed || mobileOpen">Пользователи</span>
        </router-link>

        <router-link to="/settings" class="side-link" :title="isCollapsed ? 'Настройки' : ''" @click="mobileOpen = false">
          <i class="fas fa-sliders-h"></i>
          <span v-show="!isCollapsed || mobileOpen">Настройки</span>
        </router-link>
      </template>
    </nav>

    <div class="sidebar-footer">
      <div class="theme-row">
        <ThemeToggle variant="navbar" :show-label="!isCollapsed || mobileOpen" />
      </div>

      <div v-if="username" class="profile-box" :title="isCollapsed ? username : ''">
        <span class="user-avatar">{{ username.slice(0, 1).toUpperCase() }}</span>
        <div v-show="!isCollapsed || mobileOpen" class="profile-meta">
          <span class="profile-name">{{ username }}</span>
          <span class="profile-role">{{ roleLabel }}</span>
        </div>
      </div>

      <button
        type="button"
        class="side-link logout-btn"
        :title="isCollapsed ? 'Выход' : ''"
        @click="logout"
      >
        <i class="fas fa-sign-out-alt"></i>
        <span v-show="!isCollapsed || mobileOpen">Выход</span>
      </button>
    </div>
  </aside>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import axios from '../plugins/axios'
import ThemeToggle from './ThemeToggle.vue'

const STORAGE_KEY = 'mevent-sidebar-collapsed'

const router = useRouter()
const isSuperAdmin = ref(false)
const isAdmin = ref(false)
const isAssistant = ref(false)
const username = ref('')
const userCafe = ref('')
const userCafeId = ref(null)
const mobileOpen = ref(false)
const isCollapsed = ref(localStorage.getItem(STORAGE_KEY) === 'true')

const roleLabel = computed(() => {
  if (isSuperAdmin.value) return 'Суперадмин'
  if (isAdmin.value) return 'Администратор'
  if (isAssistant.value) return 'Ассистент'
  return 'Пользователь'
})

const toggleCollapse = () => {
  isCollapsed.value = !isCollapsed.value
  try {
    localStorage.setItem(STORAGE_KEY, String(isCollapsed.value))
  } catch {
    // ignore storage errors
  }
}

const checkUserRole = async () => {
  try {
    const token = localStorage.getItem('access')
    if (!token) return
    const { data } = await axios.get('/api/user/')
    isSuperAdmin.value = Boolean(data.is_superuser)
    isAdmin.value = data.role === 'admin'
    isAssistant.value = data.role === 'assistant'
    username.value = data.username || localStorage.getItem('username') || ''
    if (data.cafe?.name) {
      userCafe.value = data.cafe.name
    }
    if (data.cafe?.id) {
      userCafeId.value = data.cafe.id
    }
    localStorage.setItem('userRole', data.is_superuser ? 'superadmin' : data.role)
  } catch (err) {
    console.error('Ошибка при проверке роли пользователя:', err)
  }
}

const logout = async () => {
  try {
    const refresh = localStorage.getItem('refresh')
    if (refresh) {
      await axios.post('/api/logout/', { refresh })
    }
  } catch (err) {
    console.error('Ошибка при выходе:', err)
  } finally {
    localStorage.removeItem('access')
    localStorage.removeItem('refresh')
    localStorage.removeItem('username')
    localStorage.removeItem('role')
    localStorage.removeItem('userRole')
    mobileOpen.value = false
    router.push('/login')
  }
}

onMounted(() => {
  checkUserRole()
})
</script>

<style scoped>
.sidebar {
  position: sticky;
  top: 0;
  height: 100vh;
  width: 248px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  background: var(--bg-surface);
  border-right: 1px solid var(--border-color);
  transition: width 0.22s ease, transform 0.25s ease;
  z-index: 200;
  overflow: hidden;
}

.sidebar.collapsed {
  width: 74px;
}

.sidebar-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  padding: 1rem 0.9rem;
  border-bottom: 1px solid var(--border-color);
  min-height: 68px;
}

.sidebar.collapsed .sidebar-header {
  justify-content: center;
  padding: 1rem 0.5rem;
  flex-direction: column;
  gap: 0.65rem;
}

.brand-wrap {
  display: flex;
  align-items: center;
  gap: 0.7rem;
  min-width: 0;
}

.brand-logo {
  width: 38px;
  height: 38px;
  border-radius: 10px;
  background: linear-gradient(135deg, #4f46e5, #0ea5e9);
  color: #ffffff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 1.05rem;
  flex-shrink: 0;
  box-shadow: 0 4px 12px rgba(79, 70, 229, 0.25);
}

.brand-logo.sm {
  width: 32px;
  height: 32px;
  font-size: 0.9rem;
  border-radius: 8px;
}

.brand-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.brand-name {
  font-size: 1.05rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--text-primary);
  line-height: 1.2;
}

.brand-cafe,
.brand-sub {
  font-size: 0.74rem;
  color: var(--text-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.brand-cafe {
  color: var(--accent-text);
  font-weight: 600;
}

.collapse-btn {
  width: 28px;
  height: 28px;
  border-radius: 7px;
  border: 1px solid var(--border-color);
  background: var(--bg-surface-2);
  color: var(--text-secondary);
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 0.78rem;
  flex-shrink: 0;
  transition: all 0.18s ease;
}

.collapse-btn:hover {
  border-color: var(--accent);
  color: var(--accent-text);
  background: var(--accent-soft);
}

.sidebar-nav {
  flex: 1;
  padding: 0.9rem 0.65rem;
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  overflow-y: auto;
}

.nav-group-label {
  font-size: 0.7rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--text-muted);
  padding: 0.35rem 0.65rem 0.25rem;
}

.nav-divider {
  height: 1px;
  background: var(--border-color);
  margin: 0.65rem 0.35rem;
}

.side-link {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.68rem 0.78rem;
  border-radius: var(--radius-sm);
  color: var(--text-secondary);
  text-decoration: none;
  font-size: 0.9rem;
  font-weight: 500;
  border: 1px solid transparent;
  background: transparent;
  cursor: pointer;
  width: 100%;
  text-align: left;
  transition: all 0.16s ease;
  white-space: nowrap;
}

.sidebar.collapsed .side-link {
  justify-content: center;
  padding: 0.72rem;
}

.side-link i {
  width: 20px;
  text-align: center;
  font-size: 1rem;
  flex-shrink: 0;
}

.side-link:hover {
  background: var(--bg-hover);
  color: var(--text-primary);
}

.side-link.router-link-active {
  background: var(--accent-soft);
  color: var(--accent-text);
  font-weight: 600;
}

.sidebar-footer {
  padding: 0.85rem 0.65rem;
  border-top: 1px solid var(--border-color);
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
}

.theme-row {
  display: flex;
  justify-content: flex-start;
  padding: 0 0.2rem;
}

.sidebar.collapsed .theme-row {
  justify-content: center;
  padding: 0;
}

.profile-box {
  display: flex;
  align-items: center;
  gap: 0.65rem;
  padding: 0.5rem 0.6rem;
  border-radius: var(--radius-sm);
  background: var(--bg-surface-2);
  border: 1px solid var(--border-color);
}

.sidebar.collapsed .profile-box {
  justify-content: center;
  padding: 0.45rem;
}

.user-avatar {
  width: 30px;
  height: 30px;
  border-radius: 50%;
  background: var(--accent);
  color: #ffffff;
  font-size: 0.82rem;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.profile-meta {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.profile-name {
  font-size: 0.86rem;
  font-weight: 600;
  color: var(--text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.profile-role {
  font-size: 0.72rem;
  color: var(--text-muted);
}

.logout-btn:hover {
  background: var(--danger-soft);
  color: var(--danger-text);
}

/* Mobile topbar & responsive drawer */
.mobile-topbar {
  display: none;
}

.mobile-only {
  display: none;
}

.sidebar-backdrop {
  display: none;
}

@media (max-width: 960px) {
  .mobile-topbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    position: sticky;
    top: 0;
    z-index: 150;
    height: 58px;
    padding: 0 1rem;
    background: var(--bg-navbar);
    backdrop-filter: blur(14px);
    border-bottom: 1px solid var(--border-color);
  }

  .mobile-left {
    display: flex;
    align-items: center;
    gap: 0.75rem;
  }

  .mobile-menu-btn {
    width: 36px;
    height: 36px;
    border-radius: 8px;
    border: 1px solid var(--border-color);
    background: var(--bg-surface-2);
    color: var(--text-primary);
    font-size: 1rem;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }

  .mobile-brand {
    display: flex;
    align-items: center;
    gap: 0.55rem;
  }

  .desktop-only {
    display: none;
  }

  .mobile-only {
    display: inline-flex;
  }

  .sidebar {
    position: fixed;
    top: 0;
    left: 0;
    bottom: 0;
    width: 265px !important;
    transform: translateX(-100%);
    box-shadow: var(--shadow-lg);
  }

  .sidebar.mobile-open {
    transform: translateX(0);
  }

  .sidebar.collapsed .sidebar-header {
    flex-direction: row;
    justify-content: space-between;
    padding: 1rem 0.9rem;
  }

  .sidebar.collapsed .side-link {
    justify-content: flex-start;
    padding: 0.68rem 0.78rem;
  }

  .sidebar.collapsed .profile-box {
    justify-content: flex-start;
    padding: 0.5rem 0.6rem;
  }

  .sidebar.collapsed .theme-row {
    justify-content: flex-start;
  }

  .sidebar-backdrop {
    display: block;
    position: fixed;
    inset: 0;
    background: var(--bg-overlay);
    backdrop-filter: blur(3px);
    z-index: 190;
  }
}
</style>
