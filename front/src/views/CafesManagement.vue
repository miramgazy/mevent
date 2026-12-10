<template>
    <div class="cafes-management">
        <div class="header">
            <h1>Управление кафе</h1>
            <button class="add-button" @click="openForm">
                <i class="fas fa-plus"></i>
            </button>
        </div>

        <!-- Модальное окно для создания/редактирования -->
        <div v-if="showForm" class="modal">
            <div class="modal-content">
                <div class="modal-header">
                    <h2>{{ editingCafe ? 'Редактировать кафе' : 'Добавить кафе' }}</h2>
                    <button class="close-button" @click="closeForm">
                        <i class="fas fa-times"></i>
                    </button>
                </div>
                <form @submit.prevent="saveCafe" class="form">
                    <div class="form-group">
                        <label for="name">Название кафе</label>
                        <input
                            type="text"
                            id="name"
                            v-model="formData.name"
                            required
                            placeholder="Введите название кафе"
                        >
                    </div>
                    <div class="form-group">
                        <label for="address">Адрес</label>
                        <input
                            type="text"
                            id="address"
                            v-model="formData.address"
                            required
                            placeholder="Введите адрес кафе"
                        >
                    </div>
                    <div class="form-group">
                        <label for="phone">Телефон</label>
                        <input
                            type="tel"
                            id="phone"
                            v-model="formData.phone_number"
                            placeholder="Введите номер телефона"
                            required
                        >
                    </div>
                    <div class="form-group">
                        <label for="instagram">Instagram аккаунт</label>
                        <input
                            type="text"
                            id="instagram"
                            v-model="formData.instagram_account"
                            placeholder="Введите Instagram аккаунт (без @)"
                        >
                    </div>
                    <div class="form-group">
                        <label class="checkbox-label">
                            <input
                                type="checkbox"
                                v-model="formData.public_calendar"
                            >
                            Публичный календарь
                        </label>
                    </div>
                    <div v-if="formData.public_calendar" class="form-group">
                        <label for="logo">Ссылка на логотип</label>
                        <input
                            type="url"
                            id="logo"
                            v-model="formData.logo_link"
                            placeholder="Введите URL логотипа"
                        >
                    </div>
                    <div v-if="formData.public_calendar && formData.name" class="preview-section">
                        <label>Предпросмотр публичного календаря:</label>
                        <div class="preview-url">
                            <span>{{ getPublicUrl(formData.name) }}</span>
                            <button 
                                type="button" 
                                class="preview-button"
                                @click="previewCalendar"
                                v-if="editingCafe"
                            >
                                <i class="fas fa-external-link-alt"></i>
                                Предпросмотр
                            </button>
                        </div>
                        <p class="preview-note">
                            <i class="fas fa-info-circle"></i>
                            Ссылка станет активной после сохранения
                        </p>
                    </div>
                    <IikoConfigSection
                        v-if="iikoModuleAvailable"
                        :cafe-id="editingCafe ? editingCafe.id : null"
                        v-model="iikoForm"
                        @config-saved="fetchCafes"
                    />
                    <div class="error-message" v-if="error">{{ error }}</div>
                    <div class="form-actions">
                        <button type="button" class="cancel-button" @click="closeForm">Отмена</button>
                        <button type="submit" class="save-button" :disabled="loading">
                            <span v-if="!loading">{{ editingCafe ? 'Сохранить' : 'Добавить' }}</span>
                            <i v-else class="fas fa-spinner fa-spin"></i>
                        </button>
                    </div>
                </form>
            </div>
        </div>

        <!-- Список кафе -->
        <div class="cafes-grid">
            <div v-for="cafe in cafes" :key="cafe.id" class="cafe-card">
                <div class="cafe-info">
                    <div class="cafe-title-row">
                        <h3>{{ cafe.name }}</h3>
                        <span v-if="cafe.iiko_enabled" class="iiko-card-badge">
                            <i class="fas fa-plug"></i> iikoCloud
                        </span>
                    </div>
                    <p class="cafe-id">ID: {{ cafe.organization_id }}</p>
                    <p class="cafe-address">{{ cafe.address }}</p>
                    <p class="cafe-phone" v-if="cafe.phone_number">
                        <i class="fas fa-phone"></i> {{ cafe.phone_number }}
                    </p>
                    <div v-if="cafe.public_calendar" class="public-calendar-info">
                        <p class="public-url">
                            Публичный календарь: 
                            <a :href="cafe.public_url" target="_blank">
                                {{ cafe.public_url }}
                                <i class="fas fa-external-link-alt"></i>
                            </a>
                        </p>
                        <p v-if="cafe.instagram_account" class="instagram-link">
                            <i class="fab fa-instagram"></i>
                            <a :href="'https://instagram.com/' + cafe.instagram_account" target="_blank">
                                @{{ cafe.instagram_account }}
                            </a>
                        </p>
                    </div>
                </div>
                <div class="cafe-actions">
                    <router-link
                        :to="`/cafes/${cafe.id}/settings`"
                        class="settings-button"
                        title="Настройки залов и iiko"
                    >
                        <i class="fas fa-cog"></i>
                    </router-link>
                    <button class="edit-button" @click="editCafe(cafe)" title="Редактировать">
                        <i class="fas fa-edit"></i>
                    </button>
                    <button class="delete-button" @click="confirmDelete(cafe)" title="Удалить">
                        <i class="fas fa-trash"></i>
                    </button>
                </div>
            </div>
        </div>

        <!-- Модальное окно подтверждения удаления -->
        <div v-if="showDeleteConfirm" class="modal">
            <div class="modal-content delete-confirm">
                <h3>Подтверждение удаления</h3>
                <p>Вы уверены, что хотите удалить кафе "{{ cafeToDelete?.name }}"?</p>
                <div class="form-actions">
                    <button class="cancel-button" @click="showDeleteConfirm = false">Отмена</button>
                    <button class="delete-button" @click="deleteCafe" :disabled="loading">
                        <span v-if="!loading">Удалить</span>
                        <i v-else class="fas fa-spinner fa-spin"></i>
                    </button>
                </div>
            </div>
        </div>
    </div>
