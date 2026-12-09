<template>
  <div class="login-page">
    <div class="login-ambient" aria-hidden="true"></div>

    <div class="login-top-bar">
      <ThemeToggle variant="floating" :show-label="true" />
    </div>

    <div class="login-card">
      <div class="login-brand">
        <div class="brand-mark">
          <i class="fas fa-calendar-check"></i>
        </div>
        <h1>mEvent</h1>
        <p>Система управления банкетами и бронированиями</p>
      </div>

      <div class="login-tabs" role="tablist">
        <button
          type="button"
          :class="['tab-button', { active: activeTab === 'username' }]"
          @click="activeTab = 'username'"
        >
          <i class="fas fa-user"></i>
          <span>По логину</span>
        </button>
        <button
          type="button"
          :class="['tab-button', { active: activeTab === 'phone' }]"
          @click="activeTab = 'phone'"
        >
          <i class="fas fa-phone"></i>
          <span>По телефону</span>
        </button>
      </div>

      <form @submit.prevent="handleLogin" class="login-form">
        <div v-if="activeTab === 'username'" class="form-group">
          <label for="username">Имя пользователя</label>
          <div class="input-with-icon">
            <i class="fas fa-user input-icon"></i>
            <input
              type="text"
              id="username"
              v-model="username"
              required
              autocomplete="username"
              placeholder="Введите логин"
            />
          </div>
        </div>

        <div v-if="activeTab === 'phone'" class="form-group">
          <label for="phone">Номер телефона</label>
          <div class="input-with-icon">
            <i class="fas fa-phone input-icon"></i>
            <input
              type="tel"
              id="phone"
              v-model="phoneNumber"
              required
              autocomplete="tel"
              placeholder="+77071234567"
              @input="formatPhoneNumber"
            />
          </div>
          <div class="input-hint">Формат: +77071234567</div>
        </div>

        <div class="form-group">
          <label for="password">Пароль</label>
          <div class="input-with-icon">
            <i class="fas fa-lock input-icon"></i>
            <input
              :type="showPassword ? 'text' : 'password'"
              id="password"
              v-model="password"
              required
              autocomplete="current-password"
              placeholder="Введите пароль"
            />
            <button
              type="button"
              class="toggle-password-btn"
              @click="showPassword = !showPassword"
              :aria-label="showPassword ? 'Скрыть пароль' : 'Показать пароль'"
            >
              <i :class="showPassword ? 'fas fa-eye-slash' : 'fas fa-eye'"></i>
            </button>
          </div>
        </div>

        <div v-if="error" class="error-banner">
          <i class="fas fa-exclamation-circle"></i>
          <span>{{ error }}</span>
        </div>

        <button
          type="submit"
          class="submit-btn"
          :disabled="loading || (activeTab === 'phone' && !isValidPhoneNumber)"
        >
          <span v-if="!loading">Войти в систему</span>
          <i v-else class="fas fa-spinner fa-spin"></i>
        </button>

        <div class="reset-password-link">
          <a href="#" @click.prevent="showResetModal = true">Забыли или хотите изменить пароль?</a>
        </div>
      </form>
    </div>

    <PasswordResetModal
      :show="showResetModal"
      @close="showResetModal = false"
      @success="handleResetSuccess"
    />
  </div>
</template>

<script>
import { ref, computed, watch } from 'vue'
import { useRouter } from 'vue-router'
import axios from '../plugins/axios'
import PasswordResetModal from '../components/PasswordResetModal.vue'
import ThemeToggle from '../components/ThemeToggle.vue'

export default {
  name: 'Login',
  components: {
    PasswordResetModal,
    ThemeToggle,
  },
  setup() {
    const router = useRouter()
    const activeTab = ref('username')
    const username = ref('')
    const phoneNumber = ref('')
    const password = ref('')
    const showPassword = ref(false)
    const error = ref('')
    const loading = ref(false)
    const showResetModal = ref(false)

    const isValidPhoneNumber = computed(() => /^\+?\d{11,12}$/.test(phoneNumber.value))

    const formatPhoneNumber = () => {
      let formatted = phoneNumber.value.replace(/[^\d+]/g, '')
      if (formatted.includes('+')) {
        formatted = '+' + formatted.replace(/\+/g, '')
      }
      formatted = formatted.startsWith('+') ? formatted.slice(0, 12) : formatted.slice(0, 11)
      phoneNumber.value = formatted
    }

    const handleLogin = async () => {
      try {
        if (activeTab.value === 'phone' && !isValidPhoneNumber.value) {
          error.value = 'Введите номер телефона в правильном формате'
          return
        }

        loading.value = true
        error.value = ''

        const loginData = {
          login_type: activeTab.value,
          password: password.value,
        }

        if (activeTab.value === 'username') {
          loginData.username = username.value
        } else {
          let phone = phoneNumber.value
          if (!phone.startsWith('+')) {
            phone = '+' + phone
          }
          loginData.phone_number = phone
        }

        const response = await axios.post('/api/login/', loginData)

        localStorage.setItem('access', response.data.access)
        localStorage.setItem('refresh', response.data.refresh)
        localStorage.setItem('username', response.data.username)
        localStorage.setItem('userRole', response.data.role)
        if (response.data.phone_number) {
          localStorage.setItem('phoneNumber', response.data.phone_number)
        }

        router.push('/bookings')
      } catch (err) {
        if (err.response?.status === 401) {
          error.value =
            activeTab.value === 'username'
              ? 'Неверное имя пользователя или пароль'
              : 'Неверный номер телефона или пароль'
        } else {
          error.value = 'Произошла ошибка при входе в систему'
        }
      } finally {
        loading.value = false
      }
    }

    const clearError = () => {
      error.value = ''
    }

    watch(activeTab, () => {
      clearError()
      password.value = ''
      if (activeTab.value === 'username') {
        phoneNumber.value = ''
      } else {
        username.value = ''
      }
    })

    watch(username, clearError)
    watch(phoneNumber, clearError)
    watch(password, clearError)

    const handleResetSuccess = () => {
      error.value = ''
      password.value = ''
    }

    return {
      activeTab,
      username,
      phoneNumber,
      password,
      showPassword,
      error,
      loading,
      showResetModal,
      handleLogin,
      handleResetSuccess,
      formatPhoneNumber,
      isValidPhoneNumber,
    }
  },
}
</script>

