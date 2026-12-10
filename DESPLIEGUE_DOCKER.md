# Instalar Galena en un servidor del centro con Docker

Galena funciona en dos contenedores:
- **app**: la aplicación y el navegador (Chromium) con el que lee Instagram;
- **ollama**: el motor de la IA propia.

El alumnado y el profesorado entran desde cualquier ordenador de la red del centro con `http://IP-DEL-SERVIDOR:8000`.

## Qué necesita el servidor

- Linux con **Docker** y **Docker Compose** (`docker compose version` tiene que responder).
- **Internet**: para descargar las imágenes y el modelo de IA (de 3 a 18 GB según el modelo), y para leer Instagram.
- **Memoria**: 8 GB de RAM como mínimo; 16 GB van mejor. Con tarjeta gráfica NVIDIA, la IA va mucho más rápida (ver más abajo).
- **Disco**: unos 15 GB libres.
- Que los ordenadores del centro puedan llegar al **puerto 8000** del servidor (si hay cortafuegos, ábrelo).

## Pasar Galena del ordenador al servidor

### 1. En el ordenador donde funciona Galena ahora

Haz doble clic en **«Preparar traslado al servidor.bat»**. Se crea la carpeta `traslado` con:
- `galena.db`: grupos, alumnado, actividades, entregas y la cuenta del profesorado;
- `instagram_sesion.json`: la sesión de Instagram del centro, para no tener que volver a iniciarla.

Esa carpeta tiene datos del alumnado y las cookies de Instagram. No la subas a internet ni la envíes por correo.

Después, **cierra Galena en ese ordenador**: si se usan los dos a la vez, cada uno guardará entregas distintas.

### 2. Descargar Galena en el servidor

Conéctate al servidor (por ejemplo `ssh usuario@IP-DEL-SERVIDOR`) y escribe:

```
git clone https://github.com/erikmorenopino22-dot/galena_ai.git galena
```

Si el servidor no tiene `git`, copia la carpeta de Galena entera del ordenador al servidor.

### 3. Copiar la carpeta «traslado» al servidor

Desde el ordenador con Windows, en PowerShell, dentro de la carpeta de Galena:

```
scp -r traslado usuario@IP-DEL-SERVIDOR:galena/
```

Tiene que quedar en `galena/traslado/` en el servidor.

### 4. Instalar y arrancar

En el servidor:

```
cd galena
./desplegar.sh
```

Si Docker pide permisos de administrador, usa `sudo ./desplegar.sh`.

El script hace todo esto:
1. crea la configuración (`.env`) con una clave secreta nueva;
2. coloca la base de datos traída del ordenador;
3. construye y arranca los contenedores;
4. descarga el modelo y crea la IA «galena»;
5. carga la sesión de Instagram.

La primera vez tarda (descargas de varios GB). Al terminar, muestra la dirección para entrar, por ejemplo `http://192.168.1.50:8000`.

El profesorado entra con **el mismo usuario y contraseña** que en el ordenador. Si instalas sin la carpeta `traslado`, Galena empieza vacía y el script muestra un **código** para crear la cuenta del profesorado.

Para elegir otro modelo la primera vez, ponlo después del script: `./desplegar.sh gemma4:26b`. Si no pones ninguno y el servidor tiene tarjeta NVIDIA, el script elige el que cabe en ella (`gemma4:26b` con 20 GB o más, `gemma4:12b` con 10 GB o más).

### 5. Borrar las copias del traslado

Cuando todo funcione, borra la carpeta `traslado` del ordenador y del servidor.

## Uso diario

| Para… | Escribe en la carpeta `galena` del servidor |
| --- | --- |
| Ver si está funcionando | `docker compose ps` |
| Ver los mensajes de Galena | `docker compose logs -f app` |
| Parar Galena | `docker compose down` |
| Arrancarla | `docker compose up -d` |
| Actualizar a la última versión | `git pull` y después `./desplegar.sh` |

Galena arranca sola cuando se enciende el servidor.

**Dónde están los datos.** En la carpeta `galena/datos` del servidor:
- `galena.db` es la base de datos;
- `copias/` guarda una copia de seguridad al día, y se conservan las 30 últimas.

Conviene llevar de vez en cuando la carpeta `datos/copias` a otro equipo.

**Cambiar el puerto.** Edita `PUERTO=8000` en el archivo `.env` y ejecuta `docker compose up -d`.

**Tarjeta gráfica NVIDIA en este mismo servidor.**
1. Instala `nvidia-container-toolkit` en el servidor.
2. En `docker-compose.yml`, quita los `#` del bloque `deploy` del servicio `ollama`.
3. Ejecuta `docker compose up -d`.