</template>

<script>
import { ref, onMounted } from 'vue'
import axios from '../plugins/axios'
import { useRouter } from 'vue-router'
import IikoConfigSection from '../modules/iiko/IikoConfigSection.vue'
import { iikoApi } from '../modules/iiko/iikoApi'

const defaultIikoForm = () => ({
    is_enabled: false,
    api_base_url: 'https://api-ru.iiko.services/api/1',
    api_login: '',
    app_id: '',
    client_secret: '',
    iiko_organization_id: '',
    iiko_organization_name: '',
    terminal_group_id: '',
    terminal_group_ids: [],
    restaurant_section_ids: [],
    import_mode: 'banquets_only',
    import_dishes: true,
    import_prepayments: true,
    allow_edit_imported: false,
})

export default {
    name: 'CafesManagement',
    components: {
        IikoConfigSection,
    },
    setup() {
        const router = useRouter()
        const cafes = ref([])
        const showForm = ref(false)
        const showDeleteConfirm = ref(false)
        const loading = ref(false)
        const error = ref('')
        const editingCafe = ref(null)
        const cafeToDelete = ref(null)
        const iikoModuleAvailable = ref(false)
        const iikoForm = ref(defaultIikoForm())
        const formData = ref({
            name: '',
            address: '',
            public_calendar: false,
            instagram_account: '',
            logo_link: '',
            phone_number: ''
        })

        const getPublicUrl = (name) => {
            if (!name) return ''
            // Транслитерация кириллицы в латиницу
            const transliterate = (text) => {
                const ru = 'а б в г д е ё ж з и й к л м н о п р с т у ф х ц ч ш щ ъ ы ь э ю я'.split(' ')
                const en = 'a b v g d e e zh z i y k l m n o p r s t u f h ts ch sh sch - y - e yu ya'.split(' ')
                text = text.toLowerCase()
                let result = ''
                for (let i = 0; i < text.length; i++) {
                    const ruIndex = ru.indexOf(text[i])
                    result += ruIndex >= 0 ? en[ruIndex] : text[i]
                }
                return result
            }
            
            // Создаем slug из названия кафе
            const slug = transliterate(name)
                .replace(/[^a-z0-9]+/g, '-')
                .replace(/^-+|-+$/g, '')
                .toLowerCase()
            
            return `${window.location.origin}/calendar/${slug}`
        }

        const previewCalendar = () => {
            if (editingCafe.value && editingCafe.value.public_url) {
                window.open(editingCafe.value.public_url, '_blank')
            }
        }

        const fetchCafes = async () => {
            try {
                loading.value = true
                error.value = ''
                console.log('Отправка запроса на получение кафе...')
                const response = await axios.get('/api/cafes/', {
                    headers: { Authorization: `Bearer ${localStorage.getItem('access')}` }
                })
                console.log('Получен ответ:', response.data)
                cafes.value = response.data
            } catch (err) {
                console.error('Ошибка при загрузке кафе:', err)
                console.error('Детали ошибки:', {
                    status: err.response?.status,
                    data: err.response?.data,
                    headers: err.response?.headers
                })
                if (err.response?.status === 403) {
                    error.value = 'У вас нет доступа к управлению кафе'
                } else {
                    error.value = 'Не удалось загрузить список кафе'
                }
            } finally {
                loading.value = false
            }
        }

        const openForm = () => {
            editingCafe.value = null
            iikoForm.value = defaultIikoForm()
            formData.value = {
                name: '',
                address: '',
                public_calendar: false,
                instagram_account: '',
                logo_link: '',
                phone_number: ''
            }
            showForm.value = true
        }

        const closeForm = () => {
            showForm.value = false
            error.value = ''
            iikoForm.value = defaultIikoForm()
            formData.value = {
                name: '',
                address: '',
                public_calendar: false,
                instagram_account: '',
                logo_link: '',
                phone_number: ''
            }
        }

        const editCafe = (cafe) => {
            editingCafe.value = cafe
            formData.value = {
                name: cafe.name,
                address: cafe.address,
                public_calendar: cafe.public_calendar || false,
                instagram_account: cafe.instagram_account || '',
                logo_link: cafe.logo_link || '',
                phone_number: cafe.phone_number || ''
            }
            showForm.value = true
        }

        const saveCafe = async () => {
            try {
                loading.value = true
                error.value = ''

                let savedCafeId = null
                if (editingCafe.value) {
                    const res = await axios.put(
                        `/api/cafes/${editingCafe.value.id}/`,
                        formData.value,
                        {
                            headers: { Authorization: `Bearer ${localStorage.getItem('access')}` }
                        }
                    )
                    savedCafeId = res.data?.id || editingCafe.value.id
                } else {
                    const res = await axios.post(
                        '/api/cafes/',
                        formData.value,
                        {
                            headers: { Authorization: `Bearer ${localStorage.getItem('access')}` }
                        }
                    )
                    savedCafeId = res.data?.id
                }

                if (iikoModuleAvailable.value && savedCafeId && (editingCafe.value || iikoForm.value.is_enabled)) {
                    await iikoApi.saveConfig(savedCafeId, iikoForm.value)
                }

                await fetchCafes()
                closeForm()
            } catch (err) {
                console.error('Ошибка при сохранении кафе:', err)
                if (err.response?.status === 403) {
                    error.value = 'У вас нет прав для создания/редактирования кафе'
                } else {
                    error.value = err.response?.data?.error || 'Не удалось сохранить кафе'
                }
            } finally {
                loading.value = false
            }
        }

        const confirmDelete = (cafe) => {
            cafeToDelete.value = cafe
            showDeleteConfirm.value = true
        }

        const deleteCafe = async () => {
            try {
                loading.value = true
                error.value = ''

                await axios.delete(
                    `/api/cafes/${cafeToDelete.value.id}/`,
                    {
                        headers: { Authorization: `Bearer ${localStorage.getItem('access')}` }
                    }
                )

                await fetchCafes()
                showDeleteConfirm.value = false
                cafeToDelete.value = null
            } catch (err) {
                console.error('Ошибка при удалении кафе:', err)
                if (err.response?.status === 403) {
                    error.value = 'У вас нет прав для удаления кафе'
                } else {
                    error.value = err.response?.data?.error || 'Не удалось удалить кафе'
                }
            } finally {
                loading.value = false
            }
        }

        onMounted(async () => {
            await fetchCafes()
            iikoModuleAvailable.value = await iikoApi.getModuleStatus()
        })

        return {
            cafes,
            showForm,
            showDeleteConfirm,
            loading,
            error,
            editingCafe,
            cafeToDelete,
            formData,
            iikoModuleAvailable,
            iikoForm,
            fetchCafes,
            openForm,
            closeForm,
            editCafe,
            saveCafe,
            confirmDelete,
            deleteCafe,
            getPublicUrl,
            previewCalendar
        }
    }
}
</script>

