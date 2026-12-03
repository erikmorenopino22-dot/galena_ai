"""Puesta en marcha sin consola: estado del sistema, configuración inicial
desde el navegador y alta de más profesorado."""
import json
import secrets
import socket
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import copias
from ..config import get_settings
from ..db import SessionLocal, get_db
from ..deps import solo_profe
from ..llm import estado_ia
from ..models import Ajuste, Caso, Profesor, Sesion
from ..schemas import Token
from ..security import crear_token, hash_secreto

router = APIRouter(prefix="/api", tags=["puesta en marcha"])

RAIZ = Path(__file__).resolve().parent.parent.parent
ARCHIVO_CODIGO = RAIZ / "CODIGO_CONFIGURACION.txt"
_codigo: str | None = None
PREFIJO_ACTIVIDADES = "instagram-"


def ip_local() -> str | None:
    """IP de este equipo en la red del centro (no envía nada a internet)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        return None if ip.startswith("127.") else ip
    except OSError:
        return None
    finally:
        s.close()


def direcciones() -> list[str]:
    puerto = get_settings().puerto
    ip = ip_local()
    return [f"http://{ip}:{puerto}"] if ip else []


def preparar() -> None:
    """Se ejecuta al arrancar: carga los casos de ejemplo la primera vez y,
    si aún no hay profesorado, genera el código de configuración."""
    global _codigo
    with SessionLocal() as db:
        cargar_actividades(db)
        retirar_actividades(db)
        hay_profes = db.scalar(select(func.count()).select_from(Profesor)) > 0
    if hay_profes:
        _codigo = None
        ARCHIVO_CODIGO.unlink(missing_ok=True)
        return
    if ARCHIVO_CODIGO.exists():
        _codigo = ARCHIVO_CODIGO.read_text(encoding="utf-8").split()[-1].strip()
    else:
        _codigo = "".join(secrets.choice("23456789") for _ in range(6))
        ARCHIVO_CODIGO.write_text(
            "Código para la configuración inicial de Galena (se borra solo al usarlo):\n" + _codigo + "\n",
            encoding="utf-8")
    print(f"Galena: código de configuración inicial {_codigo}", flush=True)


# Actividades de versiones anteriores que ya no se usan: al arrancar se retiran una vez.
RETIRADAS = ["instagram-1-perfil", "instagram-2-post-dermocosmetica", "instagram-3-estadisticas", "instagram-4-perfil-top",
             "instagram-6-publicacion",        # sustituida por la de comunidad
             "instagram-8-cuenta-intermedia"]  # la rúbrica de la cuenta pasó a ser la de Spain Skills


def retirar_actividades(db: Session) -> None:
    """Se borran con sus borradores sin entregar; si alguna tiene entregas hechas,
    solo se oculta, para no perder trabajos ni notas. Cada una se retira una sola vez."""
    registro = db.get(Ajuste, "actividades_retiradas")
    hechas = set(registro.valor.get("ids", [])) if registro else set()
    pendientes = [i for i in RETIRADAS if i not in hechas]
    if not pendientes:
        return
    for caso_id in pendientes:
        caso = db.get(Caso, caso_id)
        if not caso:
            continue
        entregadas = db.scalar(select(Sesion.id).where(Sesion.caso_id == caso_id, Sesion.estado != "en_curso").limit(1))
        if entregadas:
            caso.publicado = False
        else:
            for s in db.scalars(select(Sesion).where(Sesion.caso_id == caso_id)).all():
                db.delete(s)
            db.delete(caso)
    cuenta = db.get(Caso, "instagram-5-cuenta")
    if cuenta and cuenta.titulo.startswith("5. "):
        cuenta.titulo = cuenta.titulo[3:]  # ya es la única actividad: sin número
    db.merge(Ajuste(clave="actividades_retiradas", valor={"ids": sorted(hechas | set(RETIRADAS))}))
    db.commit()


# Cambios en las actividades del centro que se aplican una sola vez a las bases de datos que ya existen.
# Versión 2: rúbrica de Spain Skills (25 criterios Sí/No en 4 bloques) para la cuenta, la nueva
# actividad de comunidad con el enlace de una publicación, y las actividades de mejora enlazadas
# a los criterios nuevos.
ACTUALIZACIONES = {2: ["instagram-5-cuenta", "instagram-7-comunidad", "instagram-mejora-biografia", "instagram-mejora-nombre",
                       "instagram-mejora-calendario", "instagram-mejora-reel", "instagram-mejora-texto",
                       "instagram-mejora-comunidad"]}


def _actualizar_actividades(db: Session, datos: list[dict]) -> None:
    registro = db.get(Ajuste, "actividades_version")
    actual = registro.valor.get("v", 1) if registro else 1
    semilla = {d["id"]: d for d in datos}
    for version in sorted(v for v in ACTUALIZACIONES if v > actual):
        for caso_id in ACTUALIZACIONES[version]:
            c, d = db.get(Caso, caso_id), semilla.get(caso_id)
            if not c or not d:
                continue
            nuevo = _actividad(d)
            for campo in ("titulo", "modulo", "situacion", "personaje", "saludo", "rubrica", "rubrica_visible", "tipo", "mejora_de"):
                setattr(c, campo, getattr(nuevo, campo))
    db.merge(Ajuste(clave="actividades_version", valor={"v": max(ACTUALIZACIONES)}))


def cargar_actividades(db: Session) -> None:
    """Carga las actividades de Instagram la primera vez.

    Si la base de datos viene de la versión del simulador de mostrador, sus
    casos se retiran: se borran los que no tienen prácticas y se ocultan los
    que sí, para no perder el historial ni las notas."""
    semilla = RAIZ / "seed" / "casos.json"
    datos = json.loads(semilla.read_text(encoding="utf-8")) if semilla.exists() else []
    registro = db.get(Ajuste, "actividades_cargadas")
    if db.scalar(select(Caso.id).where(Caso.id.like(PREFIJO_ACTIVIDADES + "%")).limit(1)):
        # Ya hay actividades: solo se añaden las nuevas de esta versión, una vez.
        # (Las que la profesora borró no vuelven a aparecer.)
        ya = set(registro.valor.get("ids", [])) if registro else {
            c for c in db.scalars(select(Caso.id).where(Caso.id.like(PREFIJO_ACTIVIDADES + "%")))}
        for d in datos:
            if d["id"] not in ya and not db.get(Caso, d["id"]):
                db.add(_actividad(d))
        db.merge(Ajuste(clave="actividades_cargadas", valor={"ids": sorted(ya | {d["id"] for d in datos})}))
        _actualizar_actividades(db, datos)
        db.commit()
        return
    for antiguo in db.scalars(select(Caso)).all():
        if db.scalar(select(Sesion.id).where(Sesion.caso_id == antiguo.id).limit(1)):
            antiguo.publicado = False
        else:
            db.delete(antiguo)
    for d in datos:
        db.add(_actividad(d))
    db.merge(Ajuste(clave="actividades_cargadas", valor={"ids": [d["id"] for d in datos]}))
    db.merge(Ajuste(clave="actividades_version", valor={"v": max(ACTUALIZACIONES)}))
    db.commit()


def _actividad(d: dict) -> Caso:
    return Caso(id=d["id"], titulo=d["titulo"], modulo=d.get("modulo", ""), situacion=d.get("situacion", ""),
                personaje=d.get("personaje", ""), saludo=d.get("saludo", ""), rubrica=d["rubrica"],
                rubrica_visible=d.get("rubricaVisible", True), publicado=d.get("publicado", True),
                tipo=d.get("tipo", "entrega"), mejora_de=d.get("mejoraDe"))


def codigo_configuracion() -> str | None:
    return _codigo


class Configuracion(BaseModel):
    codigo: str
    nombre: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=3, max_length=200)
    password: str = Field(min_length=10, max_length=200)


class NuevoProfesor(BaseModel):
    nombre: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=3, max_length=200)
    password: str = Field(min_length=10, max_length=200)


@router.get("/estado")
def estado(db: Session = Depends(get_db)):
    sin_profes = db.scalar(select(func.count()).select_from(Profesor)) == 0
    ultima = copias.ultima()
    return {"necesita_configuracion": sin_profes, "ia": estado_ia(), "direcciones": direcciones(),
            "proveedor": get_settings().llm_provider,
            "copias": {"activas": copias.ruta_bd() is not None and get_settings().copias_horas > 0,
                       "ultima": ultima.isoformat(timespec="minutes") if ultima else None,
                       "carpeta": str(copias.carpeta())}}


@router.post("/copias")
def copia_ahora(_: Profesor = Depends(solo_profe)):
    try:
        ruta = copias.hacer_copia()
    except RuntimeError as e:
        raise HTTPException(409, str(e))
    return {"archivo": ruta.name}


@router.post("/configuracion-inicial", response_model=Token)
def configuracion_inicial(d: Configuracion, db: Session = Depends(get_db)):
    global _codigo
    if db.scalar(select(func.count()).select_from(Profesor)):
        raise HTTPException(409, "Galena ya está configurada. Entra con tu cuenta de profesor.")
    if not _codigo or not secrets.compare_digest(d.codigo.strip(), _codigo):
        raise HTTPException(403, "El código no es correcto. Lo encontrarás en la ventana donde se está ejecutando Galena "
                                 "o en el archivo CODIGO_CONFIGURACION.txt de la carpeta del programa.")
    p = Profesor(email=d.email.strip().lower(), nombre=d.nombre.strip(), password_hash=hash_secreto(d.password))
    db.add(p)
    db.commit()
    _codigo = None
    ARCHIVO_CODIGO.unlink(missing_ok=True)
    return Token(token=crear_token("profe", p.id), rol="profe", nombre=p.nombre)


@router.get("/profesores")
def listar_profesores(_: Profesor = Depends(solo_profe), db: Session = Depends(get_db)):
    return [{"id": p.id, "nombre": p.nombre, "email": p.email} for p in db.scalars(select(Profesor).order_by(Profesor.nombre))]


@router.post("/profesores")
def crear_profesor(d: NuevoProfesor, _: Profesor = Depends(solo_profe), db: Session = Depends(get_db)):
    email = d.email.strip().lower()
    if db.scalar(select(Profesor).where(func.lower(Profesor.email) == email)):
        raise HTTPException(409, "Ya existe una cuenta con ese correo.")
    p = Profesor(email=email, nombre=d.nombre.strip(), password_hash=hash_secreto(d.password))
    db.add(p)
    db.commit()
    return {"id": p.id, "nombre": p.nombre, "email": p.email}
