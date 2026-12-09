<template>
    <div v-if="show" class="modal-overlay" @click="closeModal">
        <div class="modal-content" @click.stop>
            <h3>Изменение пароля</h3>
            <div class="modal-body">
                <!-- Step 1: Phone number input -->
                <div v-if="currentStep === 1" class="form-group">
                    <label for="phone">Номер телефона</label>
                    <input
                        type="tel"
                        id="phone"
                        v-model="phoneNumber"
                        v-mask="'+7 ### ### ## ##'"
                        placeholder="+7 ___ ___ __ __"
                        required
                        @focus="handlePhoneFocus"
                    >
                    <small class="form-text">Формат: +7 777 888 99 00</small>
                    <button 
                        @click="requestCode" 
                        :disabled="loading || !isValidPhoneNumber"
                        class="primary-button"
                    >
                        <span v-if="!loading">Получить код</span>
                        <i v-else class="fas fa-spinner fa-spin"></i>
                    </button>
                </div>

                <!-- Step 2: Code verification and new password -->
                <div v-if="currentStep === 2">
                    <p class="info-message">На указанный вами адрес электронной почты отправлен код, введите этот код в поле ниже и новый пароль</p>
                    <div class="form-group">
                        <label for="code">Код подтверждения</label>
                        <input
                            type="text"
                            id="code"
                            v-model="confirmationCode"
                            placeholder="Введите код"
                            required
                        >
                    </div>
                    <div class="form-group">
                        <label for="newPassword">Новый пароль</label>
                        <input
                            type="password"
                            id="newPassword"
                            v-model="newPassword"
                            placeholder="Введите новый пароль"
                            required
                        >
                        <small class="form-text">Пароль должен содержать только латинские буквы, цифры и знак подчеркивания</small>
                    </div>
                    <div class="form-group">
                        <label for="confirmPassword">Подтверждение пароля</label>
                        <input
                            type="password"
                            id="confirmPassword"
                            v-model="confirmPassword"
                            placeholder="Подтвердите новый пароль"
                            required
                        >
                    </div>
                    <button 
                        @click="resetPassword" 
                        :disabled="loading || !isFormValid"
                        class="primary-button"
                    >
                        <span v-if="!loading">Изменить пароль</span>
                        <i v-else class="fas fa-spinner fa-spin"></i>
                    </button>
                </div>

                <div v-if="error" class="error-message">
                    {{ error }}
                </div>
                <div v-if="success" class="success-message">
                    {{ success }}
                </div>
            </div>
            <button class="close-button" @click="closeModal">&times;</button>
        </div>
    </div>
</template>

<script>
import { ref, computed } from 'vue'
import axios from '../plugins/axios'

