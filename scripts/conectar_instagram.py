"""Conecta Galena con Instagram mediante el navegador (sin la API de Meta).

Se abre con doble clic en «Conectar Instagram.bat», en el ordenador de Galena:
  1. La primera vez, prepara el navegador (descarga Chromium, unos 150 MB).
  2. Abre Instagram en una ventana. Inicia sesión A MANO con la cuenta de
     Instagram del centro. Galena no ve ni guarda la contraseña: solo se queda
     la sesión del navegador, en la carpeta instagram_sesion/ de este ordenador.
  3. Cuando la sesión está iniciada, pide el nombre de esa cuenta y cierra.

Para desconectar (borrar la sesión guardada):
  .venv\\Scripts\\python -m scripts.conectar_instagram --desconectar
"""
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


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    p = argparse.ArgumentParser(description="Conecta Galena con Instagram mediante el navegador.")
    p.add_argument("--desconectar", action="store_true", help="borra la sesión guardada")
    args = p.parse_args()

    from app import instagram_web as web
    if args.desconectar:
        shutil.rmtree(web.CARPETA, ignore_errors=True)
        print("Sesión de Instagram borrada de este ordenador.")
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
