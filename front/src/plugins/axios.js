import axios from 'axios';
//import axios from '../plugins/axios';

// Используем переменную окружения для базового URL (пустая строка = относительный путь через Nginx proxy)
const BASE_URL = import.meta.env.VITE_API_URL !== undefined ? import.meta.env.VITE_API_URL : '';

console.log('Using BASE_URL:', BASE_URL);

// Создаем экземпляр axios
const instance = axios.create({
    baseURL: BASE_URL,
    timeout: 30000,
    withCredentials: true,
    headers: {
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
});

// Перехватчик запросов
instance.interceptors.request.use(
    (config) => {
        // Ensure all requests go to /api/
        if (!config.url.startsWith('/api/')) {
            config.url = `/api${config.url}`;
        }
        
        console.log('Request URL:', config.url);
        console.log('Final request URL:', `${config.baseURL}${config.url}`);
        
        // Добавляем токен если есть
        const token = localStorage.getItem('access');
        if (token) {
            config.headers.Authorization = `Bearer ${token}`;
        }
        
        return config;
    },
    (error) => {
        console.error('Request config error:', error);
        return Promise.reject(error);
    }
);

// Перехватчик ответов
instance.interceptors.response.use(
    (response) => {
        console.log('Response success:', response.status);
        return response;
    },
    (error) => {
        console.error('Response error:', error.message);
        console.error('Failed URL:', error.config?.url);
        console.error('Error response:', error.response?.data);
        
        if (error.response?.status === 401) {
            localStorage.removeItem('access');
            localStorage.removeItem('refresh');
            localStorage.removeItem('username');
            localStorage.removeItem('role');
            window.location.href = '/login';
        }
        
        return Promise.reject(error);
    }
);

export default instance; 