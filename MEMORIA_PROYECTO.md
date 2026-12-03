# Memoria del Proyecto

## 1. Identificación y resumen ejecutivo

- **Título del proyecto:** Galena, la IA del ciclo de Farmacia y Parafarmacia
- **Autor/es:** Erik Moreno Pino
- **Fecha de entrega:** 27/11/2026
- **Proyecto base seleccionado:** Ninguna plantilla: proyecto propio partiendo de cero, con Python (FastAPI) en lugar de Next.js
- **Motivo de elección:** El centro necesitaba una IA que funcionara en un ordenador propio y sin conexión, con un modelo abierto (Ollama). Eso encaja mejor con un servidor en Python que con las plantillas web, que dependen de servicios en la nube.
- **Repositorio Git:** https://github.com/erikmorenopino22-dot/galena_ai
- **URL de despliegue:** Solo ejecución local. Se instala en un ordenador del centro y se usa desde el navegador de los equipos de la misma red.

### Resumen del proyecto

Galena es una aplicación web con inteligencia artificial para el ciclo de **Técnico en Farmacia y Parafarmacia** del CIPFP Ausiàs March. El alumnado aprende a gestionar el Instagram de una farmacia. Galena entra en la cuenta pública del alumno, lee el perfil y las últimas publicaciones, **mira las imágenes** y la valora con una **rúbrica que el profesorado puede personalizar**. En cada criterio explica qué ha mirado, qué ha encontrado, por qué pone esa nota y cómo mejorarlo. Después le propone **actividades de mejora** según lo que no haya conseguido. También tiene una actividad en la que Galena **hace de seguidores** que comentan una publicación del alumno y le contestan según lo que responda.

Va dirigida al alumnado y al profesorado del ciclo. Su propuesta principal es que la IA es **propia del centro y funciona sin depender de ninguna IA comercial**: usa un modelo abierto (gemma3) que se ejecuta en el propio ordenador con Ollama. No tiene coste por uso y los trabajos no salen del centro. Es **inclusiva**: tiene ajustes de lectura (tamaño, tipografía de alta legibilidad, espaciado, voz y dictado), el alumnado entra sin correo (código de grupo, alias y PIN) y **la nota final la pone siempre el profesorado**.

## 2. Punto de partida y arquitectura técnica

### 2.1 Evolución respecto al proyecto base

- **Qué se mantiene del proyecto base:** no se partió de una plantilla. El proyecto empezó como **«Mostrador»**, un simulador de atención al cliente en el mostrador de una farmacia: chat con un cliente simulado por IA y rúbrica del profesorado. A partir de ahí evolucionó:
  1. El profesorado pidió evaluar el Instagram de la farmacia con su rúbrica. La aplicación se rehízo para eso y pasó a llamarse **Galena**, manteniendo el acceso de profesorado y alumnado.
  2. Se eliminaron las actividades antiguas y se añadió la evaluación de la cuenta real.
  3. Después se añadieron el razonamiento paso a paso, las actividades de mejora, la actividad de comunidad, el rediseño visual y la lectura de Instagram con navegador.
- **Dependencias y servicios añadidos:**

| Dependencia / Servicio | Uso en el proyecto | Por qué se eligió |
| --- | --- | --- |
| FastAPI + Uvicorn | API REST y servidor de la web | Sencillo, rápido y con validación automática de datos |
| SQLAlchemy 2 + SQLite | Persistencia (profesorado, grupos, actividades, entregas) | Un solo archivo, sin instalar un servidor de base de datos en el centro |
| Pydantic / pydantic-settings | Validación de las peticiones y configuración desde `.env` | Tipado y mensajes de error claros |
| PyJWT + scrypt (hashlib) | Sesiones con token y contraseñas/PIN cifrados | Sin dependencias externas; scrypt viene con Python |
| Ollama + gemma3 (4b/12b) | IA propia «galena»: valoración, seguidor simulado y lectura de imágenes | Modelo abierto que funciona en local, admite imágenes y salida JSON con esquema |
| httpx | Llamadas a Ollama y a la API de Meta | Cliente HTTP moderno, fácil de simular en las pruebas |
| Playwright + Chromium | Leer Instagram con un navegador y la sesión del centro | Gratuito y local; la web carga los datos que ve una persona |
| Pillow | Reducir las imágenes antes de mandarlas a la IA | Menos memoria y más rapidez en un ordenador sin tarjeta gráfica |
| JavaScript sin framework | Interfaz web (una sola página) | Sin compilación: se copia la carpeta y funciona |
| pytest | Pruebas automatizadas | Estándar en Python |

