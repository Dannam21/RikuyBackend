# Imagen del backend de Rikuy para Cloud Run
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /srv

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app ./app

# Sin root dentro del contenedor
RUN useradd --create-home --uid 10001 rikuy
USER rikuy

# Cloud Run indica el puerto en $PORT; la configuración se pasa como variables de entorno del servicio
ENV API_HOST=0.0.0.0
CMD ["sh", "-c", "API_PORT=${PORT:-8080} exec python -m app"]
