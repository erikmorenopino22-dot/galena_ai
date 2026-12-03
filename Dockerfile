# Imagen de Galena para servidores con Docker (ver DESPLIEGUE_DOCKER.md).
# Parte de la imagen oficial de Playwright para Python (Ubuntu 24.04), que ya trae
# Chromium y sus dependencias: es el navegador con el que Galena lee Instagram.
# Si cambias la versión de la imagen, cambia también la de playwright abajo.
FROM mcr.microsoft.com/playwright/python:v1.57.0-noble
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TZ=Europe/Madrid

COPY requirements.txt .
RUN python3 -m pip install --no-cache-dir --break-system-packages -r requirements.txt "playwright==1.57.0" "pillow>=10"

COPY . .
RUN useradd --create-home galena \
 && chmod +x docker/entrypoint.sh \
 && chown -R galena:galena /app

EXPOSE 8000
# El arranque prepara las carpetas de datos y luego ejecuta Galena con el usuario «galena» (no root).
ENTRYPOINT ["docker/entrypoint.sh"]
CMD ["python3", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