### 2.2 Estructura relevante del proyecto

- `app/main.py`: arranque de FastAPI. Sirve la web y evita que el navegador guarde versiones antiguas en caché.
- `app/routers/`: endpoints de la API.
  - `auth.py`: entrada de profesorado y alumnado.
  - `grupos.py`.
  - `casos.py`: actividades y rúbricas.
  - `sesiones.py`: prácticas. Guarda el borrador, lee la publicación, hace de seguidor, entrega, recoge la nota del profesorado y descarga el Excel de resultados.
  - `instagram.py`: estado de la conexión con Instagram.
  - `inicio.py`: configuración inicial y carga de actividades.
- `app/prompts.py`: todos los textos que se envían a la IA y los esquemas JSON de sus respuestas.
- `app/llm.py`: cliente de Ollama, con reintentos y errores claros, y una IA simulada para las pruebas.
- `app/ia_propia.py`: crea en Ollama el modelo «galena» con su identidad.
- `app/instagram.py` / `app/instagram_web.py`: lectura de cuentas (API de Meta, desactivada, o navegador con Playwright), ficha de la cuenta y cifras calculadas.
- `app/valoracion.py`: describe las imágenes por lotes y convierte la respuesta de la IA en una valoración criterio por criterio.
- `app/models.py`, `app/db.py`: tablas y migraciones.
- `app/security.py`, `app/deps.py`, `app/limites.py`: tokens, cifrado, permisos por rol y límites de uso.
- `app/copias.py`: copias de seguridad automáticas.
- `static/`: `index.html` (estilos), `app.js` (interfaz) y fuentes de lectura fácil incluidas.
- `seed/casos.json`: actividades y rúbricas iniciales.
- `scripts/`: crear profesorado, conectar Instagram, datos de prueba, prueba de carga y exportar datos para entrenar la IA.
- `tests/`: pruebas automatizadas.
- `iniciar.py` y `Iniciar Galena.bat`: lanzador. Instala, arranca Ollama, crea la IA y abre el navegador.

### 2.3 Modelo de datos y flujo de información

Los datos se guardan en **SQLite** (`galena.db`) con estas tablas:
- `profesores`: usuario (o correo) y contraseña cifrada.
- `grupos`: nombre, código y si está activo.
- `alumnos`: alias y PIN cifrado. No se guarda nada más del alumnado.
- `casos`: actividades. La rúbrica va en JSON, junto con el tipo (`entrega`, `cuenta` o `comunidad`) y, en las de mejora, su enlace con la actividad que mejoran (`mejora_de`).
- `sesiones`: prácticas. Guardan en JSON la entrega, la cuenta leída, la conversación con los seguidores y el motivo de la mejora, además de la propuesta de la IA y la nota del profesorado.
- `ajustes`: configuración de Instagram y control de migraciones.

Las preferencias de lectura se guardan solo en el `localStorage` del navegador de cada alumno.

**Flujo:**
1. El navegador llama a la API REST (`/api/...`) con un token JWT.
2. FastAPI comprueba el rol y lee o escribe en SQLite.
3. Para la IA, el servidor llama a Ollama en `localhost:11434`. Le manda el prompt con la rúbrica y un **esquema JSON** que la respuesta tiene que cumplir. Las imágenes van en base64.
4. Para Instagram, el servidor abre Chromium sin ventana con la sesión guardada del centro (`instagram_sesion/`). Recoge los datos que carga la propia web y descarga las imágenes de las 4 publicaciones más recientes.
5. Las imágenes solo están en memoria: se guarda únicamente la descripción que hace Galena.

## 3. Funcionalidades implementadas (alcance real)