<style scoped>
.login-page {
  position: relative;
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 100vh;
  padding: 1.5rem;
  background-color: var(--bg-app);
  overflow: hidden;
}

.login-ambient {
  position: absolute;
  inset: 0;
  pointer-events: none;
  background:
    radial-gradient(circle at 18% 20%, rgba(99, 102, 241, 0.16), transparent 42%),
    radial-gradient(circle at 82% 80%, rgba(14, 165, 233, 0.14), transparent 44%);
}

.login-top-bar {
  position: fixed;
  top: 1.25rem;
  right: 1.25rem;
  z-index: 20;
}

.login-card {
  position: relative;
  z-index: 1;
  width: 100%;
  max-width: 420px;
  padding: 2.25rem;
  border-radius: var(--radius-lg);
  background: var(--bg-surface);
  border: 1px solid var(--border-color);
  box-shadow: var(--shadow-lg);
}

.login-brand {
  text-align: center;
  margin-bottom: 1.75rem;
}

.brand-mark {
  width: 52px;
  height: 52px;
  margin: 0 auto 0.9rem;
  border-radius: 14px;
  background: linear-gradient(135deg, #4f46e5, #0ea5e9);
  color: #ffffff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 1.4rem;
  box-shadow: 0 8px 20px rgba(79, 70, 229, 0.3);
}

.login-brand h1 {
  font-size: 1.55rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--text-primary);
  margin-bottom: 0.35rem;
}

.login-brand p {
  font-size: 0.9rem;
  color: var(--text-muted);
}

.login-tabs {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.35rem;
  padding: 0.3rem;
  margin-bottom: 1.5rem;
  border-radius: var(--radius-sm);
  background: var(--bg-surface-2);
  border: 1px solid var(--border-color);
}

.tab-button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.45rem;
  padding: 0.6rem 0.75rem;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--text-secondary);
  font-size: 0.88rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
}

.tab-button.active {
  background: var(--bg-surface);
  color: var(--accent-text);
  box-shadow: var(--shadow-sm);
  font-weight: 600;
}

.form-group {
  margin-bottom: 1.15rem;
}

.form-group label {
  display: block;
  margin-bottom: 0.45rem;
  font-size: 0.86rem;
  font-weight: 500;
  color: var(--text-secondary);
}

.input-with-icon {
  position: relative;
  display: flex;
  align-items: center;
}

.input-icon {
  position: absolute;
  left: 0.9rem;
  color: var(--text-muted);
  font-size: 0.9rem;
  pointer-events: none;
}

.input-with-icon input {
  width: 100%;
  padding: 0.78rem 2.5rem 0.78rem 2.5rem;
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm);
  background: var(--bg-input);
  color: var(--text-primary);
  font-size: 0.95rem;
}

.toggle-password-btn {
  position: absolute;
  right: 0.65rem;
  border: none;
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
  padding: 0.35rem;
  border-radius: 6px;
}

.toggle-password-btn:hover {
  color: var(--text-primary);
}

.input-hint {
  margin-top: 0.35rem;
  font-size: 0.78rem;
  color: var(--text-muted);
}

.error-banner {
  display: flex;
  align-items: center;
  gap: 0.55rem;
  padding: 0.75rem 0.9rem;
  margin-bottom: 1rem;
  border-radius: var(--radius-sm);
  background: var(--danger-soft);
  color: var(--danger-text);
  font-size: 0.86rem;
  font-weight: 500;
}

.submit-btn {
  width: 100%;
  padding: 0.88rem 1rem;
  border: none;
  border-radius: var(--radius-sm);
  background: var(--accent);
  color: #ffffff;
  font-size: 0.96rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s ease;
  box-shadow: 0 4px 12px rgba(79, 70, 229, 0.28);
}

.submit-btn:hover:not(:disabled) {
  background: var(--accent-hover);
  transform: translateY(-1px);
}

.submit-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
  box-shadow: none;
}

.reset-password-link {
  text-align: center;
  margin-top: 1.15rem;
}

.reset-password-link a {
  color: var(--accent-text);
  text-decoration: none;
  font-size: 0.86rem;
  font-weight: 500;
}

.reset-password-link a:hover {
  text-decoration: underline;
}

@media (max-width: 480px) {
  .login-card {
    padding: 1.65rem;
  }

  .login-top-bar {
    top: 0.85rem;
    right: 0.85rem;
  }
}
</style>
