<template>
    <div v-if="show" class="modal-overlay">
        <div class="modal-content">
            <div class="modal-header">
                <h3>Подтверждение отмены</h3>
                <button @click="closeModal" class="close-button">&times;</button>
            </div>
            <div class="confirmation-content">
                <p>Вы уверены, что хотите отменить эту заявку?</p>
                <p class="warning-text">Это действие нельзя будет отменить.</p>
                <div class="comment-section">
                    <label for="cancelComment" class="comment-label">Причина отмены (обязательно):</label>
                    <textarea 
                        id="cancelComment"
                        v-model="comment"
                        class="cancel-comment-input"
                        placeholder="Укажите причину отмены бронирования..."
                        rows="3"
                    ></textarea>
                    <span v-if="showError" class="comment-error">
                        Пожалуйста, укажите причину отмены
                    </span>
                </div>
                <div class="confirmation-actions">
                    <button 
                        @click="handleConfirm" 
                        class="modal-button confirm"
                        :disabled="!comment.trim()"
                    >
                        <i class="fas fa-ban"></i> Отменить заявку
                    </button>
                    <button @click="closeModal" class="modal-button cancel">
                        <i class="fas fa-times"></i> Закрыть
                    </button>
                </div>
            </div>
        </div>
    </div>
</template>

<script>
import axios from '../plugins/axios'

export default {
    name: 'BookingCancellation',
    props: {
        show: {
            type: Boolean,
            required: true
        },
        bookingId: {
            type: Number,
            required: true
        }
    },
    data() {
        return {
            comment: '',
            showError: false
        }
    },
    methods: {
        closeModal() {
            this.comment = ''
            this.showError = false
            this.$emit('close')
        },
        async handleConfirm() {
            if (!this.comment.trim()) {
                this.showError = true
                return
            }

            try {
                const token = localStorage.getItem("access")
                await axios.patch(
                    `/api/update/${this.bookingId}/`,
                    {
                        event_status: 'cancelled',
                        client_comment: this.comment.trim(),
                        modified_at: new Date().toISOString()
                    },
                    { headers: { Authorization: `Bearer ${token}` } }
                )
                
                this.$emit('booking-cancelled', {
                    id: this.bookingId,
                    client_comment: this.comment.trim(),
                    modified_at: new Date().toISOString()
                })
                this.closeModal()
            } catch (error) {
                console.error('Ошибка при отмене брони:', error)
                this.$emit('error', error.response?.data?.error || 'Ошибка при отмене брони')
            }
        }
    },
    watch: {
        show(newVal) {
            if (newVal) {
                this.comment = ''
                this.showError = false
            }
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
    width: 100%;
    max-width: 440px;
    position: relative;
    padding: 0;
    box-shadow: var(--shadow-lg);
    overflow: hidden;
}

.modal-header {
    padding: 1rem 1.25rem;
    border-bottom: 1px solid var(--border-color);
    display: flex;
    justify-content: space-between;
    align-items: center;
}

.modal-header h3 {
    margin: 0;
    font-size: 1.15rem;
    color: var(--text-primary);
}

.close-button {
    background: transparent;
    border: none;
    font-size: 1.5rem;
    cursor: pointer;
    color: var(--text-muted);
    padding: 0.2rem 0.4rem;
    line-height: 1;
    border-radius: 6px;
}

.close-button:hover {
    color: var(--text-primary);
    background: var(--bg-hover);
}

.confirmation-content {
    padding: 1.25rem;
}

.confirmation-content p {
    margin: 0 0 0.65rem;
    text-align: center;
    color: var(--text-primary);
    font-size: 0.96rem;
}

.warning-text {
    color: var(--danger-text) !important;
    background: var(--danger-soft);
    padding: 0.5rem 0.75rem;
    border-radius: var(--radius-sm);
    font-size: 0.86rem !important;
    margin-bottom: 1rem !important;
}

.comment-section {
    margin: 1rem 0;
}

.comment-label {
    display: block;
    margin-bottom: 0.45rem;
    color: var(--text-secondary);
    font-size: 0.88rem;
    font-weight: 500;
}

.cancel-comment-input {
    width: 100%;
    padding: 0.7rem 0.85rem;
    border: 1px solid var(--border-strong);
    border-radius: var(--radius-sm);
    background: var(--bg-input);
    color: var(--text-primary);
    font-size: 0.92rem;
    resize: vertical;
    min-height: 85px;
}

.comment-error {
    display: block;
    color: var(--danger);
    font-size: 0.82rem;
    margin-top: 0.35rem;
}

.confirmation-actions {
    display: flex;
    justify-content: flex-end;
    gap: 0.65rem;
    margin-top: 1.25rem;
}

.modal-button {
    padding: 0.62rem 1.1rem;
    border: none;
    border-radius: var(--radius-sm);
    font-size: 0.88rem;
    font-weight: 500;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 0.45rem;
    transition: all 0.18s ease;
}

.modal-button.confirm {
    background: var(--danger);
    color: #ffffff;
}

.modal-button.confirm:hover:not(:disabled) {
    filter: brightness(0.92);
}

.modal-button.cancel {
    background: var(--bg-surface-2);
    color: var(--text-secondary);
    border: 1px solid var(--border-strong);
}

.modal-button.cancel:hover {
    background: var(--bg-hover);
    color: var(--text-primary);
}

.modal-button:disabled {
    opacity: 0.5;
    cursor: not-allowed;
}

@media (max-width: 600px) {
    .confirmation-actions {
        flex-direction: column;
    }

    .modal-button {
        width: 100%;
    }
}
</style> 