import re
import unicodedata

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import Usuario, solo_profe, usuario_actual
from ..models import Caso, Profesor, Sesion
from ..schemas import ActividadAlumno, ActividadCompleta, ActividadEntrada

router = APIRouter(prefix="/api", tags=["actividades"])

# Las actividades se guardan en la tabla "casos" de versiones anteriores, sin
# cambiar su estructura: situacion = instrucciones para el alumno, saludo =
# apartados de la entrega (uno por línea), personaje = indicaciones para Galena.


APARTADO_ENLACE = "Enlace de tu cuenta de Instagram"
APARTADO_PUBLICACION = "Enlace de tu publicación de Instagram"
APARTADO_ESTADISTICAS = "Tus estadísticas de Instagram"


def apartados(c: Caso) -> list[str]:
    if c.tipo == "cuenta":
        return [APARTADO_ENLACE, APARTADO_ESTADISTICAS]
    if c.tipo == "comunidad":
        return [APARTADO_PUBLICACION]
    return [a.strip() for a in (c.saludo or "").splitlines() if a.strip()] or ["Tu trabajo"]


def para_alumno(c: Caso) -> ActividadAlumno:
    return ActividadAlumno(id=c.id, titulo=c.titulo, modulo=c.modulo, instrucciones=c.situacion, apartados=apartados(c),
                           rubrica=c.rubrica if c.rubrica_visible else [], tipo=c.tipo or "entrega",
                           mejoraDe=c.mejora_de)


def completo(c: Caso) -> ActividadCompleta:
    return ActividadCompleta(id=c.id, titulo=c.titulo, modulo=c.modulo, instrucciones=c.situacion, apartados=apartados(c),
                             indicaciones=c.personaje, rubrica=c.rubrica, rubricaVisible=c.rubrica_visible,
                             publicado=c.publicado, tipo=c.tipo or "entrega", mejoraDe=c.mejora_de)


def _slug(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:60] or "actividad"


def _comprobar_mejora(db: Session, d: ActividadEntrada, propia: str | None) -> None:
    if not d.mejoraDe:
        return
    base = db.get(Caso, d.mejoraDe.actividad)
    if not base or base.id == propia or base.mejora_de:
        raise HTTPException(422, "La actividad de mejora tiene que estar enlazada a una actividad normal que exista.")
    ids = {r["id"] for r in base.rubrica}
    if not set(d.mejoraDe.criterios) <= ids:
        raise HTTPException(422, "Algún criterio elegido ya no existe en la rúbrica de esa actividad.")


def _aplicar(c: Caso, d: ActividadEntrada) -> None:
    c.titulo, c.modulo, c.situacion = d.titulo.strip(), d.modulo.strip(), d.instrucciones.strip()
    c.personaje = d.indicaciones.strip()
    c.saludo = "\n".join(a.strip() for a in d.apartados if a.strip())
    c.rubrica = [r.model_dump() for r in d.rubrica]
    c.rubrica_visible, c.publicado = d.rubricaVisible, d.publicado
    c.tipo = d.tipo
    c.mejora_de = d.mejoraDe.model_dump() if d.mejoraDe else None
    if c.mejora_de:
        c.tipo = "entrega"  # una actividad de mejora siempre se entrega por escrito


@router.get("/casos")
def listar(u: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    casos = db.scalars(select(Caso).order_by(Caso.titulo)).all()
    if u.rol == "profe":
        return [completo(c) for c in casos]
    # Las actividades de mejora no aparecen en la lista: Galena las propone a cada alumno según su valoración.
    return [para_alumno(c) for c in casos if c.publicado and not c.mejora_de]


@router.post("/casos", response_model=ActividadCompleta)
def crear(d: ActividadEntrada, _: Profesor = Depends(solo_profe), db: Session = Depends(get_db)):
    base = d.id or _slug(d.titulo)
    cid, n = base, 2
    while db.get(Caso, cid):
        cid, n = f"{base}-{n}", n + 1
    _comprobar_mejora(db, d, cid)
    c = Caso(id=cid)
    _aplicar(c, d)
    db.add(c)
    db.commit()
    return completo(c)


@router.put("/casos/{caso_id}", response_model=ActividadCompleta)
def editar(caso_id: str, d: ActividadEntrada, _: Profesor = Depends(solo_profe), db: Session = Depends(get_db)):
    c = db.get(Caso, caso_id)
    if not c:
        raise HTTPException(404, "Actividad no encontrada.")
    _comprobar_mejora(db, d, caso_id)
    _aplicar(c, d)
    db.commit()
    return completo(c)


@router.delete("/casos/{caso_id}")
def eliminar(caso_id: str, _: Profesor = Depends(solo_profe), db: Session = Depends(get_db)):
    c = db.get(Caso, caso_id)
    if not c:
        raise HTTPException(404, "Actividad no encontrada.")
    if db.scalar(select(Sesion.id).where(Sesion.caso_id == caso_id).limit(1)):
        # Hay entregas de esta actividad: se oculta en vez de borrarla.
        c.publicado = False
        db.commit()
        return {"archivado": True}
    db.delete(c)
    db.commit()
    return {"eliminado": True}