<style scoped>
.cafes-management {
    padding: 1rem;
}

.header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 2rem;
}

.header h1 {
    margin: 0;
    color: #2c3e50;
}

.add-button {
    background: #2c3e50;
    color: white;
    border: none;
    padding: 0.8rem 1.2rem;
    border-radius: 4px;
    cursor: pointer;
    display: flex;
    align-items: center;
    gap: 0.5rem;
    font-size: 1rem;
    transition: background-color 0.2s;
}

.add-button:hover {
    background: #34495e;
}

.cafes-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
    gap: 1.5rem;
}

.cafe-card {
    background: white;
    border-radius: 8px;
    padding: 1.5rem;
    box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
}

.cafe-info {
    flex: 1;
}

.cafe-info h3 {
    margin: 0 0 0.5rem 0;
    color: #2c3e50;
}

.cafe-title-row {
    display: flex;
    align-items: center;
    gap: 0.6rem;
    flex-wrap: wrap;
}

.iiko-card-badge {
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
    font-size: 0.74rem;
    font-weight: 600;
    padding: 0.2rem 0.55rem;
    border-radius: 999px;
    background: #dcfce7;
    color: #166534;
    margin-bottom: 0.45rem;
}

.cafe-id {
    color: #7f8c8d;
    font-size: 0.9rem;
    margin: 0 0 0.5rem 0;
}

