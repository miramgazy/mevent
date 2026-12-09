<template>
    <div class="phone-number-wrapper">
        <div class="phone-display" @click.stop="showMenu">
            <slot>
                <i class="fas fa-phone"></i>
                {{ phoneNumber }}
            </slot>
        </div>
        <div v-if="isMenuVisible" class="phone-menu" @click.stop>
            <a :href="'tel:' + phoneNumber" class="phone-action">
                <i class="fas fa-phone"></i> Позвонить
            </a>
            <a :href="'https://wa.me/' + formatWhatsAppNumber(phoneNumber)" target="_blank" class="phone-action">
                <i class="fab fa-whatsapp"></i> WhatsApp
            </a>
            <button @click="copyPhoneNumber" class="phone-action">
                <i class="fas fa-copy"></i> Копировать
            </button>
        </div>
    </div>
</template>

<script>
export default {
    name: 'PhoneActions',
    props: {
        phoneNumber: {
            type: String,
            required: true
        }
    },
    data() {
        return {
            isMenuVisible: false
        }
    },
    mounted() {
        // Добавляем обработчик клика вне компонента для закрытия меню
        document.addEventListener('click', this.handleClickOutside)
    },
    beforeUnmount() {
        // Удаляем обработчик при уничтожении компонента
        document.removeEventListener('click', this.handleClickOutside)
    },
    methods: {
        showMenu() {
            this.isMenuVisible = !this.isMenuVisible
        },
        handleClickOutside(event) {
            if (!event.target.closest('.phone-number-wrapper')) {
                this.isMenuVisible = false
            }
        },
        formatWhatsAppNumber(phoneNumber) {
            // Удаляем все нецифровые символы и добавляем код страны, если его нет
            const cleaned = phoneNumber.replace(/\D/g, '')
            return cleaned.startsWith('7') ? cleaned : `7${cleaned}`
        },
        async copyPhoneNumber() {
            try {
                // Сначала пробуем использовать современный Clipboard API
                if (navigator.clipboard && window.isSecureContext) {
                    await navigator.clipboard.writeText(this.phoneNumber)
                } else {
                    // Fallback для случаев, когда Clipboard API недоступен
                    const textArea = document.createElement('textarea')
                    textArea.value = this.phoneNumber
                    textArea.style.position = 'fixed'
                    textArea.style.left = '-999999px'
                    textArea.style.top = '-999999px'
                    document.body.appendChild(textArea)
                    textArea.focus()
                    textArea.select()
                    
                    try {
                        document.execCommand('copy')
                        textArea.remove()
                    } catch (err) {
                        console.error('Fallback: Не удалось скопировать номер', err)
                        textArea.remove()
                        throw new Error('Не удалось скопировать номер')
                    }
                }
                
                this.$emit('copied', this.phoneNumber)
                this.isMenuVisible = false
            } catch (err) {
                console.error('Failed to copy phone number:', err)
                this.$emit('error', 'Не удалось скопировать номер телефона')
            }
        }
    }
}
</script>

<style scoped>
.phone-number-wrapper {
    position: relative;
    display: inline-block;
}

.phone-display {
    cursor: pointer;
    display: flex;
    align-items: center;
    gap: 8px;
}

.phone-menu {
    position: absolute;
    top: 100%;
    left: 0;
    background: var(--bg-elevated);
    border: 1px solid var(--border-strong);
    border-radius: var(--radius-sm);
    box-shadow: var(--shadow-lg);
    padding: 6px 0;
    z-index: 1000;
    min-width: 165px;
    margin-top: 5px;
}

.phone-action {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 8px 16px;
    color: var(--text-primary);
    text-decoration: none;
    font-size: 14px;
    transition: background-color 0.2s;
    border: none;
    background: none;
    width: 100%;
    text-align: left;
    cursor: pointer;
}

.phone-action:hover {
    background-color: var(--bg-hover);
}

.phone-action i {
    width: 20px;
    text-align: center;
    font-size: 16px;
}

.phone-action i.fa-whatsapp {
    color: #25D366;
}
</style> 