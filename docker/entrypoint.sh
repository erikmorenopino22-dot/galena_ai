#!/bin/sh
# Prepara las carpetas que vienen del servidor (datos e instagram_sesion) y
# ejecuta la orden con el usuario «galena», sin permisos de administrador.
set -e
mkdir -p /app/datos/copias /app/instagram_sesion
if [ "$(id -u)" = "0" ]; then
  chown -R galena:galena /app/datos /app/instagram_sesion
  exec setpriv --reuid=galena --regid=galena --init-groups "$@"
fi
exec "$@"
