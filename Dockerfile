# Recipe for the image that runs our Django site.
FROM python:3.13-slim

# Do not write .pyc files, and show log messages immediately.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install packages before copying the code: Docker then reuses this slow step
# until requirements.txt itself changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# A normal user, so the site does not run as the all-powerful "root" user.
RUN useradd --create-home --uid 1000 appuser

# The startup script. `sed` removes Windows line endings, which would break it.
COPY scripts/entrypoint.sh /entrypoint.sh
RUN sed -i 's/\r$//' /entrypoint.sh && chmod 755 /entrypoint.sh

COPY --chown=appuser:appuser . .
RUN chown appuser:appuser /app
USER appuser

# Gather CSS/JS for production. Settings need these variables to load, but no
# database is contacted, and the dummy values are not kept in the image.
RUN SECRET_KEY=build-only POSTGRES_DB=x POSTGRES_USER=x POSTGRES_PASSWORD=x \
    python manage.py collectstatic --noinput

EXPOSE 8000
ENTRYPOINT ["/entrypoint.sh"]

# Production server. docker-compose.yml replaces it with the development server.
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3"]
