import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import copias
from .db import Base, engine, migrar_esquema
from .llm import ErrorIA, get_ia
from .routers import auth, casos, grupos, inicio, instagram, sesiones

@asynccontextmanager
async def ciclo_de_vida(_: FastAPI):
    copias.iniciar()
    ia = get_ia()
    if hasattr(ia, "calentar"):  # carga el modelo en la IA para que la primera valoración no espere
        threading.Thread(target=ia.calentar, daemon=True).start()
    yield


app = FastAPI(title="Galena", description="Simulador de atención en farmacia para FP", version="1.2.0",
              lifespan=ciclo_de_vida)

# Crea las tablas si no existen y prepara el primer arranque.
Base.metadata.create_all(engine)
migrar_esquema()
inicio.preparar()

for r in (inicio.router, auth.router, grupos.router, casos.router, sesiones.router, instagram.router):
    app.include_router(r)


@app.exception_handler(ErrorIA)
def error_ia(_: Request, e: ErrorIA):
    return JSONResponse(status_code=502, content={"detail": str(e)})


@app.middleware("http")
async def sin_cache(request: Request, call_next):
    """Que el navegador compruebe siempre si la página ha cambiado: así, al
    actualizar Galena, nadie se queda con una versión antigua guardada."""
    respuesta = await call_next(request)
    if not request.url.path.startswith("/api/") and not request.url.path.startswith("/fuentes/"):
        respuesta.headers["Cache-Control"] = "no-cache"
    return respuesta


@app.get("/api/salud")
def salud():
    return {"ok": True}


app.mount("/", StaticFiles(directory=Path(__file__).parent.parent / "static", html=True), name="static")
