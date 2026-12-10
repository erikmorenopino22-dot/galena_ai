# Conectar Galena con Instagram

Las dos actividades de Instagram necesitan que Galena pueda leer las cuentas y las publicaciones del alumnado. Galena abre Instagram en un navegador sin ventana, con la sesión de una cuenta de Instagram del centro, entra en el enlace que entrega el alumno y recoge lo que se ve: en una cuenta, el perfil, la foto de perfil, las últimas 12 publicaciones y las imágenes de las más recientes; en una publicación, su texto y su imagen. La IA de Galena mira las imágenes en el propio ordenador. Las cuentas del alumnado tienen que ser **públicas**.

Galena abre Instagram en un navegador sin ventana, con la sesión de una cuenta de Instagram del centro, entra en el perfil público que entrega el alumno y recoge lo que se ve: el perfil, las últimas 12 publicaciones y las imágenes de las más recientes, que la IA de Galena mira en el propio ordenador.

**Usa una cuenta de Instagram creada solo para Galena**, nunca una personal: si Instagram detecta el uso automático, puede pedir verificar la cuenta o bloquearla. Para reducir el riesgo, Galena lee una cuenta cada vez, cada cuenta como mucho cada media hora (después reutiliza la lectura) y se detiene si Instagram pide verificar la cuenta o muestra un CAPTCHA. No intenta saltarse ninguna protección.

1. Abre Galena al menos una vez (para que esté instalado).
2. En la carpeta de Galena, haz doble clic en **`Conectar Instagram.bat`**. La primera vez descarga el navegador (unos 150 MB).
3. Se abre Instagram en una ventana. **Inicia sesión a mano** con la cuenta del centro y completa la verificación si la pide. Galena no ve ni guarda la contraseña: solo queda la sesión, en la carpeta `instagram_sesion` de ese ordenador (no la compartas ni la copies a otros sitios).
4. Cuando veas la página de inicio de Instagram, vuelve a la ventana negra y escribe el nombre de esa cuenta.
5. Para comprobarlo, entra como alumno de prueba en una actividad de Instagram y evalúa una cuenta. Si la sesión se cierra, en **Grupos** aparecerá el aviso «La sesión de Instagram de Galena está cerrada».

### En Ubuntu (o cualquier Linux con escritorio)

1. Abre Galena al menos una vez con `./iniciar.sh`.
2. En la carpeta de Galena, abre una terminal y escribe `./conectar_instagram.sh`. La primera vez descarga el navegador.
3. Sigue los mismos pasos 3 y 4 de arriba: inicia sesión a mano en la ventana que se abre y escribe el nombre de la cuenta en la terminal.

Si el navegador no se abre por faltar librerías del sistema, escribe `./conectar_instagram.sh --dependencias` (pide la contraseña de administrador) y vuelve a probar.

Para borrar la sesión: `./conectar_instagram.sh --desconectar`.

**Si el servidor no tiene pantalla** (por ejemplo, entras por SSH), no se puede iniciar sesión en él. Conecta Instagram en un ordenador con escritorio y lleva la sesión al servidor:

```
./conectar_instagram.sh --exportar instagram_sesion.json       (en el ordenador con escritorio)
scp instagram_sesion.json usuario@IP-DEL-SERVIDOR:galena/
./conectar_instagram.sh --importar instagram_sesion.json       (en el servidor, dentro de la carpeta galena)
```

Borra `instagram_sesion.json` cuando termines: tiene las cookies de la cuenta.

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

Galena solo lee cuentas y publicaciones públicas, y solo cuando el alumno pulsa «Evaluar mi cuenta» o «Leer publicación». Las imágenes no se guardan, solo la descripción que hace Galena. Lo leído se guarda con la entrega, para que la profesora vea exactamente lo que se valoró, y se borra junto con la entrega al eliminar el grupo. Conviene incluir esta actividad en la información que se da al alumnado sobre el uso de Galena.
