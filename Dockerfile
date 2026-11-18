FROM python:3.12-slim-bookworm

# Variables d'environnement
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Installer les dépendances système
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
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
RUN python manage.py collectstatic --noinput

# Exposer le port Django
EXPOSE 8050

# Healthcheck
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD python -c "import socket; s = socket.create_connection(('127.0.0.1', 8050), timeout=5); s.close()"

# Lancer l'application Django via Gunicorn
CMD ["gunicorn", "config.wsgi:application", "--bind=0.0.0.0:8050", "--workers=4", "--timeout=120"]
