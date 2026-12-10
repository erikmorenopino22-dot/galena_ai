# Instalar Galena en un ordenador del centro

Esta guía es para cualquier persona del centro, sin conocimientos técnicos. Galena se instala en **un solo ordenador**, que hace de servidor. El alumnado y el profesorado lo usan desde el navegador de sus propios equipos, tablets o móviles, siempre que estén conectados a la **misma red** (la wifi o la red del aula).

Galena tiene **su propia IA**, que se crea en ese ordenador y funciona dentro de él: **no depende de ninguna IA comercial, no necesita internet para usarse, no tiene coste por uso y las conversaciones no salen del centro.** Solo hace falta internet la primera vez, para descargar los programas y el modelo abierto sobre el que se construye. Cómo es esa IA y cómo entrenarla con los datos del centro se explica en `ENTRENAR_IA.md`.

## Qué ordenador hace falta

La IA es lo que más recursos consume. Elige el modelo según el equipo:

| Equipo | Modelo recomendado | Para cuánta gente a la vez |
|---|---|---|
| Sin tarjeta gráfica, 16 GB de RAM | `gemma4:e4b` (o `gemma3:4b`, aún más ligero) | 2 o 3 personas. Respuestas de 10 a 30 segundos |
| Tarjeta gráfica con 12 a 16 GB, o Mac con chip M y 16 GB o más | `gemma4:12b` (el que viene por defecto) | Un grupo entero, con alguna espera |
| Tarjeta gráfica con 24 GB | `gemma4:26b` | Un grupo entero, con la mejor calidad y la mayor velocidad |