export default {
    name: 'PasswordResetModal',
    props: {
        show: {
            type: Boolean,
            required: true
        }
    },
    emits: ['close', 'success'],
    setup(props, { emit }) {
        const currentStep = ref(1)
        const phoneNumber = ref('+7 ')
        const confirmationCode = ref('')
        const newPassword = ref('')
        const confirmPassword = ref('')
        const loading = ref(false)
        const error = ref('')
        const success = ref('')

        const handlePhoneFocus = (event) => {
            if (!phoneNumber.value) {
                phoneNumber.value = '+7 '
            }
        }

        const isValidPhoneNumber = computed(() => {
            const cleanPhone = phoneNumber.value.replace(/\s/g, '')
            return /^\+7\d{10}$/.test(cleanPhone)
        })

        const isValidPassword = computed(() => {
            return /^[a-zA-Z0-9_]+$/.test(newPassword.value)
        })

        const isFormValid = computed(() => {
            if (currentStep.value === 1) {
                return isValidPhoneNumber.value
            }
            return confirmationCode.value.length > 0 &&
                newPassword.value.length >= 8 &&
                newPassword.value === confirmPassword.value &&
                isValidPassword.value
        })

        const resetForm = () => {
            currentStep.value = 1
            phoneNumber.value = '+7 '
            confirmationCode.value = ''
            newPassword.value = ''
            confirmPassword.value = ''
            error.value = ''
            success.value = ''
        }

        const closeModal = () => {
            resetForm()
            emit('close')
        }

        const requestCode = async () => {
            if (!isValidPhoneNumber.value) {
                error.value = 'Пожалуйста, введите корректный номер телефона'
                return
            }

            loading.value = true
            error.value = ''
            try {
                const cleanPhoneNumber = phoneNumber.value.replace(/\s/g, '')
                const response = await axios.post('/api/password-reset/request/', {
                    phone_number: cleanPhoneNumber
                })
                currentStep.value = 2
                success.value = 'Код подтверждения отправлен на ваш email'
            } catch (err) {
                if (err.response?.data?.error) {
                    error.value = err.response.data.error
                } else {
                    error.value = 'Произошла ошибка при отправке кода'
                }
                if (error.value.includes('Превышено количество попыток')) {
                    setTimeout(closeModal, 3000)
                }
            } finally {
                loading.value = false
            }
        }

        const resetPassword = async () => {
            if (newPassword.value !== confirmPassword.value) {
                error.value = 'Пароли не совпадают'
                return
            }

            if (newPassword.value.length < 8) {
                error.value = 'Пароль должен содержать минимум 8 символов'
                return
            }

            if (!isValidPassword.value) {
                error.value = 'Пароль должен содержать только латинские буквы, цифры и знак подчеркивания'
                return
            }

            try {
                loading.value = true
                error.value = ''
                success.value = ''
                
                const cleanPhoneNumber = phoneNumber.value.replace(/\s/g, '')
                const response = await axios.post('/api/password-reset/confirm/', {
                    phone_number: cleanPhoneNumber,
                    confirmation_code: confirmationCode.value,
                    new_password: newPassword.value,
                    confirm_password: confirmPassword.value
                })
                
                success.value = response.data.message || 'Пароль успешно изменен'
                setTimeout(() => {
                    emit('success')
                    closeModal()
                }, 2000)
            } catch (err) {
                console.error('Password reset error:', err.response?.data)
                if (err.response?.data?.error) {
                    if (Array.isArray(err.response.data.error)) {
                        error.value = err.response.data.error.join('\n')
                    } else {
                        error.value = err.response.data.error
                    }
                } else {
                    error.value = 'Произошла ошибка при смене пароля'
                }
            } finally {
                loading.value = false
            }
        }

        return {
            currentStep,
            phoneNumber,
            confirmationCode,
            newPassword,
            confirmPassword,
            loading,
            error,
            success,
            isFormValid,
            closeModal,
            requestCode,
            resetPassword,
            isValidPhoneNumber,
            handlePhoneFocus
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
    justify-content: center;
    align-items: center;
    padding: 1rem;
    z-index: 1100;
}

.modal-content {
    background: var(--bg-surface);
    color: var(--text-primary);
    border: 1px solid var(--border-color);
    box-shadow: var(--shadow-lg);
    padding: 1.75rem;
    border-radius: var(--radius-md);
    width: 100%;
    max-width: 460px;
    position: relative;
}

.modal-content h3 {
    margin-top: 0;
    margin-bottom: 1.25rem;
    padding-bottom: 0.85rem;
    border-bottom: 1px solid var(--border-color);
    color: var(--text-primary);
    font-size: 1.15rem;
}

.form-group {
    margin-bottom: 1.15rem;
}

.form-group label {
    display: block;
    margin-bottom: 0.45rem;
    color: var(--text-secondary);
    font-size: 0.88rem;
    font-weight: 500;
}

.form-group input {
    width: 100%;
    padding: 0.72rem 0.85rem;
    border: 1px solid var(--border-strong);
    border-radius: var(--radius-sm);
    background: var(--bg-input);
    color: var(--text-primary);
    font-size: 0.95rem;
}

.primary-button {
    width: 100%;
    margin-top: 0.75rem;
    padding: 0.8rem 1rem;
    background: var(--accent);
    color: #ffffff;
    border: none;
    border-radius: var(--radius-sm);
    font-size: 0.95rem;
    font-weight: 600;
    cursor: pointer;
    transition: all 0.2s ease;
}

.primary-button:hover:not(:disabled) {
    background: var(--accent-hover);
}

.primary-button:disabled {
    opacity: 0.55;
    cursor: not-allowed;
}

.close-button {
    position: absolute;
    top: 1.1rem;
    right: 1.1rem;
    background: transparent;
    border: none;
    font-size: 1.45rem;
    line-height: 1;
    cursor: pointer;
    color: var(--text-muted);
    padding: 0.2rem 0.45rem;
    border-radius: 6px;
}

.close-button:hover {
    color: var(--text-primary);
    background: var(--bg-hover);
}

.error-message {
    color: var(--danger-text);
    background: var(--danger-soft);
    padding: 0.7rem 0.85rem;
    border-radius: var(--radius-sm);
    margin-top: 1rem;
    text-align: center;
    font-size: 0.88rem;
}

.success-message {
    color: var(--success-text);
    background: var(--success-soft);
    padding: 0.7rem 0.85rem;
    border-radius: var(--radius-sm);
    margin-top: 1rem;
    text-align: center;
    font-size: 0.88rem;
}

.info-message {
    background-color: var(--bg-surface-2);
    border: 1px solid var(--border-color);
    padding: 0.85rem;
    border-radius: var(--radius-sm);
    margin-bottom: 1.15rem;
    color: var(--text-secondary);
    font-size: 0.86rem;
    line-height: 1.45;
}

.form-text {
    display: block;
    color: var(--text-muted);
    font-size: 0.78rem;
    margin-top: 0.35rem;
}
</style> 