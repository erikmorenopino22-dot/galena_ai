"""Conexión de Galena con Instagram, gestionada por el profesorado desde la web."""
import copy

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from sqlalchemy import select

from .. import instagram, instagram_web, prompts
from ..config import get_settings
from ..db import get_db
from ..deps import solo_profe
from ..llm import ErrorIA, get_ia
from ..models import Caso, Profesor
from ..valoracion import mirar_imagenes, valorar

router = APIRouter(prefix="/api/instagram", tags=["instagram"])

# Las pruebas sustituyen este cliente por uno simulado.
cliente_http: httpx.Client | None = None


class Conexion(BaseModel):
    ig_user_id: str = Field(pattern=r"^\d{5,30}$")
    token: str = Field(min_length=20, max_length=1000)
    version: str = Field(default=instagram.VERSION_API, pattern=r"^v\d{1,2}\.\d$")


class Modo(BaseModel):
    modo: str = Field(pattern=r"^(meta|navegador)$")


class Prueba(BaseModel):
    enlace: str = Field(min_length=1, max_length=300)


class Evaluar(Prueba):
    caso_id: str | None = Field(default=None, max_length=80)


RUBRICA_POR_DEFECTO = "instagram-8-cuenta-intermedia"


@router.get("")
def estado(_: Profesor = Depends(solo_profe), db: Session = Depends(get_db)):
    c = instagram.config(db)
    return {"configurada": instagram.configurada(db), "ig_user_id": c.get("ig_user_id", ""),
            "version": c.get("version", instagram.VERSION_API), "cuenta": c.get("cuenta", ""),
            "actualizado": c.get("actualizado"), "token_final": (c.get("token") or "")[-4:],
            "modo": instagram.modo(db),
            "navegador": {"preparado": instagram_web.playwright_instalado(), "sesion": instagram_web.sesion()}}


@router.put("/modo")
def elegir_modo(d: Modo, p: Profesor = Depends(solo_profe), db: Session = Depends(get_db)):
    """Elige cómo lee Galena las cuentas: con la API de Meta o con el navegador."""
    instagram.guardar_modo(db, d.modo)
    return estado(p, db)


@router.put("")
def conectar(d: Conexion, _: Profesor = Depends(solo_profe), db: Session = Depends(get_db)):
    """Comprueba la clave consultando la propia cuenta del centro y, si funciona, la guarda."""
    c = cliente_http or httpx.Client(timeout=20)
    try:
        r = c.get(f"https://graph.facebook.com/{d.version}/{d.ig_user_id}",
                  params={"fields": "username", "access_token": d.token})
    except httpx.HTTPError:
        raise HTTPException(502, "No hay conexión con Instagram desde este ordenador. Comprueba que tiene internet.")
    finally:
        if cliente_http is None:
            c.close()
    if r.status_code >= 400 or "username" not in r.json():
        try:
            detalle = r.json().get("error", {}).get("message", "")
        except ValueError:
            detalle = ""
        raise HTTPException(400, "Meta no acepta esos datos. Revisa el ID de la cuenta y la clave de acceso"
                                 + (f" (respuesta de Meta: {detalle})" if detalle else "") + ".")
    instagram.guardar_config(db, d.ig_user_id, d.token, d.version)
    ajuste = instagram.config(db)
    ajuste["cuenta"] = r.json()["username"]
    from ..models import Ajuste
    db.merge(Ajuste(clave=instagram.CLAVE, valor=ajuste))
    db.commit()
    return estado(_, db)


@router.post("/probar")
def probar(d: Prueba, _: Profesor = Depends(solo_profe), db: Session = Depends(get_db)):
    """Lee una cuenta para ver qué datos obtendría Galena."""
    try:
        datos = dict(instagram.leer(db, d.enlace, cliente_http))
    except instagram.ErrorInstagram as e:
        raise HTTPException(400, str(e))
    imagenes = len(datos.pop("imagenes_b64", None) or [])
    return {"datos": datos, "ficha": instagram.ficha(datos), "imagenes": imagenes}


@router.post("/evaluar")
def evaluar(d: Evaluar, _: Profesor = Depends(solo_profe), db: Session = Depends(get_db)):
    """La profesora pega el enlace de una cuenta y Galena la lee, mira sus imágenes y la valora
    con la rúbrica de una actividad de cuenta (por defecto, la intermedia). No se guarda nada."""
    cuentas = list(db.scalars(select(Caso).where(Caso.tipo == "cuenta").order_by(Caso.titulo)))
    caso = next((c for c in cuentas if c.id == (d.caso_id or RUBRICA_POR_DEFECTO)), None) or (cuentas[0] if cuentas else None)
    if not caso:
        raise HTTPException(404, "No hay ninguna actividad de cuenta con rúbrica.")
    try:
        datos = copy.deepcopy(instagram.leer(db, d.enlace, cliente_http, imagenes=get_settings().instagram_imagenes))
    except instagram.ErrorInstagram as e:
        raise HTTPException(400, str(e))
    imagenes = datos.pop("imagenes_b64", None) or []
    try:
        if imagenes:
            mirar_imagenes(datos, imagenes)
        texto = instagram.ficha(datos)
        para = [{"apartado": "Enlace de la cuenta", "texto": d.enlace},
                {"apartado": f"Datos leídos de Instagram ({datos['leida'][:10]})", "texto": texto}]
        bruto = get_ia().evaluar(prompts.evaluacion(caso.titulo, caso.rubrica, para, caso.personaje, "es", tipo="cuenta"))
    except ErrorIA as e:
        raise HTTPException(503, str(e))
    return {"datos": datos, "ficha": texto, "caso_id": caso.id, "caso_titulo": caso.titulo,
            "rubrica": caso.rubrica, "propuesta_ia": valorar(caso.rubrica, bruto),
            "rubricas": [{"id": c.id, "titulo": c.titulo} for c in cuentas]}


@router.get("/rubricas")
def rubricas(_: Profesor = Depends(solo_profe), db: Session = Depends(get_db)):
    """Actividades de cuenta con las que se puede evaluar."""
    cuentas = db.scalars(select(Caso).where(Caso.tipo == "cuenta").order_by(Caso.titulo))
    return [{"id": c.id, "titulo": c.titulo, "puntos": sum(r["puntos"] for r in c.rubrica),
             "porDefecto": c.id == RUBRICA_POR_DEFECTO} for c in cuentas]