| # | Funcionalidad | Estado | Descripción breve del flujo |
| --- | --- | --- | --- |
| 1 | Acceso de profesorado y alumnado | Completa | Profesorado con usuario y contraseña. Alumnado con código de grupo, alias y un PIN que elige la primera vez. Bloqueo de 10 minutos tras varios intentos fallidos. |
| 2 | Gestión de grupos | Completa | Crear grupos con código, ver alumnado, cambiar PIN, cerrar y eliminar con todos sus datos. |
| 3 | Actividades y rúbricas personalizables | Completa | Editor de título, instrucciones, criterios con puntos y bloque, criterios que valora solo la profesora, indicaciones para la IA, tipo, publicar u ocultar. |
| 4 | Evaluación de la cuenta de Instagram | Parcial | El alumno pega el enlace y recibe su puntuación con la rúbrica de Spain Skills (25 criterios Sí/No en 4 bloques, nota sobre 10) y los puntos a mejorar, sin ver lo que ha leído Galena. Probada de principio a fin con un **Instagram simulado** en local y Chromium real. Falta validarla con el Instagram real, que cambia su web con frecuencia. |
| 5 | Lectura de imágenes por la IA | Completa (con IA simulada en las pruebas) | Gemma3 describe las imágenes por lotes de 2 y la descripción entra en la ficha. De los reels solo ve la portada. |
| 6 | Razonamiento paso a paso | Completa | Por cada criterio: qué ha mirado, qué ha encontrado, por qué se cumple o no y cómo mejorarlo. La profesora ve el razonamiento; el alumno, la mejora. |
| 7 | Actividades de mejora | Completa | Tras valorar la cuenta, crea hasta 3 actividades según los criterios no logrados. Son 6 actividades editables. |
| 8 | «Responde a tu comunidad» | Parcial | El alumno pega el enlace de su publicación; la IA la lee, escribe el comentario de un seguidor con dudas y contesta a sus respuestas. Después lo valora con una rúbrica de 8 criterios. Falta probar la lectura de publicaciones con el Instagram real. |
| 9 | Resultados en Excel | Completa | La profesora descarga las entregas: hoja resumen con la nota por bloques y una hoja por alumno con la rúbrica Sí/No y fórmulas, al estilo de la grilla de evaluación. |
| 10 | Revisión y nota del profesorado | Completa | Ve la puntuación simplificada de cada entrega, lo leído y la propuesta de la IA, y marca Sí/No en cada criterio con un comentario. |
| 11 | Accesibilidad | Completa | Tamaño de letra, tipografías de lectura fácil, espaciado, modo oscuro, voz y dictado (según el navegador). |
| 12 | Copias de seguridad | Completa | Copia diaria automática con comprobación de integridad y botón manual. |
| 13 | Lectura con la API oficial de Meta | Simulada (desactivada) | El código existe y tiene pruebas con Meta simulado, pero nunca se ha probado con Meta real: el registro de desarrollador se bloqueó por la verificación por SMS. Se quitó de la interfaz. |
| 14 | Entrenar la IA con las notas del centro | Parcial | El script exporta los datos de entrenamiento; el ajuste fino no se ha hecho. |

### Evidencias visuales (capturas)

Capturas tomadas con datos de prueba, IA simulada e Instagram simulado. Por eso los textos de Galena dicen «simulada».

![Pantalla de entrada](capturas/cap1_entrada.png)
*Captura 1. Pantalla de entrada (vista principal).*

![Estado vacío](capturas/cap2_vacio.png)
*Captura 2. Estado vacío: el alumno aún no ha empezado ninguna actividad.*

![Error de validación](capturas/cap3_validacion.png)
*Captura 3. Mensaje de error: la cuenta del enlace no existe.*

![Puntuación del alumno](capturas/cap4_valoracion.png)
*Captura 4. Lo que ve el alumno: su puntuación por bloques de la rúbrica y los puntos a mejorar.*

![Comunidad](capturas/cap5_comunidad.png)
*Captura 5. Actividad de comunidad: Galena lee la publicación del alumno y un seguidor le plantea sus dudas.*

![Revisar entregas](capturas/cap6_editor.png)
*Captura 6. Revisión del profesorado: puntuación simplificada de cada entrega y descarga en Excel.*

## 4. Flujo de trabajo y uso de herramientas de IA

### 4.1 Herramientas y modelos utilizados

