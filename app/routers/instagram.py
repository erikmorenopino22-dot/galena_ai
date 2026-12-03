"""Conexión de Galena con Instagram, gestionada por el profesorado desde la web."""
import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import instagram, instagram_web
from ..db import get_db
from ..deps import solo_profe
from ..models import Profesor

router = APIRouter(prefix="/api/instagram", tags=["instagram"])

# Las pruebas sustituyen este cliente por uno simulado.
cliente_http: httpx.Client | None = None


class Conexion(BaseModel):
    ig_user_id: str = Field(pattern=r"^\d{5,30}$")
    token: str = Field(min_length=20, max_length=1000)
    version: str = Field(default=instagram.VERSION_API, pattern=r"^v\d{1,2}\.\d$")


class Modo(BaseModel):
    modo: str = Field(pattern=r"^(meta|navegador)$")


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