.cafe-address {
    color: #34495e;
    margin: 0;
}

.cafe-phone {
    color: #3498db;
    margin: 0.5rem 0 0 0;
    font-size: 0.9rem;
    display: flex;
    align-items: center;
    gap: 0.5rem;
}

.public-calendar-info {
    margin-top: 1rem;
    padding-top: 1rem;
    border-top: 1px solid #eee;
}

.public-url {
    margin: 0 0 0.5rem 0;
    font-size: 0.9rem;
}

.public-url a {
    color: #3498db;
    text-decoration: none;
}

.public-url a:hover {
    text-decoration: underline;
}

.instagram-link {
    margin: 0;
    font-size: 0.9rem;
}

.instagram-link a {
    color: #e1306c;
    text-decoration: none;
}

.instagram-link a:hover {
    text-decoration: underline;
}

.cafe-actions {
    display: flex;
    gap: 0.5rem;
}

.settings-button,
.edit-button,
.delete-button {
    background: none;
    border: none;
    padding: 0.5rem;
    cursor: pointer;
    border-radius: 4px;
    transition: background-color 0.2s;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    text-decoration: none;
}

.settings-button {
    color: var(--accent, #4f46e5);
}

.settings-button:hover {
    background: var(--accent-soft, rgba(79, 70, 229, 0.12));
}

.edit-button {
    color: #3498db;
}

.delete-button {
    color: #e74c3c;
}

.edit-button:hover {
    background: rgba(52, 152, 219, 0.1);
}

.delete-button:hover {
    background: rgba(231, 76, 60, 0.1);
}

.modal {
    position: fixed;
    top: 0;
    left: 0;
    right: 0;
    bottom: 0;
    background: rgba(0, 0, 0, 0.5);
    display: flex;
    align-items: center;
    justify-content: center;
    z-index: 1000;
}

.modal-content {
    background: white;
    border-radius: 8px;
    padding: 2rem;
    width: 100%;
    max-width: 620px;
    max-height: 90vh;
    overflow-y: auto;
    position: relative;
}

.modal-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 1.5rem;
}

