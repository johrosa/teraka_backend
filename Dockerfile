FROM python:3.12-slim

# Variables d'environnement
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DJANGO_PORT=8050

# Installer les dépendances système
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    gdal-bin \
    libgdal-dev \
    postgresql-client \
    git \
    && rm -rf /var/lib/apt/lists/*

# Définir les variables GDAL
ENV GDAL_CONFIG=/usr/bin/gdal-config \
    CPLUS_INCLUDE_PATH=/usr/include/gdal \
    C_INCLUDE_PATH=/usr/include/gdal

# Créer le répertoire de travail
WORKDIR /app

# Copier les fichiers de dépendances
COPY requirements.txt .

# Installer les dépendances Python avec la même version de GDAL que libgdal
RUN pip install --upgrade pip setuptools wheel && \
    pip install -r requirements.txt "GDAL==$(gdal-config --version)" && \
    python -c "from osgeo import gdal; print('GDAL:', gdal.VersionInfo('--version'))"

# Copier le code de l'application
COPY . .

# Créer les répertoires pour les logs et media
RUN mkdir -p /app/logs /app/media /app/staticfiles

# Donner les permissions
RUN chmod +x run_servers.py run_servers.sh

# Collect static files
RUN python manage.py collectstatic --noinput || true

# Exposer le port Django
EXPOSE 8050

# Healthcheck
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl --fail --silent --show-error --max-time 5 "http://localhost:${DJANGO_PORT}/admin/" || exit 1

# Lancer l'application Django via Gunicorn
CMD ["sh", "-c", "exec gunicorn config.wsgi:application --bind=0.0.0.0:${DJANGO_PORT} --workers=${DJANGO_WORKERS:-4} --timeout=${DJANGO_TIMEOUT:-120}"]
