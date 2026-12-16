<template>
    <!-- Модальное окно подтверждения -->
    <div v-if="confirmationBooking" class="modal-overlay">
        <div class="modal-content confirmation-modal">
            <div class="modal-header">
                <div class="confirmation-title">
                    <h3>Подтверждение заявки</h3>
                    <h4>{{ confirmationBooking.client_name }} - {{ confirmationBooking.event_name || 'Без названия' }}</h4>
                    <p class="booking-datetime">от {{ formatDate(confirmationBooking.date) }} в {{ formatTime(confirmationBooking.time) }}</p>
                </div>
                <button class="close-button" @click="closeConfirmationForm">&times;</button>
            </div>

            <div class="confirmation-content">
                <div v-if="!confirmationCodeSent" class="confirmation-step">
                    <p class="confirmation-description">Выберите метод подтверждения:</p>
                    <div class="confirmation-methods">
                        <label class="method-option">
                            <input type="radio" value="whatsapp" v-model="confirmationMethod" />
                            <span class="method-label">
                                <i class="fab fa-whatsapp"></i>
                                WhatsApp
                            </span>
                        </label>
                        <label class="method-option">
                            <input type="radio" value="email" v-model="confirmationMethod" />
                            <span class="method-label">
                                <i class="fas fa-envelope"></i>
                                Email
                            </span>
                        </label>
                    </div>
                    <div class="confirmation-actions">
                        <button class="action-button confirm" @click="sendConfirmationCode"
                            :disabled="loadingConfirm">
                            <i class="fas fa-paper-plane"></i>
                            {{ loadingConfirm ? 'Отправка...' : 'Отправить код' }}
                        </button>
                        <button class="action-button cancel" @click="closeConfirmationForm">
                            <i class="fas fa-times"></i>
                            Отмена
                        </button>
                    </div>
                </div>

                <div v-if="confirmationCodeSent" class="confirmation-step">
                    <p class="confirmation-description">Введите код подтверждения, отправленный на {{
                        confirmationMethod === 'email' ? 'email' : 'WhatsApp' }}:</p>
                    <div class="code-input-container">
                        <input v-model="confirmationCode" type="text" class="code-input" placeholder="Введите код"
                            maxlength="6" />
                    </div>
                    <div class="confirmation-actions">
                        <button class="action-button confirm" @click="confirmBookingCode" :disabled="loadingVerify">
                            <i class="fas fa-check"></i>
                            {{ loadingVerify ? 'Проверка...' : 'Подтвердить' }}
                        </button>
                        <button class="action-button cancel" @click="closeConfirmationForm">
                            <i class="fas fa-times"></i>
                            Отмена
                        </button>
                    </div>
                </div>

                <div v-if="confirmationError" class="error">{{ confirmationError }}</div>
                <div v-if="confirmationErrorFinal" class="error">{{ confirmationErrorFinal }}</div>
            </div>
        </div>
    </div>

    <!-- Модальное окно подтверждения удаления -->
    <div v-if="showDeleteModal" class="modal-overlay">
        <div class="modal-content confirmation-modal">
            <div class="modal-header">
                <h3>Подтверждение удаления заявки #{{ bookingToDelete }}</h3>
                <button class="close-button" @click="cancelDelete">&times;</button>
            </div>

            <div class="confirmation-content">
                <p class="confirmation-description">Вы уверены, что хотите удалить эту заявку?</p>
                <div class="confirmation-actions">
                    <button class="action-button confirm" @click="confirmDelete">
                        <i class="fas fa-check"></i>
                        Подтвердить
                    </button>
                    <button class="action-button cancel" @click="cancelDelete">
                        <i class="fas fa-times"></i>
                        Отмена
                    </button>
                </div>
            </div>
        </div>
    </div>
</template>

<script>
import axios from '../plugins/axios'

