# Mevent

Система бронирования банкетных залов (Django REST Framework + Vue 3 + PostgreSQL + Redis + Celery + Nginx).

## Структура проекта

```text
mevent/
├── backend/                   # Django 5 + DRF + Celery + Gunicorn
│   ├── accounts/              # Приложение пользователей, кафе, броней и Celery-задач
│   ├── mevent/                # Конфигурация проекта (settings, urls, celery, wsgi)
│   ├── Dockerfile
│   ├── entrypoint.sh
│   ├── manage.py
│   └── requirements.txt
├── front/                     # Vue 3 SPA + Nginx reverse proxy
│   ├── public/
│   ├── src/
│   ├── Dockerfile
│   ├── nginx.conf
│   └── package.json
├── docker-compose.yml         # Локальный запуск в Docker
├── coolify-docker-compose.yml # Продакшн-деплой через Coolify
├── .env.example               # Шаблон переменных окружения
└── .env                       # Локальные переменные (в .gitignore)
```

## Локальный запуск (Docker Compose)

1. Скопируйте шаблон переменных окружения (если `.env` ещё не создан) и при необходимости заполните SMTP / `SMS_WEBHOOK_URL`:
   ```bash
   cp .env.example .env
   ```
2. Соберите и запустите все контейнеры (`db`, `redis`, `backend`, `celery`, `frontend`):
   ```bash
   docker compose up -d --build
   ```
3. Создайте суперпользователя Django:
   ```bash
   docker compose exec backend python manage.py createsuperuser
   ```
4. Откройте приложение в браузере:
   - Фронтенд: `http://localhost:8080`
   - Django Admin: `http://localhost:8080/admin/`
   - Healthcheck API: `http://localhost:8080/api/health/`

## Деплой через Coolify

1. В Coolify создайте новый ресурс типа **Docker Compose** из репозитория `https://github.com/miramgazy/mevent.git`.
2. Укажите путь к файлу: `coolify-docker-compose.yml`.
3. Назначьте домен сервису `frontend` (порт `80` — SSL/HTTPS настроит прокси Coolify).
4. Заполните переменные окружения в Coolify (см. `.env.example`):
   - `SECRET_KEY` (сгенерируйте случайный ключ)
   - `POSTGRES_PASSWORD` (надёжный пароль БД)
   - `ALLOWED_HOSTS=mevent.kz,www.mevent.kz,backend`
   - `CORS_ALLOWED_ORIGINS=https://mevent.kz,https://www.mevent.kz`
   - `CSRF_TRUSTED_ORIGINS=https://mevent.kz,https://www.mevent.kz`
   - `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`, `SMS_WEBHOOK_URL`
5. Запустите деплой — миграции и `collectstatic` выполнятся автоматически при старте контейнера `backend`.
