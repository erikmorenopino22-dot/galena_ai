# Galena

Aplicación para el ciclo de **Técnico en Farmacia y Parafarmacia** en la que el alumnado aprende a gestionar el Instagram de una farmacia. Cada alumno entrega por escrito su trabajo (perfil, publicaciones, estadísticas...) y **Galena**, la IA propia del centro, le da consejos antes de entregar y propone una valoración con la rúbrica del profesorado. La nota final siempre la pone la docente.

Se instala en **un ordenador del centro** y se usa desde el navegador de cualquier equipo de la misma red. Tiene **IA propia**: se crea en ese ordenador sobre un modelo de pesos abiertos y se ejecuta con [Ollama](https://ollama.com), sin depender de ninguna IA comercial, sin internet, sin coste por uso y sin que las conversaciones salgan del centro. Se puede entrenar con las prácticas revisadas del centro ([ENTRENAR_IA.md](ENTRENAR_IA.md)). El alumnado entra con un **código de grupo, un alias y un PIN**, sin cuentas externas.

**Para instalarlo, sigue [GUIA_INSTALACION.md](GUIA_INSTALACION.md). Para usarlo, la [memoria de uso](MEMORIA_DE_USO.md).** Este README es la referencia técnica.

## Qué incluye

```
app/
  main.py            Arranque de FastAPI y servidor de la web
  config.py          Configuración (lee el archivo .env)
  models.py          Tablas: profesores, grupos, alumnos, casos, sesiones
  ia_propia.py       Identidad y parámetros de la IA de Galena; la crea o actualiza en el equipo
  llm.py             Uso de la IA (consejos y valoración) y versión simulada para pruebas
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
scripts/conectar_instagram.py  Inicia la sesión de Instagram del navegador (Conectar Instagram.bat)
CONECTAR_INSTAGRAM.md Guía para conectar Galena con Instagram
scripts/preparar_ia.py            Prepara la IA propia sin abrir la aplicación (Docker)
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

**Servidor con Docker:** `docker-compose.yml` levanta Galena, Ollama y PostgreSQL. Las instrucciones están al principio del archivo. Para exponerlo fuera de la red local hace falta ponerlo detrás de HTTPS.

## La IA propia

Al arrancar, el lanzador descarga el modelo base (`IA_MODELO_BASE`, por defecto `gemma3:12b`) y crea sobre él, mediante la API de creación de modelos de Ollama, la IA `galena` (`IA_NOMBRE`), llamada Galena, con su identidad y sus parámetros, definidos en `app/ia_propia.py`. Si la identidad o la base cambian, la reconstruye; si no, la deja como está. `python -m scripts.preparar_ia --modelfile` la muestra en formato Modelfile.

Toda la aplicación usa solo esa IA. La valoración se pide con salida JSON restringida a un esquema (`ESQUEMA_VALORACION` en `prompts.py`) y se reintenta una vez si el modelo no lo respeta. Para atender varias peticiones a la vez, el lanzador arranca Ollama con `OLLAMA_NUM_PARALLEL=4`.

Para que la IA aprenda el criterio del centro, `scripts/exportar_entrenamiento.py` genera datos de ajuste fino a partir de las notas del profesorado; el modelo entrenado se carga como nueva base. El proceso está en [ENTRENAR_IA.md](ENTRENAR_IA.md). Para pruebas sin IA existe `LLM_PROVIDER=fake`.

## Cómo se usa

1. La profesora entra con su correo y contraseña y crea un **grupo** (por ejemplo, "1º Farmacia A"). Se genera un código de 6 caracteres.
2. Comparte el código con la clase. Cada alumno entra con el código, un alias y un PIN que elige la primera vez. Si alguien olvida el PIN, la profesora lo cambia desde la pestaña Grupos.
3. El alumnado rellena los apartados de cada actividad, puede pedir consejo a Galena y, al entregar, recibe su valoración orientativa.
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

Es el método que usa Galena (`ajustes.instagram.modo`; la pantalla ya no ofrece la API de Meta, cuyo código se conserva en `app/instagram.py` y solo se usa si `modo` vale `meta`). `app/instagram_web.py` abre Chromium con Playwright (`launch_persistent_context` sobre `instagram_sesion/`, sin ventana), entra en `https://www.instagram.com/<usuario>/` con la sesión que una persona inició a mano con `scripts/conectar_instagram.py`, y recoge las respuestas JSON que carga la propia web (`graphql`, `api/v1`) y los `<script type="application/json">` del HTML. `extraer()` busca en ellas el perfil y las publicaciones (admite el formato GraphQL antiguo y el de la API v1), descarta duplicados y publicaciones de otras cuentas, y devuelve los mismos datos que la lectura con Meta, más la categoría. Descarga las imágenes de las `INSTAGRAM_IMAGENES` publicaciones más recientes (4 por defecto; la portada en vídeos), reducidas a 640 px y solo en memoria. Al entregar, Galena las mira por lotes de 2 (`describir_imagenes`, con el modelo gemma3, que admite imágenes) y la descripción se añade a la ficha; las imágenes no se guardan. Una lectura cada vez (cerrojo) y cada cuenta se reutiliza 30 minutos. Si Instagram redirige al inicio de sesión, la sesión se marca como caducada; si pide verificación (`/challenge`, `/checkpoint`), se detiene y avisa. Playwright y Pillow no son obligatorios: los instala `Conectar Instagram.bat` cuando se usa.

## Evaluar una cuenta desde la pestaña Grupos

En *Grupos > Conexión con Instagram > Evaluar una cuenta*, la profesora pega un enlace y Galena lee la cuenta, mira sus imágenes y la valora con la rúbrica de cualquier actividad de cuenta (por defecto, «Evaluación de la cuenta de la farmacia (rúbrica intermedia)», 11 criterios y 21 puntos, oculta para el alumnado hasta que se publique). La ficha incluye cifras ya calculadas (`resumen_calculado`: publicaciones en 30 días, porcentaje de vídeos, media de interacción y tasa sobre seguidores, uso de hashtags y menciones), porque el modelo local se equivoca al hacer cuentas. `app/valoracion.py` reúne lo que comparten esta evaluación y la entrega del alumno.

## Actividad de comunidad: Galena hace de seguidores

Tipo `comunidad`. El alumno escribe una publicación y la publica (`POST /publicar`): Galena, con salida JSON (`ESQUEMA_COMENTARIOS`), escribe 3 comentarios de seguidores inventados (una pregunta, una consulta de salud personal y una queja o un bulo, al azar), cada uno con un personaje. El alumno responde como la farmacia (`POST /responder`) y Galena contesta como ese seguidor (`ESQUEMA_REACCION`): da las gracias si la respuesta le resuelve o insiste si no, y si recibe consejo de salud por redes repregunta por su caso, para que el alumno vea el error. Cada conversación termina cuando el seguidor queda satisfecho o tras 3 respuestas. Para entregar hay que haber respondido a todos; Galena valora la publicación y las respuestas con la rúbrica. Todo se guarda en la práctica (`mensajes`, entrada `hilo`) y la profesora ve la conversación completa.

## Razonamiento de Galena y actividades de mejora

Al valorar, Galena piensa cada criterio paso a paso antes de puntuar: qué ha mirado, qué ha encontrado, por qué merece esos puntos y un ejemplo concreto de mejora (campos `mirado`, `encontrado`, `razonamiento`, `puntos` y `mejora` de `ESQUEMA_VALORACION`, en ese orden para que el modelo razone antes de dar la cifra). El alumnado y el profesorado lo ven en «Cómo lo ha pensado Galena». El nivel se deduce siempre de los puntos.

Una actividad puede ser **de mejora** de otra (`casos.mejora_de` = `{"actividad", "criterios"}`). No aparece en la lista del alumnado: al entregar la actividad enlazada, Galena busca los criterios no logrados (sin contar los que no ha podido comprobar) y abre al alumno hasta 3 actividades de mejora que los trabajan, priorizando las que cubren más criterios fallidos. Cada una guarda por qué se propuso (lo que encontró Galena y su idea), se muestra al alumno y se tiene en cuenta al valorarla. Las de mejora no proponen otras. `seed/casos.json` trae 6 para la actividad de la cuenta; el profesorado puede editarlas o crear más desde el editor.

## Copias de seguridad

Con SQLite, `app/copias.py` hace una copia en caliente (API de backup de SQLite, con comprobación de integridad) al arrancar si la última tiene más de `COPIAS_HORAS` horas, y lo comprueba cada hora; conserva `COPIAS_CONSERVAR` copias en `COPIAS_CARPETA`. `POST /api/copias` hace una en el momento. Con PostgreSQL (Docker) no se activan: programa `docker compose exec db pg_dump -U mostrador mostrador > copia.sql` con cron.

## Prueba de carga

`python -m scripts.prueba_carga --email <profe>` simula N alumnos (`--alumnos`, 25 por defecto) que entran, rellenan una actividad, piden `--consejos` consejos con una pausa media de `--pausa` segundos y entregan, en un grupo temporal que se borra al terminar. Informa del percentil 50 y 90 de cada tipo de petición, con un veredicto según umbrales (consejo: 15 s / 30 s; valoración: 45 s / 90 s) y guarda el informe en un archivo.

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
| POST | `/api/sesiones/{id}/pista` | Alumnado | Pedir una pista |
| POST | `/api/sesiones/{id}/terminar` | Alumnado | Terminar y obtener la valoración de la IA |
| GET | `/api/sesiones[/{id}]` | Ambos | Ver prácticas |
| GET | `/api/entregas?estado=&grupo_id=` | Profesorado | Listar entregas de sus grupos |
| PUT | `/api/sesiones/{id}/nota` | Profesorado | Poner la nota final |
| DELETE | `/api/grupos/{id}` | Profesorado | Borrar un grupo cerrado con su alumnado y prácticas |
| GET/PUT | `/api/instagram` | Profesorado | Ver y guardar la conexión con Instagram (se comprueba con Meta antes de guardar) |
| POST | `/api/instagram/probar` | Profesorado | Leer una cuenta para ver qué datos obtiene Galena |
| PUT | `/api/instagram/modo` | Profesorado | Elegir el método de lectura: `meta` o `navegador` |
| GET | `/api/instagram/rubricas` | Profesorado | Rúbricas de las actividades de cuenta para el evaluador |
| POST | `/api/instagram/evaluar` | Profesorado | Leer una cuenta, mirar sus imágenes y valorarla con una rúbrica (no se guarda) |
| POST | `/api/sesiones/{id}/comprobar` | Alumnado | Leer su cuenta de Instagram (actividades de cuenta) |
| POST | `/api/sesiones/{id}/publicar` | Alumnado | Publicar el post; Galena escribe los comentarios de los seguidores (actividades de comunidad) |
| POST | `/api/sesiones/{id}/responder` | Alumnado | Responder a un comentario; Galena contesta como ese seguidor |
| POST | `/api/copias` | Profesorado | Hacer una copia de seguridad en el momento |

## Próximos pasos sugeridos

- Mostrar el consejo de Galena mientras se escribe (streaming): con IA local es lo que más mejoraría la sensación de espera.
- Empaquetar un instalador de Windows (.exe) que incluya Python, para no tener que instalarlo aparte.
- Migraciones de base de datos con Alembic en lugar de `create_all`, antes de publicar versiones que cambien las tablas.
- HTTPS en la red local para un uso amplio (ahora las contraseñas viajan sin cifrar por la wifi).
- Exportar las notas a CSV para pasarlas al cuaderno del profesorado.
- Integración con Aules mediante LTI, para que el alumnado entre desde el aula virtual sin otro código.
- Entregas con capturas de pantalla del perfil y de las publicaciones, usando la entrada de imágenes del modelo.
