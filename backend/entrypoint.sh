#!/bin/sh
set -e

if [ "${WAIT_FOR_DB:-true}" = "true" ]; then
    echo "Waiting for PostgreSQL at ${DB_HOST:-db}:${DB_PORT:-5432}..."
    python - <<'EOF'
import os
import socket
import time

host = os.getenv("DB_HOST", "db")
port = int(os.getenv("DB_PORT", "5432"))

for attempt in range(60):
    try:
        with socket.create_connection((host, port), timeout=2):
            print("PostgreSQL is ready!")
            break
    except OSError:
        time.sleep(1)
else:
    raise SystemExit("Timed out waiting for PostgreSQL")
EOF
fi

if [ "${RUN_MIGRATIONS:-false}" = "true" ]; then
    echo "Running Django migrations..."
    python manage.py migrate --noinput

    echo "Collecting static files..."
    python manage.py collectstatic --noinput
fi

exec "$@"
