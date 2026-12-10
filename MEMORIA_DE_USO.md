# Galena · Memoria de uso

Galena es la inteligencia artificial del ciclo de **Técnico en Farmacia y Parafarmacia** del CIPFP Ausiàs March (València). Sirve para que el alumnado aprenda a gestionar el Instagram de una farmacia. Galena revisa su trabajo, explica por qué pone cada nota, le propone cómo mejorar y deja la nota final en manos del profesorado.

Funciona en **un ordenador del centro**, con una IA propia que se ejecuta en ese equipo: no usa ninguna IA comercial, no tiene coste por uso y los trabajos del alumnado no salen del centro. Solo necesita internet para leer las cuentas de Instagram.

---

## 1. Qué se puede hacer con Galena

| Actividad | Qué hace el alumno | Qué hace Galena |
| --- | --- | --- |
| **Evaluación de tu cuenta de Instagram** | Pega el enlace de la cuenta de su farmacia y pulsa **Evaluar mi cuenta**. | Entra en la cuenta, lee el perfil, la foto de perfil y las últimas 12 publicaciones, mira las imágenes más recientes y la puntúa con la rúbrica de Spain Skills (4 bloques, nota sobre 10). Le enseña su puntuación y los puntos a mejorar. |
| **Responde a tu comunidad** | Pega el enlace de una de sus publicaciones y responde al seguidor. | Lee la publicación y escribe el comentario de un seguidor con dudas sobre ella. El seguidor contesta según lo que le diga el alumno. Al final valora cómo ha atendido sus dudas. |
| **Actividades de mejora** | Hace las que Galena le propone. | Después de valorar su cuenta, le propone hasta 3 actividades (reescribir la biografía, planificar un mes de publicaciones, el guion de un reel…) según lo que no haya conseguido. |

Cada criterio de la rúbrica es **Sí o No**, como en la grilla de evaluación. Galena explica a la profesora cada decisión paso a paso (**qué ha mirado, qué ha encontrado y por qué**) y al alumno le dice **cómo mejorar** lo que no cumple. Su valoración es solo una propuesta: **la nota la pone siempre la profesora o el profesor**. Lo que Galena no puede comprobar (el bloque de estadísticas, que solo ve el alumno en su cuenta) lo valora directamente la profesora.

---

## 2. Poner Galena en marcha

**Cada día de clase:**

1. Enciende el ordenador de Galena y haz doble clic en **`Abrir Galena.bat`** (en el Escritorio).
2. Se abre una **ventana negra**: no la cierres mientras se use Galena. Es el servidor.
3. Se abre el navegador con Galena. En la pestaña **Grupos** aparece la **dirección para el alumnado** (del estilo `http://192.168.1.25:8000`). Escríbela en la pizarra.

El alumnado la abre en el navegador de su ordenador, tablet o móvil, conectado a la **misma red** que el ordenador de Galena.

La instalación desde cero está en [GUIA_INSTALACION.md](GUIA_INSTALACION.md).

---

## 3. Uso por parte del profesorado

### Entrar
Pulsa **Soy profesor/a** y entra con tu **usuario** y tu contraseña (si tu cuenta se creó con un correo, el usuario es ese correo). Si se te olvida la contraseña, en la carpeta de Galena se puede poner una nueva con:
```
.venv\Scripts\python -m scripts.crear_profesor tu@correo.es "Tu nombre"
```

### Pestaña «Grupos»
- **Crear un grupo** para cada clase (por ejemplo, «1º Farmacia A»). Galena genera un **código de 6 letras**: dáselo al alumnado.
- **Ver alumnado**: lista de alumnos y botón para cambiar el PIN de quien lo haya olvidado.
- **Cerrar grupo**: nadie más puede entrar con ese código. Un grupo cerrado se puede eliminar con todos sus datos al acabar el curso.
- **Instagram**: si aparece el aviso rojo *«La sesión de Instagram de Galena está cerrada»*, Galena no puede leer las cuentas: mira el apartado 5.
- **Copias de seguridad**: Galena hace una al día sola; también hay un botón para hacerla en el momento.
- **Dar acceso a otra profesora o profesor**, al final de la página.

### Pestaña «Actividades y rúbricas»
- Cada actividad muestra su tipo en una franja de color con un dibujo: cuenta de Instagram, comunidad (Galena hace de seguidores), trabajo escrito o actividad de mejora.
- **Editar**: cambiar el título, las instrucciones, los criterios de la rúbrica (con sus puntos y su **bloque**) y las **indicaciones para Galena** (cómo debe puntuar; el alumnado no las ve). Si un criterio no lo puede comprobar Galena, marca **«Lo valora la profesora»**.
- **Publicar u ocultar** una actividad para el alumnado.
- La evaluación de la cuenta usa la **rúbrica de Spain Skills**: 25 criterios en 4 bloques de 2,5 puntos (pasos esenciales de la cuenta, post de dermocosmética, estadísticas y perfil top). La de «Responde a tu comunidad» tiene 8 criterios de 1,25 puntos.
- **Crear una actividad de mejora**: al crear una actividad, elige «Sí, de mejora de…» y marca los criterios que trabaja.

