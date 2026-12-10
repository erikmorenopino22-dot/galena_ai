#!/usr/bin/env bash
# Conecta Galena con Instagram en Ubuntu/Linux/macOS. Uso: ./conectar_instagram.sh
# Opciones:  --dependencias   instala las librerías del sistema que necesita el navegador (pide sudo)
#            --desconectar    borra la sesión de Instagram guardada
#            --exportar ARCHIVO / --importar ARCHIVO   llevar la sesión a otro equipo
cd "$(dirname "$0")" || exit 1

if [ ! -x .venv/bin/python ]; then
  echo "Abre Galena al menos una vez (./iniciar.sh) antes de conectar Instagram."
  exit 1
fi

if [ "$1" = "--dependencias" ]; then
  .venv/bin/python -m pip install --disable-pip-version-check -q playwright pillow || exit 1
  # install-deps necesita permisos de administrador; se le pasa la ruta del Python de Galena
  exec sudo .venv/bin/python -m playwright install-deps chromium
fi

# Sin opciones, hace falta una ventana de escritorio para iniciar sesión a mano.
if [ $# -eq 0 ] && [ -z "$DISPLAY" ] && [ -z "$WAYLAND_DISPLAY" ]; then
  echo "Este equipo no tiene pantalla (¿estás conectado por SSH?). Para iniciar sesión en Instagram"
  echo "hace falta abrir una ventana. Hazlo en un ordenador con escritorio:"
  echo "  1. Conecta Instagram allí (Conectar Instagram.bat en Windows, o ./conectar_instagram.sh)."
  echo "  2. Guarda la sesión:   ./conectar_instagram.sh --exportar instagram_sesion.json"
  echo "  3. Cópiala aquí (scp) y cárgala:   ./conectar_instagram.sh --importar instagram_sesion.json"
  exit 1
fi

.venv/bin/python -m scripts.conectar_instagram "$@"
estado=$?
if [ $estado -ne 0 ] && [ $# -eq 0 ]; then
  echo
  echo "Si el navegador no se ha podido abrir por faltar librerías del sistema, ejecuta:"
  echo "  ./conectar_instagram.sh --dependencias"
  echo "y vuelve a probar."
fi
exit $estado