export default {
    name: 'BookingConfirmation',
    emits: [
        'close-confirmation',
        'close-delete',
        'booking-confirmed',
        'booking-deleted',
        'booking-updated',
        'error'
    ],
    props: {
        confirmationBooking: {
            type: Object,
            default: null
        },
        showDeleteModal: {
            type: Boolean,
            default: false
        },
        bookingToDelete: {
            type: [Number, String],
            default: null
        }
    },
    data() {
        return {
            confirmationMethod: 'whatsapp',
            confirmationCode: '',
            confirmationCodeSent: false,
            loadingConfirm: false,
            loadingVerify: false,
            confirmationError: null,
            confirmationErrorFinal: null
        }
    },
    methods: {
        formatDate(date) {
            if (!date) return 'Нет данных'
            const [year, month, day] = date.split('-')
            return `${day}-${month}-${year}`
        },
        formatTime(time) {
            if (!time) return 'Нет данных'
            return time.slice(0, 5)
        },
        async sendConfirmationCode() {
            this.loadingConfirm = true;
            this.confirmationError = null;
            try {
                const token = localStorage.getItem("access");
                if (!token) {
                    throw new Error("Токен авторизации не найден");
                }

                console.log(`Отправка кода подтверждения для брони #${this.confirmationBooking.id} через ${this.confirmationMethod}`);
                
                const response = await axios.post(
                    `/bookings/${this.confirmationBooking.id}/send-code/`,
                    { method: this.confirmationMethod },
                    { headers: { Authorization: `Bearer ${token}` } }
                );

                console.log('Ответ сервера:', response.data);
                this.confirmationCodeSent = true;
            } catch (error) {
                console.error('Ошибка при отправке кода:', error);
                console.error('Детали ошибки:', {
                    response: error.response?.data,
                    status: error.response?.status,
                    message: error.message
                });

                if (error.response?.status === 401) {
                    this.confirmationError = "Ошибка авторизации. Пожалуйста, перезайдите в систему.";
                } else if (error.response?.status === 403) {
                    this.confirmationError = "У вас нет прав для выполнения этого действия.";
                } else if (error.response?.data?.error) {
                    this.confirmationError = error.response.data.error;
                } else if (error.response?.data?.detail) {
                    this.confirmationError = error.response.data.detail;
                } else {
                    this.confirmationError = "Ошибка при отправке кода. Пожалуйста, попробуйте позже.";
                }
            } finally {
                this.loadingConfirm = false;
            }
        },
        async confirmBookingCode() {
            this.loadingVerify = true;
            this.confirmationErrorFinal = null;
            try {
                const token = localStorage.getItem("access");
                if (!token) {
                    throw new Error("Токен авторизации не найден");
                }

                if (!this.confirmationCode) {
                    throw new Error("Код подтверждения не введен");
                }

                console.log(`Подтверждение брони #${this.confirmationBooking.id} с кодом`);
                
                const response = await axios.post(
                    `/bookings/${this.confirmationBooking.id}/confirm/`,
                    { code: this.confirmationCode },
                    { headers: { Authorization: `Bearer ${token}` } }
                );

                console.log('Ответ сервера при подтверждении:', response.data);
                this.$emit('booking-confirmed', this.confirmationBooking.id);
                this.closeConfirmationForm();
            } catch (error) {
                console.error('Ошибка при подтверждении кода:', error);
                console.error('Детали ошибки:', {
                    response: error.response?.data,
                    status: error.response?.status,
                    message: error.message
                });

                if (error.message === "Код подтверждения не введен") {
                    this.confirmationErrorFinal = "Пожалуйста, введите код подтверждения";
                } else if (error.response?.status === 401) {
                    this.confirmationErrorFinal = "Ошибка авторизации. Пожалуйста, перезайдите в систему.";
                } else if (error.response?.status === 403) {
                    this.confirmationErrorFinal = "У вас нет прав для выполнения этого действия.";
                } else if (error.response?.data?.error) {
                    this.confirmationErrorFinal = error.response.data.error;
                } else if (error.response?.data?.detail) {
                    this.confirmationErrorFinal = error.response.data.detail;
                } else {
                    this.confirmationErrorFinal = "Ошибка при подтверждении кода. Пожалуйста, попробуйте позже.";
                }
            } finally {
                this.loadingVerify = false;
            }
        },
        async confirmDelete() {
            try {
                const token = localStorage.getItem("access");
                await axios.delete(`/delete/${this.bookingToDelete}/`, {
                    headers: {
                        Authorization: `Bearer ${token}`,
                    },
                });
                this.$emit('booking-deleted', this.bookingToDelete);
                this.cancelDelete();
            } catch (error) {
                this.$emit('error', "Ошибка при удалении заявки");
                console.error(error);
            }
        },
        closeConfirmationForm() {
            this.$emit('close-confirmation');
            this.confirmationCode = '';
            this.confirmationCodeSent = false;
            this.confirmationError = null;
            this.confirmationErrorFinal = null;
        },
        cancelDelete() {
            this.$emit('close-delete');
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
    border-radius: var(--radius-md);
    box-shadow: var(--shadow-lg);
    padding: 1.5rem;
    width: 100%;
    max-width: 500px;
    max-height: 90vh;
    overflow-y: auto;
}

.modal-header {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 1rem;
    padding-bottom: 1rem;
    margin-bottom: 1rem;
    border-bottom: 1px solid var(--border-color);
}

.close-button {
    background: transparent;
    border: none;
    font-size: 1.5rem;
    line-height: 1;
    cursor: pointer;
    color: var(--text-muted);
    padding: 0.25rem;
    border-radius: 6px;
}

.close-button:hover {
    color: var(--text-primary);
    background: var(--bg-hover);
}

.confirmation-content {
    padding: 0.5rem 0 0;
}

.confirmation-step {
    display: flex;
    flex-direction: column;
    gap: 1rem;
}

.confirmation-description {
    text-align: center;
    margin: 0;
    font-size: 0.95rem;
    color: var(--text-secondary);
}

.confirmation-methods {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 0.75rem;
}

.method-option {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 0.6rem;
    padding: 0.85rem;
    border: 1px solid var(--border-strong);
    border-radius: var(--radius-sm);
    background: var(--bg-surface-2);
    cursor: pointer;
    transition: all 0.18s ease;
}

.method-option:hover {
    border-color: var(--accent);
    background: var(--accent-soft);
}

.method-label {
    display: flex;
    align-items: center;
    gap: 0.45rem;
    font-size: 0.95rem;
    font-weight: 500;
    color: var(--text-primary);
}

.method-label i {
    font-size: 1rem;
    color: var(--accent);
}

.code-input-container {
    margin: 0.5rem 0;
}

.code-input {
    width: 100%;
    padding: 0.8rem;
    font-size: 1.2rem;
    font-weight: 600;
    text-align: center;
    letter-spacing: 6px;
    border: 1px solid var(--border-strong);
    border-radius: var(--radius-sm);
    background: var(--bg-input);
    color: var(--text-primary);
}

.confirmation-actions {
    display: flex;
    gap: 0.75rem;
    justify-content: flex-end;
    margin-top: 0.5rem;
}

.action-button {
    padding: 0.65rem 1.15rem;
    border: none;
    border-radius: var(--radius-sm);
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 0.45rem;
    font-weight: 500;
    font-size: 0.9rem;
    transition: all 0.18s ease;
}

.action-button.confirm {
    background: var(--success);
    color: #ffffff;
}

.action-button.confirm:hover:not(:disabled) {
    filter: brightness(0.92);
}

.action-button.confirm:disabled {
    opacity: 0.55;
    cursor: not-allowed;
}

.action-button.cancel {
    background: var(--bg-surface-2);
    color: var(--text-secondary);
    border: 1px solid var(--border-strong);
}

.action-button.cancel:hover {
    background: var(--bg-hover);
    color: var(--text-primary);
}

.error {
    color: var(--danger-text);
    padding: 0.7rem 0.85rem;
    margin-top: 0.75rem;
    border-radius: var(--radius-sm);
    background: var(--danger-soft);
    font-size: 0.88rem;
}

.confirmation-title {
    flex: 1;
}

.confirmation-title h3 {
    margin: 0;
    font-size: 1.15rem;
    color: var(--text-primary);
}

.confirmation-title h4 {
    margin: 0.3rem 0 0.15rem;
    font-size: 0.96rem;
    color: var(--text-secondary);
    font-weight: 500;
}

.booking-datetime {
    margin: 0;
    font-size: 0.84rem;
    color: var(--text-muted);
}

@media (max-width: 600px) {
    .confirmation-methods {
        grid-template-columns: 1fr;
    }

    .confirmation-actions {
        flex-direction: column;
    }

    .confirmation-actions .action-button {
        width: 100%;
    }
}
</style> 