| Herramienta / Modelo | Fases en las que se usó | Valoración de utilidad |
| --- | --- | --- |
| Claude (Anthropic) en claude.ai, con terminal en la nube, navegador para pruebas y conexión con mi PC | Todas: arquitectura, backend, interfaz, pruebas, instalación en mi ordenador, documentación y subida a GitHub | Muy útil para avanzar rápido y probar cada cambio. Exigió supervisión: varias veces entendió mal lo que pedía o hizo cosas que tuve que corregir (epígrafe 5). |
| Ollama + gemma3:4b | No es herramienta de desarrollo: es el motor de IA de la aplicación. Lo usé para probar Galena en mi ordenador | Permite tener IA sin coste y sin internet. Es más lenta y menos precisa que un modelo grande, sobre todo sin tarjeta gráfica. |
| Propuesta de un compañero del equipo | Idea de leer Instagram con Playwright y la sesión del centro, en lugar de la API de Meta | Desbloqueó la parte de Instagram cuando Meta no dejaba registrarse. |

### 4.2 Estrategia de trabajo y contexto

**Cómo dividí el trabajo.** Trabajé por hitos, pidiendo una cosa cada vez y probándola antes de seguir:

1. Chat con rúbrica y backend.
2. Instalación local con IA propia.
3. Despliegue en una carpeta del Escritorio.
4. Cambio a Instagram y nuevo nombre.
5. Evaluación de la cuenta.
6. Limpieza de actividades.
7. Razonamiento y actividades de mejora.
8. Actividad de comunidad.
9. Rediseño.
10. Lectura con navegador.
11. Rúbrica intermedia y evaluador.
12. GitHub y memoria.
13. Rúbrica de Spain Skills, resultados en Excel y nueva actividad de comunidad (se quitan los consejos y el evaluador).

**El contexto que di a la IA:**
- Los requisitos del centro: inclusiva, local, una IA propia que no fuera Claude, y no cambiar cómo se entra.
- La rúbrica que me pasaron las profesoras.
- Capturas de pantalla de errores.
- Mis decisiones, contestando las preguntas de opciones que me hacía.

Cada hito terminaba con pruebas automatizadas, un ensayo con una copia de mi base de datos real y la instalación en mi ordenador.

**Ejemplos reales de prompts clave:**

**Ejemplo 1: añadir la evaluación de Instagram.**
> «quiero que añadas una funcion que sea evaluar la cuenta de instagram con un link de la cuenta que tiene que ser publica que se evalue a traves de una rubica personalizable»

La IA me preguntó cómo leer la cuenta. Elegí la API oficial de Meta y que el alumno entregara su enlace. En la siguiente iteración, al pulsar «Comprobar mi cuenta» no pasaba nada visible y tuve que mandarle una captura. Además, la API de Meta exigía registrarse como desarrollador y eso se bloqueó con el SMS. Más adelante cambiamos a leer con navegador.

**Ejemplo 2: actividades donde la IA intervenga.**
> «quiero que se añadan mas actividades dependiendo de la evaluacion de la ia galena, ya sea un post o lo que sea pero que la intervenga para puntuar y pensar»

La IA propuso actividades de mejora según los criterios fallidos y que se viera su razonamiento paso a paso; elegí ambas. Pero la nueva actividad que añadió era un formulario de 6 apartados. La rechacé: *«no quiero que sea la actividad un formulario que sea especial sobre que una ia tenga que intervenir»*. Entonces elegí que la IA hiciera de seguidores que comentan y contestan.

**Ejemplo 3: leer Instagram sin la API de Meta.**
Le pasé el prompt de mi compañero (Playwright con sesión persistente, sin saltarse CAPTCHA ni bloqueos, y análisis de imágenes con Ollama). La IA me avisó de los riesgos:
- Las condiciones de Instagram.
- La posible pérdida de la cuenta.
- La protección de datos.

Me propuso usar capturas de pantalla. Le respondí que lo que queríamos era que la IA accediera sola a la cuenta. Lo implementó con límites: una lectura cada vez, reutilizar cada cuenta durante 30 minutos y detenerse si Instagram pide verificar.

## 5. Control crítico: fallos de la IA y decisiones propias

**Caso 1: la conversación con los seguidores no se guardaba.**
- **Qué falló:** en la actividad de comunidad, después de que un seguidor quedara satisfecho, el alumno podía seguir respondiéndole. El estado «conversación cerrada» no llegaba a la base de datos.
- **Cómo se detectó:** una prueba automatizada esperaba un error 409 al responder a una conversación cerrada y recibía 200.
- **Causa raíz:** el código leía el JSON de la sesión, lo modificaba en el sitio y lo volvía a asignar. SQLAlchemy comparó el valor nuevo con el «antiguo», que ya estaba modificado porque era el mismo objeto. Como los vio iguales, no guardó nada.
- **Solución:** trabajar sobre una copia profunda.

