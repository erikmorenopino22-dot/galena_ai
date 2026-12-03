"""Prepara lo necesario para llevar Galena de este ordenador a un servidor con Docker.

Crea la carpeta «traslado» con:
  galena.db               copia de la base de datos (grupos, alumnado, actividades y entregas)
  instagram_sesion.json   la sesión de Instagram del centro, si este ordenador la tiene

Esa carpeta se copia al servidor, dentro de la carpeta «datos» de Galena (ver DESPLIEGUE_DOCKER.md).
Contiene datos del alumnado y las cookies de Instagram: no la subas a internet ni la compartas.
"""
import sqlite3
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DESTINO = RAIZ / "traslado"


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    from app.config import get_settings
    url = get_settings().database_url
    if not url.startswith("sqlite:///"):
        sys.exit("Este equipo no usa SQLite: copia la base de datos con las herramientas de tu servidor.")
    bd = Path(url.removeprefix("sqlite:///"))
    bd = bd if bd.is_absolute() else RAIZ / bd
    if not bd.exists():
        sys.exit(f"No encuentro la base de datos ({bd}).")
    DESTINO.mkdir(exist_ok=True)

    # Copia segura aunque Galena esté abierta.
    copia = DESTINO / "galena.db"
    copia.unlink(missing_ok=True)
    origen, nueva = sqlite3.connect(f"file:{bd}?mode=ro", uri=True), sqlite3.connect(copia)
    with nueva:
        origen.backup(nueva)
    ok = nueva.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    origen.close(), nueva.close()
    if not ok:
        sys.exit("La copia de la base de datos no ha salido bien. Vuelve a intentarlo con Galena cerrada.")
    print(f"Base de datos copiada en {copia}")

    from app import instagram_web as web
    if web.sesion():
        r = subprocess.run([sys.executable, "-m", "scripts.conectar_instagram", "--exportar",
                            str(DESTINO / "instagram_sesion.json")], cwd=RAIZ)
        if r.returncode:
            print("La sesión de Instagram no se ha podido guardar: en el servidor habrá que conectarla de nuevo.")
    else:
        print("Este ordenador no tiene sesión de Instagram: en el servidor habrá que conectarla.")

    print(f"\nListo. Copia la carpeta {DESTINO} al servidor (ver DESPLIEGUE_DOCKER.md).")
    print("Contiene datos del alumnado y la sesión de Instagram: bórrala de aquí cuando termines.")


if __name__ == "__main__":
    main()
