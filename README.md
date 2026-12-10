# Galena

Aplicación para el ciclo de **Técnico en Farmacia y Parafarmacia** en la que el alumnado aprende a gestionar el Instagram de una farmacia. El alumno entrega el enlace de su cuenta o de una publicación y **Galena**, la IA propia del centro, la lee de Instagram, mira sus imágenes y la puntúa con la rúbrica del profesorado (Sí/No por criterio, nota por bloques), o hace de seguidor con dudas al que el alumno tiene que responder. La nota final siempre la pone la docente, y puede descargar los resultados en Excel.

Se instala en **un ordenador del centro** y se usa desde el navegador de cualquier equipo de la misma red. Tiene **IA propia**: se crea en ese ordenador sobre un modelo de pesos abiertos y se ejecuta con [Ollama](https://ollama.com), sin depender de ninguna IA comercial, sin internet, sin coste por uso y sin que las conversaciones salgan del centro. Se puede entrenar con las prácticas revisadas del centro ([ENTRENAR_IA.md](ENTRENAR_IA.md)). El alumnado entra con un **código de grupo, un alias y un PIN**, sin cuentas externas.

**Para instalarlo, sigue [GUIA_INSTALACION.md](GUIA_INSTALACION.md). Para usarlo, la [memoria de uso](MEMORIA_DE_USO.md).** Este README es la referencia técnica.

## Qué incluye

```
app/
  main.py            Arranque de FastAPI y servidor de la web
  config.py          Configuración (lee el archivo .env)
  models.py          Tablas: profesores, grupos, alumnos, casos, sesiones
  ia_propia.py       Identidad y parámetros de la IA de Galena; la crea o actualiza en el equipo
  llm.py             Uso de la IA (valoración, seguidores, imágenes) y versión simulada para pruebas
  valoracion.py      Convierte la respuesta de la IA en puntos (Sí/No) y calcula la nota por bloques
  excel.py           Resultados en Excel al estilo de la grilla de evaluación
  routers/inicio.py  Estado, configuración inicial desde el navegador y alta de profesorado
  prompts.py         Todos los textos que se envían a la IA, en un solo sitio
  limites.py         Límite diario de mensajes y bloqueo tras intentos fallidos
  routers/           Endpoints de la API
static/              Interfaz web (HTML + JS, sin compilación) y fuentes incluidas
iniciar.py           Lanzador: crea .env, arranca el motor de IA, prepara la IA propia y abre el navegador
Iniciar Galena.bat / .command, iniciar.sh   Lanzadores de doble clic (Windows / Mac / Linux)
seed/casos.json      La actividad de evaluar la cuenta de Instagram, con su rúbrica
app/instagram.py     Lectura de cuentas con la API oficial de Meta (Business Discovery)
app/instagram_web.py Lectura de cuentas con navegador (Playwright) y la sesión de una cuenta del centro
scripts/conectar_instagram.py  Inicia la sesión de Instagram del navegador (Conectar Instagram.bat o conectar_instagram.sh en Linux)
CONECTAR_INSTAGRAM.md Guía para conectar Galena con Instagram
scripts/preparar_ia.py            Prepara la IA propia sin abrir la aplicación (Docker)
scripts/preparar_traslado.py      Copia la base de datos y la sesión de Instagram para llevarlas a un servidor
desplegar.sh, Dockerfile, docker-compose.yml, docker/  Instalación en un servidor con Docker (DESPLIEGUE_DOCKER.md)
scripts/exportar_entrenamiento.py Exporta las prácticas revisadas para entrenar la IA
scripts/             Crear cuentas de profesorado y cargar actividades
tests/               Pruebas automáticas (usan la IA simulada)
```

## Ejecutarlo

**Uso normal:** doble clic en el lanzador de tu sistema (ver la guía de instalación). Al arrancar por primera vez se cargan las actividades de Instagram (si la base de datos viene de la versión del simulador de mostrador, sus casos se retiran: se borran los que no tienen prácticas y se ocultan los demás) y se genera un código de configuración para crear la primera cuenta de profesorado desde el navegador.

**Desarrollo:**

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # LLM_PROVIDER=fake para probar sin IA
uvicorn app.main:app --reload
pytest
```

**Servidor con Docker:** `./desplegar.sh` construye y arranca dos contenedores (`docker-compose.yml`): la aplicación con Chromium (imagen oficial de Playwright para Python) y Ollama. Los datos (SQLite, copias) y la sesión de Instagram quedan en las carpetas `datos/` e `instagram_sesion/` del servidor. «Preparar traslado al servidor.bat» (`scripts/preparar_traslado.py`) lleva la base de datos y la sesión de Instagram de un ordenador al servidor (`conectar_instagram --exportar/--importar`). Paso a paso en [DESPLIEGUE_DOCKER.md](DESPLIEGUE_DOCKER.md). La IA puede ir en otro equipo con tarjeta gráfica: basta poner `OLLAMA_URL=http://IP:11434` en `.env` (el servicio `ollama` del compose solo arranca con el perfil `local`). Para exponerlo fuera de la red local hace falta ponerlo detrás de HTTPS.

## La IA propia

Al arrancar, el lanzador descarga el modelo base (`IA_MODELO_BASE`, por defecto `gemma4:12b`; `gemma4:26b` es un modelo de expertos que solo activa 4B de 26B parámetros por palabra: mejor calidad y velocidad de modelo pequeño si cabe entero en la tarjeta de 24 GB; el lanzador ofrece una vez el que cabe en la tarjeta NVIDIA del equipo). Las peticiones llevan `think: false` para que los modelos que razonan no gasten la respuesta pensando y crea sobre él, mediante la API de creación de modelos de Ollama, la IA `galena` (`IA_NOMBRE`), llamada Galena, con su identidad y sus parámetros, definidos en `app/ia_propia.py`. Si la identidad o la base cambian, la reconstruye; si no, la deja como está. `python -m scripts.preparar_ia --modelfile` la muestra en formato Modelfile.

Toda la aplicación usa solo esa IA. La valoración se pide con salida JSON restringida a un esquema (`ESQUEMA_VALORACION` en `prompts.py`) y se reintenta una vez si el modelo no lo respeta. Para atender varias peticiones a la vez, el lanzador arranca Ollama con `OLLAMA_NUM_PARALLEL=4`.

Para que la IA aprenda el criterio del centro, `scripts/exportar_entrenamiento.py` genera datos de ajuste fino a partir de las notas del profesorado; el modelo entrenado se carga como nueva base. El proceso está en [ENTRENAR_IA.md](ENTRENAR_IA.md). Para pruebas sin IA existe `LLM_PROVIDER=fake`.

## Cómo se usa

1. La profesora entra con su usuario y contraseña y crea un **grupo** (por ejemplo, "1º Farmacia A"). Se genera un código de 6 caracteres.
2. Comparte el código con la clase. Cada alumno entra con el código, un alias y un PIN que elige la primera vez. Si alguien olvida el PIN, la profesora lo cambia desde la pestaña Grupos.
3. El alumnado pega el enlace de su cuenta o de su publicación y recibe su puntuación por bloques y los puntos a mejorar.
4. La profesora revisa las entregas, ve la conversación completa y la propuesta de la IA, y pone la nota criterio por criterio con un comentario.
5. Al acabar el curso, puede **cerrar el grupo** para que nadie más pueda entrar con ese código.

## Privacidad y marco legal

El diseño sigue el principio de minimización de datos del RGPD. Del alumnado solo se guarda un alias y un PIN cifrado: ni correo, ni DNI, ni información sobre necesidades educativas. Las adaptaciones de lectura (tamaño de letra, tipografía, voz) se guardan solo en el navegador de cada alumno y nunca llegan al servidor, así que nadie tiene que declarar una necesidad para beneficiarse de ellas.

Aun así, hay que tener en cuenta lo siguiente antes del uso real:

- El centro debe informar al alumnado (y a las familias de los menores de edad) del tratamiento de datos y valorarlo con su delegado o delegada de protección de datos. Conviene recomendar que el alias no sea el nombre completo.
- La IA se ejecuta en el ordenador del centro: las conversaciones no se envían a ningún servicio externo.
- Los datos exportados para entrenar la IA salen anonimizados, pero hay que revisarlos, y no deben salir del centro sin consultarlo con protección de datos.
- La valoración de la IA es una **propuesta**: la nota la decide siempre la profesora. Es una decisión de diseño deliberada, porque el Reglamento Europeo de IA considera de alto riesgo los sistemas que evalúan resultados de aprendizaje de forma autónoma.
- Las actividades y sus indicaciones para Galena deben revisarlas docentes del ciclo antes de publicarlas, y Galena está instruida para no dar consejo sanitario real.

## Actividades de cuenta de Instagram

Una actividad puede ser de tipo `entrega` (el alumno escribe por apartados), `cuenta` (entrega el enlace de su cuenta) o `comunidad` (ver más abajo). En las de cuenta, `app/instagram.py` extrae el usuario del enlace y consulta la API de Meta (`business_discovery`) con la cuenta profesional del centro: perfil y últimas 12 publicaciones. Lo leído se guarda en la entrega y se convierte en una ficha de texto que Galena valora con la rúbrica. El consejo reutiliza la última lectura; la entrega vuelve a leer la cuenta para valorarla tal como está. La conexión (ID de la cuenta del centro y clave) se guarda en la tabla `ajustes` desde la pestaña Grupos. Configuración: [CONECTAR_INSTAGRAM.md](CONECTAR_INSTAGRAM.md). Es la única parte que necesita internet.

## Lectura de Instagram con navegador

Es el método que usa Galena (`ajustes.instagram.modo`; la pantalla ya no ofrece la API de Meta, cuyo código se conserva en `app/instagram.py` y solo se usa si `modo` vale `meta`). `app/instagram_web.py` abre Chromium con Playwright (`launch_persistent_context` sobre `instagram_sesion/`, sin ventana), entra en `https://www.instagram.com/<usuario>/` con la sesión que una persona inició a mano con `scripts/conectar_instagram.py`, y recoge las respuestas JSON que carga la propia web (`graphql`, `api/v1`) y los `<script type="application/json">` del HTML. `extraer()` busca en ellas el perfil y las publicaciones (admite el formato GraphQL antiguo y el de la API v1), descarta duplicados y publicaciones de otras cuentas, y devuelve los mismos datos que la lectura con Meta, más la categoría. Descarga las imágenes de las `INSTAGRAM_IMAGENES` publicaciones más recientes (4 por defecto; la portada en vídeos), reducidas a 640 px y solo en memoria. Al entregar, Galena las mira por lotes de 2 (`describir_imagenes`, con un modelo Gemma, que admite imágenes) y la descripción se añade a la ficha; las imágenes no se guardan. Una lectura cada vez (cerrojo) y cada cuenta se reutiliza 30 minutos. Si Instagram redirige al inicio de sesión, la sesión se marca como caducada; si pide verificación (`/challenge`, `/checkpoint`), se detiene y avisa. Playwright y Pillow no son obligatorios: los instala `Conectar Instagram.bat` cuando se usa.

## Rúbricas Sí/No, bloques y nota en Excel

Cada criterio de la rúbrica (`{"id", "texto", "puntos", "seccion", "manual"}`) se cumple (Sí, todos sus puntos) o no (No, 0), como en la grilla de evaluación de Spain Skills. `seccion` agrupa los criterios en bloques; `manual` marca los que Galena no puede comprobar (el mecanismo sigue disponible para otras actividades; en la rúbrica de la cuenta ya no se usa). Las estadísticas de la cuenta (bloque 3) no se ven desde fuera: el alumno las cuenta en un segundo apartado («Tus estadísticas de Instagram») y Galena valora los 3 criterios con ese texto (datos concretos y coherentes con la cuenta; no puede comprobar que sean ciertos), de modo que los 4 bloques los valora la IA y la profesora solo revisa. `valoracion.resumen()` calcula el total, el máximo, lo pendiente y los subtotales por bloque; sale en la API como `nota` (la de la profesora si ya ha revisado, si no la de Galena). La ficha de una cuenta incluye cifras ya calculadas (`resumen_calculado`: publicaciones en 30 días, porcentaje de vídeos, interacción, hashtags y menciones), porque el modelo local se equivoca al hacer cuentas.

`GET /api/entregas/excel` (`app/excel.py`, con openpyxl) genera un Excel con una hoja «Resumen» (nota por bloques de cada entrega) y una hoja por entrega con la rúbrica: Sí/No, puntos y subtotales como fórmulas, para que la profesora pueda cambiar un Sí/No y se recalcule.

Las actividades del centro se actualizan una sola vez en las bases de datos existentes (`ACTUALIZACIONES` en `routers/inicio.py`, versión guardada en `ajustes.actividades_version`).

## Actividad de comunidad: Galena hace de seguidores

Tipo `comunidad`. El alumno pega el enlace de una de sus publicaciones (`POST /publicar`): Galena la lee con el navegador (`instagram_web.leer_publicacion`), mira su imagen y, con salida JSON (`ESQUEMA_COMENTARIOS`), escribe el comentario de un seguidor inventado con dudas sobre ella. El alumno responde como la farmacia (`POST /responder`) y Galena contesta como ese seguidor (`ESQUEMA_REACCION`): da las gracias si la respuesta le resuelve o insiste si no, y si recibe consejo de salud por redes repregunta por su caso, para que el alumno vea el error. Cada conversación termina cuando el seguidor queda satisfecho o tras 3 respuestas. Para entregar hay que haber respondido; Galena valora las respuestas con la rúbrica. Todo se guarda en la práctica (`mensajes`, entrada `hilo`) y la profesora ve la conversación completa.

## Barra de progreso

`terminar` y `publicar` son peticiones largas. Mientras duran, `app/progreso.py` apunta en memoria cómo van (leer la cuenta 0-25 %, mirar las imágenes 25-45 %, puntuar los criterios 45-95 % según terminan los grupos, preparar las mejoras hasta el 100 %) y la pantalla lo consulta con `GET /progreso` cada segundo. La barra solo avanza. Como los grupos de criterios se piden a la vez, con una IA muy rápida pueden terminar casi juntos y la barra da un salto.

## Razonamiento de Galena y actividades de mejora

**Cómo se pide a la IA** (`valoracion.evaluar`): los criterios que valora la IA (no los `manual`) se reparten en lotes de `IA_LOTE_EVAL` (8) y se piden a la vez, hasta `IA_PARALELO` (4) peticiones simultáneas; los textos de cada criterio tienen un máximo de palabras. Cada respuesta es corta, cabe en el contexto de 8192 tokens junto al prompt (unos 4000) y el tiempo total es el de un lote. La respuesta llega en streaming (`ollama_timeout` es el tiempo sin recibir nada, y `ollama_plazo` el máximo de una petición), si se corta se rescatan los criterios completos (`llm.leer_valoracion`) y se vuelve a pedir solo lo que falta; si aun así falta algo, se avisa en lugar de poner un «No» injusto. Las imágenes también se describen a la vez y el modelo se carga en memoria al arrancar. Con la IA en otro equipo, allí `OLLAMA_NUM_PARALLEL` tiene que ser al menos `IA_PARALELO`.

Al valorar, Galena piensa cada criterio paso a paso antes de decidir: qué ha mirado, qué ha encontrado, por qué se cumple o no y qué tiene que hacer para cumplirlo (campos `mirado`, `encontrado`, `razonamiento`, `cumple` y `mejora` de `ESQUEMA_VALORACION`, en ese orden para que el modelo razone antes de decidir). La profesora lo ve en «Cómo lo ha pensado Galena»; el alumno ve su puntuación y, en los criterios que no cumple, la mejora.

Una actividad puede ser **de mejora** de otra (`casos.mejora_de` = `{"actividad", "criterios"}`). No aparece en la lista del alumnado: al entregar la actividad enlazada, Galena busca los criterios no logrados (sin contar los que no ha podido comprobar) y abre al alumno hasta 3 actividades de mejora que los trabajan, priorizando las que cubren más criterios fallidos. Cada una guarda por qué se propuso (lo que encontró Galena y su idea), se muestra al alumno y se tiene en cuenta al valorarla. Las de mejora no proponen otras. `seed/casos.json` trae 6 para la actividad de la cuenta; el profesorado puede editarlas o crear más desde el editor.

## Copias de seguridad

Con SQLite, `app/copias.py` hace una copia en caliente (API de backup de SQLite, con comprobación de integridad) al arrancar si la última tiene más de `COPIAS_HORAS` horas, y lo comprueba cada hora; conserva `COPIAS_CONSERVAR` copias en `COPIAS_CARPETA`. `POST /api/copias` hace una en el momento. Con Docker se guardan en `datos/copias` del servidor. Si se usa PostgreSQL (`DATABASE_URL`), no se activan: haz las copias con `pg_dump`.

## Prueba de carga

`python -m scripts.prueba_carga --email <profe> --enlace <cuenta> --publicacion <publicación>` simula N alumnos (`--alumnos`, 25 por defecto) que entran y hacen las actividades de Instagram con una pausa media de `--pausa` segundos, en un grupo temporal que se borra al terminar. Informa del percentil 50 y 90 de cada tipo de petición, con un veredicto según umbrales (respuestas del seguidor: 15 s / 30 s; valoración: 45 s / 90 s) y guarda el informe en un archivo.

## Límites

`LIMITE_DIARIO_ALUMNO` fija cuántas llamadas a la IA puede hacer cada alumno al día (150 por defecto) y cada práctica admite como máximo 60 mensajes. Con la IA local no hay coste, pero el límite evita que una sola persona sature el equipo. Los límites se guardan en memoria y se reinician al cerrar Galena.

## Resumen de la API

| Método | Ruta | Quién | Para qué |
|---|---|---|---|
| GET | `/api/estado` | Público | Si falta configurar, estado de la IA y dirección en la red |
| POST | `/api/configuracion-inicial` | Primer arranque | Crear la primera cuenta con el código de configuración |
| GET/POST | `/api/profesores` | Profesorado | Ver y dar de alta profesorado |
| POST | `/api/profe/login` | Profesorado | Iniciar sesión |
| POST | `/api/alumno/entrar` | Alumnado | Entrar con código, alias y PIN |
| GET/POST | `/api/grupos` | Profesorado | Ver y crear grupos |
| POST | `/api/grupos/{id}/activo?activo=` | Profesorado | Cerrar o reabrir un grupo |
| GET | `/api/grupos/{id}/alumnos` | Profesorado | Ver el alumnado de un grupo |
| POST | `/api/alumnos/{id}/pin` | Profesorado | Cambiar el PIN de un alumno |
| GET | `/api/casos` | Ambos | Listar actividades (el alumnado no recibe las indicaciones para Galena) |
| POST/PUT/DELETE | `/api/casos[/{id}]` | Profesorado | Crear, editar y borrar actividades |
| POST | `/api/sesiones` | Alumnado | Empezar una práctica |
| PUT | `/api/sesiones/{id}/entrega` | Alumnado | Guardar el borrador de la entrega |
| POST | `/api/sesiones/{id}/terminar` | Alumnado | Terminar y obtener la valoración de la IA |
| GET | `/api/sesiones/{id}/progreso` | Alumnado | Cómo va la evaluación en curso (`activo`, `porcentaje`, `texto`); la pantalla lo pregunta cada segundo para pintar la barra |
| GET | `/api/sesiones[/{id}]` | Ambos | Ver prácticas |
| GET | `/api/entregas?estado=&grupo_id=` | Profesorado | Listar entregas de sus grupos |
| PUT | `/api/sesiones/{id}/nota` | Profesorado | Poner la nota final |
| DELETE | `/api/grupos/{id}` | Profesorado | Borrar un grupo cerrado con su alumnado y prácticas |
| GET/PUT | `/api/instagram` | Profesorado | Ver y guardar la conexión con Instagram (se comprueba con Meta antes de guardar) |
| PUT | `/api/instagram/modo` | Profesorado | Elegir el método de lectura: `meta` o `navegador` |
| POST | `/api/sesiones/{id}/publicar` | Alumnado | Leer la publicación del enlace; Galena escribe el comentario de un seguidor con dudas (actividades de comunidad) |
| GET | `/api/entregas/excel` | Profesorado | Descargar las entregas en Excel (rúbrica Sí/No y nota por bloques) |
| POST | `/api/sesiones/{id}/responder` | Alumnado | Responder a un comentario; Galena contesta como ese seguidor |
| POST | `/api/copias` | Profesorado | Hacer una copia de seguridad en el momento |

## Próximos pasos sugeridos

- Mostrar las respuestas del seguidor mientras se escriben (streaming): con IA local es lo que más mejoraría la sensación de espera.
- Empaquetar un instalador de Windows (.exe) que incluya Python, para no tener que instalarlo aparte.
- Migraciones de base de datos con Alembic en lugar de `create_all`, antes de publicar versiones que cambien las tablas.
- HTTPS en la red local para un uso amplio (ahora las contraseñas viajan sin cifrar por la wifi).
- Exportar las notas a CSV para pasarlas al cuaderno del profesorado.
- Integración con Aules mediante LTI, para que el alumnado entre desde el aula virtual sin otro código.
- Entregas con capturas de pantalla del perfil y de las publicaciones, usando la entrada de imágenes del modelo.
