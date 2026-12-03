"""Conecta Galena con Instagram mediante el navegador (sin la API de Meta).

Se abre con doble clic en «Conectar Instagram.bat», en el ordenador de Galena:
  1. La primera vez, prepara el navegador (descarga Chromium, unos 150 MB).
  2. Abre Instagram en una ventana. Inicia sesión A MANO con la cuenta de
     Instagram del centro. Galena no ve ni guarda la contraseña: solo se queda
     la sesión del navegador, en la carpeta instagram_sesion/ de este ordenador.
  3. Cuando la sesión está iniciada, pide el nombre de esa cuenta y cierra.

Para desconectar (borrar la sesión guardada):
  .venv\\Scripts\\python -m scripts.conectar_instagram --desconectar

Para llevar la sesión a un servidor con Docker (ver DESPLIEGUE_DOCKER.md):
  --exportar ARCHIVO   guarda la sesión de este ordenador en un archivo
  --importar ARCHIVO   carga en este equipo la sesión de ese archivo
El archivo contiene las cookies de la cuenta: bórralo después de usarlo.
"""
import json
import argparse
import importlib.util
import shutil
import subprocess
import sys
import time

AVISO = """
Usa una cuenta de Instagram creada para Galena, no una cuenta personal.
Instagram no permite oficialmente que un programa lea su web y puede pedir
verificaciones o bloquear la cuenta si detecta un uso automático. Galena lee
poco (una cuenta cada vez, y cada cuenta como mucho cada media hora) y se para
si Instagram pide verificar, pero el riesgo existe.
"""


def preparar() -> None:
    faltan = [m for m in ("playwright", "PIL") if importlib.util.find_spec(m) is None]
    if faltan:
        print("Instalando las librerías del navegador…")
        subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "-q", "playwright", "pillow"],
                       check=True)
    print("Preparando el navegador (la primera vez descarga unos 150 MB)…")
    subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=True)


def exportar(web, archivo: str) -> None:
    """Guarda las cookies de la sesión (en claro) y el nombre de la cuenta en un archivo."""
    marca = web.sesion()
    if not marca or not web.playwright_instalado():
        sys.exit("Este ordenador no tiene una sesión de Instagram. Abre antes «Conectar Instagram».")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(str(web.CARPETA), headless=True, locale="es-ES")
        try:
            cookies = [c for c in ctx.cookies() if "instagram.com" in c.get("domain", "")]
        finally:
            ctx.close()
    if not any(c["name"] == "sessionid" for c in cookies):
        sys.exit("La sesión de Instagram ha caducado. Abre «Conectar Instagram» y vuelve a iniciar sesión.")
    with open(archivo, "w", encoding="utf-8") as f:
        json.dump({"usuario": marca.get("usuario", ""), "cookies": cookies}, f)
    print(f"Sesión de @{marca.get('usuario', '')} guardada en {archivo}. Contiene las cookies de la cuenta: no lo compartas.")


def importar(web, archivo: str) -> None:
    """Carga en este equipo una sesión exportada con --exportar."""
    try:
        with open(archivo, encoding="utf-8") as f:
            datos = json.load(f)
        cookies, usuario = datos["cookies"], datos["usuario"]
    except (OSError, ValueError, KeyError):
        sys.exit(f"No se puede leer {archivo}. Tiene que ser el archivo creado con --exportar.")
    if not web.playwright_instalado():
        sys.exit("Falta el navegador en este equipo (Playwright).")
    from playwright.sync_api import sync_playwright
    web.CARPETA.mkdir(exist_ok=True)
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(str(web.CARPETA), headless=True, locale="es-ES")
        try:
            ctx.clear_cookies()
            ctx.add_cookies(cookies)
            ok = any(c["name"] == "sessionid" for c in ctx.cookies())
        finally:
            ctx.close()
    if not ok:
        sys.exit("El archivo no tiene una sesión de Instagram válida.")
    web.guardar_marca(usuario)
    print(f"Listo: Galena leerá Instagram con la sesión de @{usuario}.")


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    p = argparse.ArgumentParser(description="Conecta Galena con Instagram mediante el navegador.")
    p.add_argument("--desconectar", action="store_true", help="borra la sesión guardada")
    p.add_argument("--exportar", metavar="ARCHIVO", help="guarda la sesión en un archivo para llevarla a otro equipo")
    p.add_argument("--importar", metavar="ARCHIVO", help="carga la sesión de un archivo exportado en otro equipo")
    args = p.parse_args()

    from app import instagram_web as web
    if args.desconectar:
        shutil.rmtree(web.CARPETA, ignore_errors=True)
        print("Sesión de Instagram borrada de este ordenador.")
        return
    if args.exportar:
        exportar(web, args.exportar)
        return
    if args.importar:
        importar(web, args.importar)
        return

    print("=== Conectar Galena con Instagram ===")
    print(AVISO)
    try:
        preparar()
    except subprocess.CalledProcessError:
        sys.exit("No se ha podido preparar el navegador. Comprueba que este ordenador tiene internet y vuelve a intentarlo.")

    from playwright.sync_api import Error as ErrorPW
    from playwright.sync_api import sync_playwright

    print("\nSe va a abrir Instagram. Inicia sesión con la cuenta del centro y, si te lo pide,")
    print("completa la verificación. Cuando veas la página de inicio de Instagram, vuelve a esta ventana.")
    web.CARPETA.mkdir(exist_ok=True)
    conectada = False
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(str(web.CARPETA), headless=False, locale="es-ES", no_viewport=True)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.goto(f"{web.BASE}/accounts/login/", wait_until="domcontentloaded", timeout=60000)
            limite = time.time() + 15 * 60
            while time.time() < limite:
                cookies = {c["name"] for c in ctx.cookies(web.BASE)}
                url = page.url
                if "sessionid" in cookies and "/challenge" not in url and "/accounts/login" not in url:
                    conectada = True
                    break
                time.sleep(2)
        except ErrorPW:
            print("\nSe ha cerrado la ventana de Instagram antes de terminar.")
        finally:
            try:
                ctx.close()
            except ErrorPW:
                pass
    if not conectada:
        sys.exit("No se ha iniciado sesión. Vuelve a abrir «Conectar Instagram» cuando quieras.")
    usuario = ""
    while not usuario:
        usuario = input("\nSesión iniciada. Escribe el nombre de usuario de la cuenta con la que has entrado (sin @): ").strip().lstrip("@")
    web.guardar_marca(usuario)
    print(f"\nListo: Galena leerá Instagram con la sesión de @{usuario}.")
    print("En Galena, pestaña Grupos > Conexión con Instagram, elige «Con el navegador» si no está elegido.")


if __name__ == "__main__":
    main()