```python
# Antes
return {k: v for k, v in m.items() if k != "r"}
# Después
return copy.deepcopy({k: v for k, v in m.items() if k != "r"})
```

**Caso 2: una prueba que pasaba por el motivo equivocado.**
- **Qué falló:** la IA simulada que se usa en las pruebas decidía si el seguidor quedaba satisfecho buscando «pasar por la farmacia» en el prompt. Pero esa frase estaba también en las **instrucciones** del propio prompt, así que siempre lo daba por satisfecho. La primera prueba pasaba sin estar comprobando nada.
- **Cómo se detectó:** al añadir el caso contrario (una respuesta mala), el seguidor también quedaba satisfecho y la prueba falló.
- **Solución:** la IA simulada mira solo el trozo de la conversación (entre «Conversación hasta ahora» y «Cómo reaccionar»). Aprendí que una prueba en verde no garantiza que compruebe lo que creo.

**Caso 3: un nombre de función tapado por un parámetro.**
- **Qué falló:** al mover la función `mirar_imagenes` a un módulo común, la IA la importó con el mismo nombre que un parámetro booleano de `_leer_cuenta(..., mirar_imagenes=False)`. Dentro de la función, `mirar_imagenes(datos, imagenes)` llamaba al booleano.
- **Cómo se detectó:** las pruebas fallaron con `TypeError: 'bool' object is not callable`.
- **Solución:** importar con otro nombre (`from ..valoracion import mirar_imagenes as describir_imagenes`) y pasar `pyflakes`.

**Caso 4: entender mal lo que se pedía (UX).**
La IA convirtió «una actividad donde la IA intervenga» en un formulario, que era justo lo contrario de lo que quería (epígrafe 4, ejemplo 2). Otros fallos de interfaz que detecté yo con capturas:
- Los errores se mostraban arriba de la página, fuera de la vista. Ahora salen en rojo junto a los botones.
- Tras el rediseño, las tarjetas de grupo perdieron el margen interior.
- La IA respondía a veces en inglés aunque le pedía español.

**Caso 5: despliegue con una versión antigua.**
- **Qué falló:** la herramienta de copia a mi ordenador entregó la versión anterior de `app.js`, aunque informó de que la había escrito.
- **Cómo se detectó:** comparando el `sha256` de cada archivo en mi PC con el original.
- **Solución:** copiar desde una ruta nueva y verificar siempre las sumas de comprobación después de desplegar.

**Decisiones y refactorizaciones propias:**
- **Mantener que la nota final la ponga el profesorado.** El Reglamento Europeo de IA considera de alto riesgo evaluar al alumnado de forma automática.
- **Quitar las actividades antiguas** y dejar solo las de Instagram.
- **Rechazar el formulario** y diseñar la actividad de comunidad.
- **Leer Instagram con navegador** tras valorar los riesgos.
- **Quitar de la interfaz la opción de la API de Meta,** que no se podía configurar.
- **Avisar solo cuando la sesión de Instagram se cierra,** sin mostrar la sesión abierta.
- **Refactorizaciones:**
  - Sacar a `app/valoracion.py` el código que compartían la entrega y el evaluador.
  - Cambiar un parámetro booleano `cuenta` por `tipo` (`entrega`, `cuenta`, `comunidad`).
  - Dejar Playwright como dependencia opcional, para que Galena arranque aunque falle su instalación.
  - Calcular en Python la frecuencia, el porcentaje de vídeos y la interacción, porque el modelo local se equivoca haciendo cuentas.

## 6. Validación, pruebas y calidad del código

### 6.1 Comprobaciones técnicas

