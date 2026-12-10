#!/bin/sh
# Instala o actualiza Galena en un servidor con Docker (ver DESPLIEGUE_DOCKER.md).
#   ./desplegar.sh              instala o actualiza
#   ./desplegar.sh gemma4:26b   igual, eligiendo el modelo base de la IA (solo la primera vez)
#   Sin indicar modelo, si este servidor tiene una tarjeta NVIDIA, elige el que cabe en ella.
set -e
cd "$(dirname "$0")"

if ! docker compose version >/dev/null 2>&1; then
  echo "Falta Docker con «docker compose». Instálalo (o pide permiso para usarlo) y vuelve a ejecutar."
  exit 1
fi

# 1. Configuración (.env), solo la primera vez
if [ ! -f .env ]; then
  cp .env.example .env
  clave=$(head -c 48 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 48)
  sed -i "s/^SECRET_KEY=.*/SECRET_KEY=$clave/" .env
  modelo="$1"
  if [ -z "$modelo" ] && command -v nvidia-smi >/dev/null 2>&1; then
    mb=$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits 2>/dev/null | sort -n | tail -1)
    case "$mb" in ''|*[!0-9]*) mb=0 ;; esac
    if   [ "$mb" -ge 20000 ]; then modelo="gemma4:26b"
    elif [ "$mb" -ge 10000 ]; then modelo="gemma4:12b"; fi
  fi
  [ -n "$modelo" ] && sed -i "s/^IA_MODELO_BASE=.*/IA_MODELO_BASE=$modelo/" .env
  echo "Creado .env (modelo base: $(grep '^IA_MODELO_BASE=' .env | cut -d= -f2))."
fi
mkdir -p datos instagram_sesion

# 2. Datos traídos del ordenador anterior (carpeta «traslado»)
if [ -f traslado/galena.db ]; then
  if [ -f datos/galena.db ]; then
    echo "AVISO: ya hay una base de datos en datos/. No se sustituye por la de traslado/."
    echo "       Si quieres usar la de traslado/, para Galena (docker compose down), borra datos/galena.db y vuelve a ejecutar."
  else
    mv traslado/galena.db datos/galena.db
    echo "Base de datos del ordenador anterior colocada en datos/."
  fi
fi

# 3. Construir y arrancar
# ¿La IA está en este servidor o en otro equipo (OLLAMA_URL en .env)?
# COMPOSE_PROFILES=local en .env hace que "docker compose up -d" arranque también el contenedor de Ollama.
sed -i '/^COMPOSE_PROFILES=/d' .env
ia_url=$(grep '^OLLAMA_URL=' .env | cut -d= -f2-)
case "$ia_url" in
  ""|*localhost*|*127.0.0.1*|*://ollama:*)
    sed -i '/^OLLAMA_URL=/d' .env
    echo "COMPOSE_PROFILES=local" >> .env ;;
  *)
    echo "La IA se ejecuta en otro equipo: $ia_url"
    if ! curl -fsS --max-time 8 "$ia_url/api/tags" >/dev/null 2>&1; then
      echo "No llego a Ollama en $ia_url. Comprueba que ese equipo está encendido, que Ollama escucha en"
      echo "todas las interfaces (OLLAMA_HOST=0.0.0.0) y que el cortafuegos deja el puerto 11434."
      exit 1
    fi ;;
esac

docker compose up -d --build

# 4. IA propia (la primera vez descarga el modelo base: varios GB)
echo "Preparando la IA de Galena (la primera vez tarda: descarga el modelo)…"
i=0
until docker compose exec -T -u galena app python3 -m scripts.preparar_ia; do
  i=$((i + 1))
  [ $i -ge 10 ] && { echo "No se ha podido preparar la IA. Mira: docker compose logs ollama"; exit 1; }
  sleep 5
done

# 5. Sesión de Instagram traída del ordenador anterior
if [ -f traslado/instagram_sesion.json ]; then
  cp traslado/instagram_sesion.json datos/.instagram_sesion.json && chmod 644 datos/.instagram_sesion.json
  if docker compose exec -T -u galena app python3 -m scripts.conectar_instagram --importar /app/datos/.instagram_sesion.json; then
    rm -f traslado/instagram_sesion.json
  fi
  rm -f datos/.instagram_sesion.json
fi

# 6. Dirección para entrar
ip=$(hostname -I 2>/dev/null | awk '{print $1}')
puerto=$(grep '^PUERTO=' .env | cut -d= -f2); puerto=${puerto:-8000}
echo
echo "Galena está funcionando. Desde los ordenadores del centro: http://${ip:-IP-DEL-SERVIDOR}:$puerto"
codigo=$(docker compose logs app 2>/dev/null | grep -o 'código de configuración inicial [0-9]*' | tail -1 | awk '{print $NF}')
[ -n "$codigo" ] && echo "Primera vez: en esa dirección crea la cuenta del profesorado con el código $codigo"
exit 0
