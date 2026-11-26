# Conectar Galena con Instagram

Las actividades de cuenta necesitan que Galena pueda leer las cuentas del alumnado. Galena abre Instagram en un navegador sin ventana, con la sesión de una cuenta de Instagram del centro, entra en el perfil público que entrega el alumno y recoge lo que se ve: el perfil, las últimas 12 publicaciones y las imágenes de las más recientes, que la IA de Galena mira en el propio ordenador. Las cuentas del alumnado tienen que ser **públicas**.

Galena abre Instagram en un navegador sin ventana, con la sesión de una cuenta de Instagram del centro, entra en el perfil público que entrega el alumno y recoge lo que se ve: el perfil, las últimas 12 publicaciones y las imágenes de las más recientes, que la IA de Galena mira en el propio ordenador.

**Usa una cuenta de Instagram creada solo para Galena**, nunca una personal: si Instagram detecta el uso automático, puede pedir verificar la cuenta o bloquearla. Para reducir el riesgo, Galena lee una cuenta cada vez, cada cuenta como mucho cada media hora (después reutiliza la lectura) y se detiene si Instagram pide verificar la cuenta o muestra un CAPTCHA. No intenta saltarse ninguna protección.

1. Abre Galena al menos una vez (para que esté instalado).
2. En la carpeta de Galena, haz doble clic en **`Conectar Instagram.bat`**. La primera vez descarga el navegador (unos 150 MB).
3. Se abre Instagram en una ventana. **Inicia sesión a mano** con la cuenta del centro y completa la verificación si la pide. Galena no ve ni guarda la contraseña: solo queda la sesión, en la carpeta `instagram_sesion` de ese ordenador (no la compartas ni la copies a otros sitios).
4. Cuando veas la página de inicio de Instagram, vuelve a la ventana negra y escribe el nombre de esa cuenta.
5. En Galena, pestaña **Grupos > Instagram**, prueba con **Evaluar una cuenta**.

**Si la sesión se cierra o caduca**, o Instagram pide verificar, el alumnado verá un aviso y en **Grupos > Instagram** aparecerá «La sesión de Instagram de Galena está cerrada». Vuelve a abrir `Conectar Instagram.bat`. Para borrar la sesión del ordenador: `.venv\Scripts\python -m scripts.conectar_instagram --desconectar`.

**Tiempos:** cada lectura tarda unos 10 a 20 segundos. Al entregar, Galena mira 4 imágenes, de 2 en 2; en un ordenador sin tarjeta gráfica puede añadir uno o dos minutos a la valoración. Se cambia con `INSTAGRAM_IMAGENES` en el archivo `.env` (0 = no mirar imágenes).

**Protección de datos:** el centro recoge datos e imágenes públicas de las cuentas que entrega el alumnado. Las imágenes no se guardan (solo la descripción que hace Galena), pero conviene que lo valore quien lleve la protección de datos del centro e informar al alumnado.

## Si algo falla

| Mensaje | Qué hacer |
| --- | --- |
| «La sesión de Instagram de Galena está cerrada» o «La sesión de Instagram del centro ha caducado» | Vuelve a abrir `Conectar Instagram.bat` e inicia sesión. |
| «Instagram pide verificar la cuenta del centro» | Abre `Conectar Instagram.bat`, completa la verificación y espera un rato antes de seguir. Si se repite a menudo, Instagram está detectando el uso automático. |
| «La cuenta @… es privada» | El alumno tiene que hacerla pública. |
| «La cuenta @… no existe» | Revisa el enlace. |
| «No se ha podido leer la cuenta @…» | Puede que Instagram esté limitando las consultas: espera unos minutos. |
| «No hay conexión con Instagram desde el ordenador de Galena» | El ordenador de Galena no tiene internet. |

## Privacidad

Galena solo lee cuentas públicas, y solo cuando el alumno entrega el enlace, pulsa «Comprobar mi cuenta» o la profesora usa «Evaluar una cuenta». Las imágenes no se guardan, solo la descripción que hace Galena. Lo leído se guarda con la entrega, para que la profesora vea exactamente lo que se valoró, y se borra junto con la entrega al eliminar el grupo. Conviene incluir esta actividad en la información que se da al alumnado sobre el uso de Galena.