`gemma4:26b` es la mejor opción si el equipo tiene memoria de sobra en la tarjeta: es un modelo «de expertos» que solo usa 4.000 de sus 26.000 millones de parámetros por cada palabra, así que piensa con la calidad de uno grande y responde casi tan deprisa como uno pequeño. Ocupa unos 18 GB y **tiene que caber entero en la memoria de la tarjeta**: si no cabe, se reparte con el procesador y se vuelve muy lento. Hace falta una versión reciente de Ollama (actualízalo desde https://ollama.com/download).

Si el ordenador tiene tarjeta gráfica NVIDIA y usabas un modelo `gemma3`, Galena te propondrá una sola vez, al abrirse, cambiar al `gemma4` que cabe en ella.

Además, unos 20 GB libres en el disco (13 GB con el modelo por defecto, más margen para copias y datos).

Antes de usarlo con una clase entera, mide si el equipo aguanta con la **prueba de carga** (ver *Comprobar que el equipo aguanta una clase*).

Para cambiar de modelo, abre el archivo `.env` de la carpeta de Galena con el Bloc de notas y cambia la línea `IA_MODELO_BASE`. La próxima vez que lo abras, se descargará y la IA de Galena se reconstruirá sobre él.

> **¿Servidor del centro con Docker?** Sigue [DESPLIEGUE_DOCKER.md](DESPLIEGUE_DOCKER.md) en lugar de esta guía.

## Instalación (solo la primera vez)

**1. Instala Ollama**, el motor libre que ejecuta la IA en el equipo. Descárgalo de https://ollama.com/download e instálalo como cualquier otro programa. En Linux (por ejemplo LliureX) se instala escribiendo en una terminal:

```
curl -fsSL https://ollama.com/install.sh | sh
```

**2. Instala Python** (3.10 o más reciente) si el equipo no lo tiene.

- **Windows:** descárgalo de https://www.python.org/downloads/. En la primera pantalla del instalador, **marca la casilla "Add python.exe to PATH"**.
- **Mac:** descárgalo de la misma página.
- **Linux / LliureX:** escribe `sudo apt install python3 python3-venv`.

**3. Descomprime la carpeta de Galena** donde quieras, por ejemplo en Documentos.

**4. Ábrelo:**

- **Windows:** doble clic en `Iniciar Galena.bat`.
- **Mac:** doble clic en `Iniciar Galena.command`. Si el Mac no te deja, haz clic derecho sobre el archivo y elige *Abrir*.
- **Linux:** abre una terminal en la carpeta y escribe `./iniciar.sh`.

La primera vez tarda bastante, porque instala lo necesario, descarga el modelo abierto de base (varios GB) y crea sobre él la IA de Galena. Las siguientes veces arranca en unos segundos.

**5. Crea la cuenta del profesorado.** Cuando termina, se abre el navegador con la pantalla *Configura Galena*. Te pide un **código de configuración** que aparece en la ventana negra (y en el archivo `CODIGO_CONFIGURACION.txt` de la carpeta). Escríbelo junto con tu nombre, tu correo y una contraseña. Ese código solo sirve una vez.

Si Windows pregunta si quieres permitir el acceso a la red, elige **Permitir** en **redes privadas**. Si no, el alumnado no podrá conectarse.

## Actividades

- **Evaluación de tu cuenta de Instagram:** Galena lee la cuenta real del alumno y la puntúa con la rúbrica de Spain Skills (nota sobre 10 y puntos a mejorar).
- **Responde a tu comunidad:** el alumno pega el enlace de una de sus publicaciones; Galena la lee y escribe el comentario de un seguidor con dudas, que contesta según lo que le responda el alumno. Al final Galena valora cómo ha atendido sus dudas.

Las dos leen Instagram, así que el ordenador de Galena necesita internet y la sesión de Instagram del centro.

### Conectar Galena con Instagram

La actividad de Galena lee la cuenta real del alumno desde Instagram. Para que funcione, hay que conectar Galena con Instagram una vez y el ordenador necesita internet. Los pasos están en `CONECTAR_INSTAGRAM.md`. Desde *Actividades y rúbricas* se pueden cambiar sus criterios y crear otras actividades.

Al valorar, Galena explica cada criterio paso a paso (qué ha mirado, qué ha encontrado, por qué pone esa puntuación y cómo mejorarlo). Después propone a cada alumno, como mucho, 3 **actividades de mejora** según lo que no haya logrado: reescribir la biografía, planificar un mes de publicaciones, el guion de un reel… Vienen 6 preparadas y se editan en *Actividades y rúbricas*, en el apartado *Actividades de mejora*. Para crear otra, al crear una actividad elige «Sí, de mejora de…» y marca los criterios que trabaja.

## Uso diario

1. Enciende el ordenador servidor y abre Galena con doble clic. **No cierres la ventana negra** mientras se use: es el servidor.
2. En la pestaña *Grupos* verás la **dirección para el alumnado**, del estilo `http://192.168.1.25:8000`. Escríbela en la pizarra.
3. Crea un grupo para cada clase. Cada grupo tiene un código de 6 caracteres.
4. El alumnado abre esa dirección en su navegador, elige *Soy alumno/a* y entra con el código del grupo, un alias y un PIN que elige la primera vez.
5. Para dar acceso a otro profesor o profesora, en *Grupos*, abajo, pulsa *Dar acceso a otra profesora o profesor*.

## Si algo no funciona

**El alumnado no puede abrir la dirección.** Comprueba que están en la misma red que el ordenador servidor. Algunas wifis de centros aíslan los dispositivos entre sí: si es el caso, pide al coordinador TIC que permita las conexiones al puerto 8000 de ese equipo, o conecta el servidor por cable a la red del aula. Revisa también el cortafuegos de Windows (permitir Python en redes privadas).

**La dirección cambia de un día para otro.** El router asigna la dirección del servidor. Pide al coordinador TIC que le reserve una fija.

**"La IA de Galena no está en marcha".** Cierra Galena y vuelve a abrirla con el lanzador. Si sigue igual, abre Ollama desde el menú de aplicaciones.

**Las respuestas tardan mucho.** El equipo va justo para el modelo o hay mucha gente a la vez. Prueba con `gemma4:e4b` o `gemma3:4b`, o usa un equipo con tarjeta gráfica.

**"El puerto 8000 ya está en uso".** Galena ya está abierta en otra ventana. Si no, cambia `PUERTO` en el archivo `.env`.

**Alguien ha olvidado su PIN.** En *Grupos* > *Ver alumnado* puedes ponerle uno nuevo.

## Comprobar que el equipo aguanta una clase

Con Galena abierta, abre una terminal en su carpeta y escribe (con tu correo de profesor):

```
.venv\Scripts\python -m scripts.prueba_carga --email tu@correo.es --enlace https://www.instagram.com/una_cuenta/ --publicacion https://www.instagram.com/p/XXXXXXXXXXX/      (Windows)
```

(En Linux / Mac, `.venv/bin/python` en lugar de `.venv\Scripts\python`.) Simula a 25 alumnos haciendo las actividades a la vez durante unos minutos, con esa cuenta y esa publicación, en un grupo temporal que se borra solo al terminar. El resultado dice **BIEN**, **ACEPTABLE** o **INSUFICIENTE** para las respuestas del seguidor y para la valoración, y se guarda en un archivo `prueba_carga_….txt`. Para otro tamaño de grupo, añade `--alumnos 15`. Hazla fuera del horario de clase: durante la prueba el servidor va cargado.

## Copias de seguridad y actualizaciones

Todo lo importante (cuentas, grupos, actividades y entregas) está en el archivo **`galena.db`**. Galena hace **una copia automática al día** mientras está abierto, en la carpeta `copias`, y conserva las 30 más recientes. En la pestaña *Grupos* se ve la fecha de la última copia y hay un botón para hacer una en el momento.

Esas copias están en el mismo ordenador: si el disco se estropea, se pierden con él. Copia la carpeta `copias` a otro sitio de vez en cuando (un disco externo o una unidad de red del centro), o cambia `COPIAS_CARPETA` en `.env` para que se guarden directamente en otro disco.

**Para recuperar una copia:** cierra Galena, renombra `galena.db` (por si acaso), copia el archivo de la copia que quieras a la carpeta de Galena con el nombre `galena.db` y vuelve a abrirlo.

**Al acabar el curso**, cierra cada grupo y pulsa *Eliminar grupo y sus datos*: borra el alumnado y todas sus prácticas. Ten en cuenta que siguen existiendo en las copias de seguridad hasta que estas se renuevan (30 días por defecto).

Para actualizar a una versión nueva, sustituye los archivos de la carpeta **pero conserva `galena.db` y `.env`**. Si la versión nueva cambia las librerías, borra la carpeta `.venv` y se reinstalarán solas al abrirlo.

## Calidad de la IA local

Un modelo que cabe en un ordenador normal es menos preciso que los grandes modelos en la nube. En la práctica:

- Entiende bien las entregas en castellano. En valenciano funciona, pero con más errores.
- La valoración automática es más irregular. Por eso es solo una propuesta y la nota siempre la pone el profesorado: revisa las entregas antes de dar la nota por buena.
- Las actividades y sus indicaciones para Galena deben revisarlas docentes del ciclo antes de publicarlas.

La forma de mejorarla es entrenarla con las prácticas que el profesorado ya ha revisado, o usar un modelo base más grande si el equipo lo permite. Ambas cosas se explican en `ENTRENAR_IA.md`.