### Pestaña «Revisar entregas»
1. Filtra por grupo o por estado (*entregadas*, *revisadas*).
2. En la columna **Puntuación** ves la nota de cada entrega sobre 10, con una barrita por bloque. Pone «Galena» mientras es su propuesta y «Nota final» cuando ya la has revisado.
3. Pulsa **Revisar**: ves lo que leyó Galena de la cuenta (o la conversación con el seguidor) y su **propuesta** con el razonamiento de cada criterio.
4. Marca **Sí o No** en cada criterio (vienen marcados como propone Galena, también los de estadísticas, que valora a partir de lo que escribe el alumno; no puede comprobar que sea cierto, así que conviene echarles un vistazo), escribe un comentario y guarda. El alumno verá **«Nota de tu profesora»**.
5. **Descargar Excel**: descarga las entregas del grupo y estado elegidos. Trae una hoja **Resumen** con la nota por bloques de cada alumno y una hoja por alumno con la rúbrica al estilo de la grilla: Sí/No en cada criterio, sus puntos y la nota. Si cambias un Sí/No en el Excel, la nota se recalcula sola.

---

## 4. Uso por parte del alumnado

### Entrar
Pulsa **Soy alumno/a** y escribe el **código del grupo**, un **alias** (mejor que no sea el nombre completo) y un **PIN** de 4 a 8 números que eliges la primera vez. Recuerda el PIN: es tu contraseña.

### Hacer una actividad
- **Evaluación de tu cuenta**: pega el enlace de tu cuenta de Instagram (tiene que ser **pública**) y pulsa **Evaluar mi cuenta**. Galena tarda 2 o 3 minutos. Cuando mejores tu cuenta, puedes volver a evaluarla.
- **Responde a tu comunidad**: pega el enlace de una de tus publicaciones y pulsa **Leer publicación**. Un seguidor te escribirá un comentario con dudas: respóndele como lo haría la farmacia. Cuando las hayas resuelto, **Entregar** (dos veces, para confirmar).
- Lo que escribes **se guarda solo**: puedes volver otro día y seguir.

### Después de entregar
- Verás **tu puntuación** sobre 10, por bloques, y la lista de **puntos a mejorar** con lo que tienes que hacer en cada uno. No verás lo que Galena ha leído de tu cuenta.
- Si algo no estaba logrado, Galena te propone **actividades de mejora**. Las tienes debajo de la nota y arriba en *Actividades*.
- Cuando la profesora la revise, verás su **nota** en *Mis entregas*.

### Ajustes de lectura
El botón **Aa Ajustes de lectura** (arriba a la derecha) permite agrandar la letra, elegir un tipo de letra de *alta legibilidad* o de *lectura fácil*, dar más espacio entre líneas y letras, cambiar el idioma de Galena (castellano o valenciano) y que lea en voz alta sus consejos. En las actividades también puedes **escuchar** los textos (🔊) y **dictar** en lugar de escribir (🎤), si el navegador lo permite. Estos ajustes solo se guardan en tu navegador.

---

## 5. Conectar Galena con Instagram

Galena lee las cuentas con un navegador y la sesión de una **cuenta de Instagram del centro creada solo para Galena** (no uses una personal: Instagram puede pedir verificaciones o bloquearla).

1. En la carpeta de Galena, doble clic en **`Conectar Instagram.bat`**.
2. Se abre Instagram: **inicia sesión a mano** con la cuenta del centro. Galena no ve ni guarda la contraseña.
3. Cuando veas la página de inicio de Instagram, vuelve a la ventana negra y escribe el nombre de esa cuenta.

Cuando la sesión se cierre o caduque, Galena lo avisará en **Grupos > Instagram** y al alumnado. Repite estos pasos. Más detalles en [CONECTAR_INSTAGRAM.md](CONECTAR_INSTAGRAM.md).

---

## 6. Problemas frecuentes

| Problema | Qué hacer |
| --- | --- |
| El alumnado no puede abrir la dirección | Que estén en la misma red que el ordenador de Galena. Si la wifi del centro aísla los equipos, pedir al coordinador TIC que permita el puerto 8000. |
| «La IA de Galena no está en marcha» | Cerrar Galena y volver a abrirla con `Abrir Galena.bat`. |
| Galena tarda mucho | Es normal en un ordenador sin tarjeta gráfica: una valoración de una cuenta puede tardar 2 o 3 minutos. Con muchos alumnos a la vez, hay cola. |
| «La sesión de Instagram de Galena está cerrada» | Abrir `Conectar Instagram.bat` e iniciar sesión otra vez. |
| «La cuenta es privada» | El alumno tiene que hacerla pública. |
| No se ven los cambios después de actualizar | Pulsar **Ctrl+F5** en el navegador. |
| Alguien olvidó su PIN | En *Grupos > Ver alumnado*, ponerle uno nuevo. |

---

## 7. Datos y privacidad

- Del alumnado solo se guarda un **alias** y un **PIN cifrado**: ni correo, ni DNI, ni información sobre necesidades educativas.
- Todo se guarda en el archivo `galena.db` del ordenador de Galena, con una copia automática al día en la carpeta `copias`.
- De Instagram, Galena solo lee cuentas **públicas** y solo cuando el alumno entrega su enlace o la profesora evalúa una cuenta. Las imágenes no se guardan: solo la descripción que hace Galena.
- Antes de usarla con alumnado real, el centro debe informar al alumnado y a las familias de los menores, y consultarlo con quien lleve la protección de datos.
- Al acabar el curso: cerrar cada grupo y pulsar **Eliminar grupo y sus datos**.

---

## 8. Código fuente

Todo el proyecto está en GitHub: **https://github.com/erikmorenopino22-dot/galena_ai**

Incluye el código, esta memoria y las guías de instalación, de conexión con Instagram y de entrenamiento de la IA. Para instalar Galena en otro ordenador, descárgalo con **Code > Download ZIP** y sigue `GUIA_INSTALACION.md`. No contiene datos del alumnado.