.modal-header h2 {
    margin: 0;
    color: #2c3e50;
}

.close-button {
    background: none;
    border: none;
    font-size: 1.2rem;
    cursor: pointer;
    color: #7f8c8d;
    padding: 0.5rem;
}

.form {
    display: flex;
    flex-direction: column;
    gap: 1.5rem;
}

.form-group {
    display: flex;
    flex-direction: column;
    gap: 0.5rem;
}

.form-group label {
    color: #2c3e50;
    font-weight: 500;
}

.form-group input {
    padding: 0.8rem;
    border: 1px solid #ddd;
    border-radius: 4px;
    font-size: 1rem;
}

.form-group input:focus {
    outline: none;
    border-color: #2c3e50;
}

.checkbox-label {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    cursor: pointer;
}

.checkbox-label input[type="checkbox"] {
    width: 1.2rem;
    height: 1.2rem;
}

.form-actions {
    display: flex;
    justify-content: flex-end;
    gap: 1rem;
    margin-top: 1rem;
}

.cancel-button,
.save-button {
    padding: 0.8rem 1.5rem;
    border-radius: 4px;
    font-size: 1rem;
    cursor: pointer;
    transition: background-color 0.2s;
}

.cancel-button {
    background: none;
    border: 1px solid #ddd;
    color: #7f8c8d;
}

.save-button {
    background: #2c3e50;
    border: none;
    color: white;
}

.cancel-button:hover {
    background: #f5f5f5;
}

.save-button:hover {
    background: #34495e;
}

.save-button:disabled {
    background: #95a5a6;
    cursor: not-allowed;
}

.error-message {
    color: #e74c3c;
    text-align: center;
    font-size: 0.9rem;
}

.delete-confirm {
    max-width: 400px;
    text-align: center;
}

.delete-confirm h3 {
    color: #2c3e50;
    margin: 0 0 1rem 0;
}

.delete-confirm p {
    color: #7f8c8d;
    margin: 0 0 1.5rem 0;
}

.delete-confirm .delete-button {
    background: #e74c3c;
    color: white;
    border: none;
    padding: 0.8rem 1.5rem;
}

.delete-confirm .delete-button:hover {
    background: #c0392b;
}

.delete-confirm .delete-button:disabled {
    background: #95a5a6;
}

.preview-section {
    margin-top: 1.5rem;
    padding: 1rem;
    background: #f8f9fa;
    border-radius: 4px;
    border: 1px solid #e9ecef;
}

.preview-section label {
    display: block;
    margin-bottom: 0.5rem;
    color: #2c3e50;
    font-weight: 500;
}

.preview-url {
    display: flex;
    align-items: center;
    gap: 1rem;
    padding: 0.5rem;
    background: white;
    border: 1px solid #dee2e6;
    border-radius: 4px;
    word-break: break-all;
}

.preview-url span {
    flex: 1;
    font-family: monospace;
    font-size: 0.9rem;
    color: #3498db;
}

.preview-button {
    background: #3498db;
    color: white;
    border: none;
    padding: 0.5rem 1rem;
    border-radius: 4px;
    cursor: pointer;
    display: flex;
    align-items: center;
    gap: 0.5rem;
    font-size: 0.9rem;
    transition: background-color 0.2s;
}

.preview-button:hover {
    background: #2980b9;
}

.preview-note {
    margin: 0.5rem 0 0;
    font-size: 0.8rem;
    color: #6c757d;
    display: flex;
    align-items: center;
    gap: 0.5rem;
}

.preview-note i {
    color: #17a2b8;
}

@media (max-width: 768px) {
    .cafes-management {
        padding: 1rem;
    }

    .modal-content {
        margin: 1rem;
        padding: 1rem;
    }

    .cafe-card {
        flex-direction: column;
    }

    .cafe-actions {
        margin-top: 1rem;
        justify-content: flex-end;
    }

    .preview-url {
        flex-direction: column;
        align-items: stretch;
    }

    .preview-button {
        justify-content: center;
    }
}
</style> 