- **Linter (lint):** `python -m pyflakes app scripts tests iniciar.py`. Pasa sin avisos. Antes avisaba de 3 importaciones o variables sin usar, que se eliminaron.
- **Compilación de producción (build):** no hay paso de compilación (Python y JavaScript sin framework). Se comprueba la sintaxis de la interfaz con `node --check static/app.js`, que pasa.
- **Tests automatizados:** `python -m pytest`. Son **42 pruebas, todas superadas**. En una instalación sin Playwright, las 2 que abren Chromium se omiten solas (*skipped*) y las otras 40 pasan. Queda un aviso de obsolescencia de la librería Starlette, ajeno al proyecto. Las pruebas cubren:
  - Primer arranque, entrada y permisos por rol.
  - Flujo completo de entrega y nota.
  - Actividades de mejora y actividad de comunidad.
  - Lectura de Instagram: analizador con los dos formatos de datos de la web y prueba **E2E con Chromium real contra un Instagram simulado** en local.
  - Imágenes, copias de seguridad, creación de la IA propia y caché.
  - Además, `scripts/prueba_carga.py` simula a 25 alumnos a la vez y mide los tiempos.

### 6.2 Pruebas funcionales realizadas

| Caso probado | Entrada / acción | Resultado esperado | Resultado obtenido |
| --- | --- | --- | --- |
| Caso feliz principal | Alumno entrega el enlace de una cuenta | Valoración con todos los criterios, razonamiento y actividades de mejora | OK (Instagram e IA simulados) |
| Formulario vacío | «Evaluar mi cuenta» sin enlace | «Pega primero el enlace.» | OK |
| Enlace no válido | Enlace de una cuenta inexistente | «La cuenta @… no existe. Revisa el enlace.» | OK |
| Sin permisos | Un alumno intenta crear una actividad | Rechazo 403 | OK |
| Credenciales erróneas | PIN o contraseña incorrectos | Error 401; tras varios intentos, bloqueo de 10 minutos | OK (el 401 con prueba automatizada; el bloqueo, revisado a mano) |
| Sesión de Instagram caducada | Instagram redirige al inicio de sesión | Aviso al alumno y aviso rojo en «Grupos» | OK (simulado) |
| Entregar sin terminar | Entregar la comunidad sin responder al seguidor | «Pulsa primero «Leer publicación» y responde al comentario.» | OK |
| Excel de resultados | Descargar las entregas | Hoja resumen y una hoja por alumno con Sí/No y nota por bloques | OK |
| Diseño en móvil | Pantallas a 390 px de ancho | Sin desplazamiento horizontal | OK (corregido un desborde) |
| Migración | Arrancar la versión nueva con una copia de la base de datos real | Grupos y entregas intactos y actividades nuevas cargadas | OK |
| Reproducibilidad | Clonar el repositorio en una carpeta vacía y seguir el epígrafe 7.3 | La web arranca, entran las cuentas de prueba y pasan las pruebas | OK (al hacerlo apareció un fallo: 2 pruebas dependían del `.env`. Se corrigió) |

### 6.3 Limitaciones y fallos conocidos

- **Instagram real.** La lectura con navegador no la he podido validar contra el Instagram real desde el entorno de desarrollo, que no tiene acceso a Instagram. Si Instagram cambia su web, habrá que ajustar el analizador.
- **Condiciones de uso.** Instagram no permite oficialmente leer su web de forma automática. La cuenta del centro puede recibir verificaciones o bloqueos.
- **Rendimiento.** En un ordenador sin tarjeta gráfica, una valoración con imágenes tarda 2 o 3 minutos y las peticiones hacen cola.
- **Calidad del modelo.** Gemma3:4b es menos preciso que los modelos grandes, sobre todo en valenciano.
- **Lo que no ve.** De los vídeos solo ve la portada, no el contenido.
- **Seguridad de la red.** Funciona por HTTP en la red local, sin HTTPS.
- **Límites en memoria.** Los límites de uso se reinician al cerrar Galena.
- **Migraciones.** Se hacen con código propio, no con Alembic.
- **API de Meta.** Nunca se ha probado con Meta real.

## 7. Guía de instalación, configuración y ejecución

### 7.1 Requisitos previos