Con tarjeta gráfica puedes usar un modelo mejor: pon `IA_MODELO_BASE=gemma4:26b` (24 GB de tarjeta; es el más rápido de los grandes porque solo activa 4.000 de sus 26.000 millones de parámetros) o `gemma4:12b` en `.env` y ejecuta `./desplegar.sh`. El modelo tiene que caber entero en la memoria de la tarjeta, y Ollama tiene que ser una versión reciente.

## La IA en otro equipo (con tarjeta gráfica)

Galena (la aplicación) y la IA no tienen que estar en el mismo equipo. Si hay otro ordenador con una tarjeta gráfica potente, puedes ejecutar la IA allí y que Galena la use por la red: las valoraciones van mucho más rápido y el servidor de Galena no necesita tarjeta gráfica.

**En el equipo de la IA (el de la tarjeta gráfica):**

1. Instala Ollama (`curl -fsSL https://ollama.com/install.sh | sh`) y comprueba que usa la tarjeta: `nvidia-smi` responde, y con la IA trabajando `ollama ps` dice `100% GPU`.
2. Haz que Ollama escuche en la red del centro, no solo en el propio equipo. En Ubuntu:
   ```
   sudo systemctl edit ollama
   ```
   Escribe esto y guarda:
   ```
   [Service]
   Environment="OLLAMA_HOST=0.0.0.0"
   Environment="OLLAMA_NUM_PARALLEL=4"
   Environment="OLLAMA_KEEP_ALIVE=30m"
   ```
   Después: `sudo systemctl restart ollama`.
   Galena pide varios lotes a la vez al valorar, así que `OLLAMA_NUM_PARALLEL` tiene que ser 4 o más.
3. Abre el puerto 11434 solo para la red del centro, por ejemplo `sudo ufw allow from 192.168.1.0/24 to any port 11434` (cambia el rango por el de tu red).

Ollama no pide contraseña: cualquiera que llegue a ese puerto puede usar la IA. Déjalo solo en la red privada y nunca lo expongas a internet.

**En el servidor de Galena:** antes de `./desplegar.sh`, edita `.env` y añade la dirección del equipo de la IA:

```
OLLAMA_URL=http://IP-DEL-EQUIPO-DE-IA:11434
```

`desplegar.sh` comprueba que llega a esa IA, no arranca un Ollama propio y crea la IA «galena» en el otro equipo. La primera vez, ese equipo necesita internet para descargar el modelo.

**Sin Docker (`./iniciar.sh`):** es lo mismo, pon `OLLAMA_URL` en el archivo `.env`.

Con la IA en una tarjeta gráfica, la valoración de una cuenta pasa de minutos a unos segundos. La lectura de Instagram con el navegador (unos 20 a 40 segundos) y las pausas entre una cosa y otra no dependen de la tarjeta, así que la respuesta no es instantánea.

## Sesión de Instagram

Si en **Grupos** aparece el aviso rojo «La sesión de Instagram de Galena está cerrada», hay que renovarla. El servidor no tiene pantalla, así que se hace desde un ordenador con Windows y Galena instalada:

1. Abre **«Conectar Instagram.bat»** e inicia sesión con la cuenta del centro.
2. En PowerShell, dentro de la carpeta de Galena, guarda la sesión en un archivo y cópiala al servidor:
   ```
   .venv\Scripts\python -m scripts.conectar_instagram --exportar instagram_sesion.json
   scp instagram_sesion.json usuario@IP-DEL-SERVIDOR:galena/traslado/
   ```
3. En el servidor, ejecuta `./desplegar.sh`. Carga la sesión y borra el archivo.
4. Borra `instagram_sesion.json` del ordenador.

## Si algo falla

- **«permission denied» al usar Docker**: usa `sudo` delante, o pide que añadan tu usuario al grupo `docker`.
- **No se abre la dirección desde otro ordenador**: comprueba que el servidor responde en el puerto 8000 y que el cortafuegos lo permite. Por ejemplo, con `ufw` escribe `sudo ufw allow 8000/tcp`.
- **La IA tarda mucho o no responde**: mira `docker compose logs ollama`. Sin tarjeta gráfica, usa `gemma4:e4b` o `gemma3:4b`.
- **El dictado por voz no funciona**: los navegadores solo dejan usar el micrófono en páginas `https`. El resto de Galena funciona igual. Si el centro tiene un certificado, se puede poner un proxy `https` (por ejemplo Caddy o Nginx) delante del puerto 8000.
