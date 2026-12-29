#!/bin/sh
# Runs every time the web container starts, before the web server.
set -e  # Stop at the first error.

if [ "$RUN_MIGRATIONS" = "true" ]; then
    echo "Applying database migrations..."
    python manage.py migrate --noinput
fi

# Hand over to the actual command (runserver or gunicorn).
exec "$@"