- **Python 3.10 o superior.**
- **Ollama** (https://ollama.com) con el modelo `gemma3:4b`, que el lanzador descarga solo. Para probar sin IA no hace falta: se usa `LLM_PROVIDER=fake`.
- **Hardware recomendado:** 16 GB de RAM y unos 20 GB libres.
- **Sistema:** Windows 10/11, Linux o macOS. No hace falta Node.js.
- **Opcional, para leer Instagram:** Playwright y Chromium. Los instala `Conectar Instagram.bat`.

### 7.2 Variables de entorno

Existe `.env.example`. El lanzador crea `.env` a partir de él y genera un `SECRET_KEY` aleatorio. El `.env` no se sube a Git.

| Variable | Qué indica |
| --- | --- |
| `IA_MODELO_BASE` | Modelo abierto de base (`gemma3:4b`, `gemma3:12b`…) |
| `IA_NOMBRE` | Nombre de la IA propia que se crea en Ollama (`galena`) |
| `IA_CENTRO` | Nombre del centro |
| `LLM_PROVIDER` | `local` (Ollama) o `fake` (IA simulada para pruebas) |
| `OLLAMA_URL` | Dirección de Ollama (`http://localhost:11434`) |
| `PUERTO` | Puerto de la web (8000) |
| `DATABASE_URL` | Base de datos (`sqlite:///./galena.db`) |
| `SECRET_KEY` | Secreto para firmar las sesiones (aleatorio, al menos 32 caracteres) |
| `TOKEN_HORAS` | Duración de la sesión |
| `LIMITE_DIARIO_ALUMNO` | Llamadas a la IA por alumno y día |
| `COPIAS_CARPETA`, `COPIAS_HORAS`, `COPIAS_CONSERVAR` | Copias de seguridad |
| `INSTAGRAM_IMAGENES` | Imágenes que mira Galena por cuenta (0 = ninguna) |

### 7.3 Pasos para arrancar desde cero

**Prueba rápida, sin IA (unos 2 minutos):** se descarga o clona el repositorio, se abre una terminal en la carpeta y se ejecutan estos comandos (en Windows; en Linux o Mac, la activación es `source .venv/bin/activate` y la copia, `cp`):

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
copy .env.example .env
```

Después:
1. En `.env`, cambiar `LLM_PROVIDER=fake` y poner en `SECRET_KEY=` un texto largo cualquiera.
2. Crear los datos de prueba: `python -m scripts.datos_demo`
3. Arrancar la aplicación: `uvicorn app.main:app --port 8000` y abrir http://localhost:8000
4. Ejecutar las pruebas automatizadas: `python -m pytest`

**Uso real en el centro, con IA:**
1. Instalar Ollama y Python.
2. Doble clic en `Iniciar Galena.bat`.
3. Crear la cuenta de profesorado con el código de configuración que aparece en pantalla.
4. Para Instagram, ejecutar `Conectar Instagram.bat`.

Los detalles están en `GUIA_INSTALACION.md` y `CONECTAR_INSTAGRAM.md`.

### 7.4 Datos o credenciales de prueba

Se crean con `python -m scripts.datos_demo`.

- **URL local:** http://localhost:8000
- **Profesorado:** `demo@galena.test` | Contraseña: `galena-demo-2026`
- **Alumnado:** código de grupo `DEMO26` | alias `alumno-demo` | PIN `1234`

## 8. Conclusiones y valoración personal

- **Principales aprendizajes técnicos:**
  - Montar una API con FastAPI y SQLAlchemy.
  - Ejecutar un modelo de IA abierto en local con Ollama, y pedirle respuestas en JSON con un esquema para poder procesarlas.
  - Automatizar un navegador con Playwright.
  - Escribir pruebas automatizadas, incluida una E2E contra un servicio simulado.
  - Pensar en la accesibilidad y la privacidad desde el principio.
- **Balance del uso de herramientas de IA:**
  - **Dónde aceleró de verdad:** el backend, las pruebas, el rediseño y la documentación. Lo que me habría llevado semanas salió en días.
  - **Dónde exigió más supervisión:**
    - Entendió mal requisitos (el formulario).
    - Introdujo fallos que solo las pruebas detectaron.
    - Respondía en inglés.
    - Hubo que comprobar cada despliegue.
  - **Lo que he aprendido:** hay que pedir cosas concretas, probar cada cambio y no dar nada por bueno porque la IA diga que funciona.
- **Mejoras futuras:**
  - Validar la lectura con el Instagram real y hacerla más robusta.
  - Entrenar la IA con las notas reales del profesorado.
  - Mostrar las respuestas del seguidor mientras se escriben (streaming).
  - Añadir HTTPS en la red del centro.
  - Exportar las notas a CSV o a Aules.
  - Analizar fotogramas de los reels.
  - Crear un instalador `.exe` que incluya Python.
