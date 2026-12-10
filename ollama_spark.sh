#!/bin/sh
# Pone Ollama en ESTE equipo (la Spark) para que Galena lo use desde otro ordenador:
#   http://10.3.5.230:4507
# Ejecútalo en la Spark:   sh ollama_spark.sh            (usa gemma4:26b)
#                          sh ollama_spark.sh gemma4:12b (otro modelo)
# Es seguro repetirlo: si ya existe el contenedor «galena-ollama», lo conserva y solo comprueba.
# No toca otros contenedores ni Galena. Solo crea el contenedor «galena-ollama» y el volumen «galena_ollama».
set -e
PUERTO=4507
MODELO="${1:-gemma4:26b}"
NOMBRE=galena-ollama

command -v docker >/dev/null 2>&1 || { echo "Falta Docker en este equipo."; exit 1; }

if ss -ltn 2>/dev/null | grep -q ":$PUERTO " && ! docker ps --format '{{.Names}}' | grep -qx "$NOMBRE"; then
  echo "El puerto $PUERTO ya lo usa otro programa. No hago nada. Mira quién: ss -ltnp | grep $PUERTO"
  exit 1
fi

if docker ps -a --format '{{.Names}}' | grep -qx "$NOMBRE"; then
  echo "Ya existe el contenedor $NOMBRE: lo dejo como está."
  docker start "$NOMBRE" >/dev/null 2>&1 || true
else
  # Ollama escucha dentro en 11434; fuera, en el 4507. OLLAMA_NUM_PARALLEL=4 para las valoraciones en paralelo.
  docker run -d --name "$NOMBRE" --restart unless-stopped --gpus all \
    -p $PUERTO:11434 -v galena_ollama:/root/.ollama \
    -e OLLAMA_NUM_PARALLEL=4 -e OLLAMA_KEEP_ALIVE=30m -e OLLAMA_HOST=0.0.0.0:11434 \
    ollama/ollama:latest >/dev/null
  echo "Contenedor $NOMBRE creado."
fi

echo "Esperando a Ollama…"
i=0; until curl -fsS --max-time 3 http://127.0.0.1:$PUERTO/api/version >/dev/null 2>&1; do
  i=$((i + 1)); [ $i -ge 30 ] && { echo "No arranca. Mira: docker logs $NOMBRE"; exit 1; }; sleep 2; done

echo "Descargando el modelo $MODELO (solo la primera vez; son varios GB)…"
docker exec "$NOMBRE" ollama pull "$MODELO"

echo
echo "Listo. Versión: $(curl -s http://127.0.0.1:$PUERTO/api/version)"
echo "Desde el ordenador de Galena, comprueba: curl http://10.3.5.230:$PUERTO/api/tags"
echo "En el .env de Galena:  OLLAMA_URL=http://10.3.5.230:$PUERTO   IA_MODELO_BASE=$MODELO"
echo
echo "OPCIONAL, para que SOLO el ordenador de Galena pueda usar la IA (cambia 10.3.5.X por su IP):"
echo "  sudo ufw allow from 10.3.5.X to any port $PUERTO proto tcp && sudo ufw deny $PUERTO/tcp"
echo "  (Docker se salta ufw con -p; si lo necesitas, filtra en la cadena DOCKER-USER o pídeme la regla exacta.)"
