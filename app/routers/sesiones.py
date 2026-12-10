import copy
import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import instagram, instagram_web, progreso, prompts
from ..config import get_settings
from ..valoracion import evaluar, mirar_imagenes as describir_imagenes, resumen, valorar
from ..db import get_db
from ..deps import Usuario, solo_alumno, solo_profe, usuario_actual
from ..limites import consumir_mensaje_ia
from ..llm import get_ia
from ..models import Alumno, Caso, Grupo, Profesor, Sesion
from ..schemas import Entrega, NotaProfe, NuevaSesion, Respuesta, SesionOut, SesionResumen
from . import instagram as rutas_instagram
from .casos import apartados

router = APIRouter(prefix="/api", tags=["entregas"])
NIVELES = {"logrado", "parcial", "no_logrado"}
MAX_CARACTERES_APARTADO = 3000


def campos(s: Sesion) -> list[dict]:
    """Los apartados de la entrega. Una práctica antigua del simulador de mostrador no tiene."""
    for m in s.mensajes:
        if m.get("r") == "entrega":
            return m["campos"]
    return []


def estadisticas(s: Sesion) -> str:
    """Lo que el alumno escribe de sus estadísticas de Instagram (segundo apartado de la actividad de cuenta)."""
    cs = campos(s)
    return cs[1]["texto"].strip() if len(cs) > 1 else ""


def cuenta(s: Sesion) -> dict | None:
    """Lo último que Galena leyó de la cuenta de Instagram del alumno."""
    for m in reversed(s.mensajes):
        if m.get("r") == "cuenta":
            return {k: v for k, v in m.items() if k != "r"}
    return None


def _leer_cuenta(db: Session, s: Sesion, mirar_imagenes: bool = False, avanzar: bool = False) -> dict:
    """Lee la cuenta del enlace entregado y guarda lo leído en la entrega.
    Con mirar_imagenes (al entregar), Galena mira además las imágenes de las publicaciones
    más recientes, si el método de lectura las trae (navegador)."""
    enlace = campos(s)[0]["texto"] if campos(s) else ""
    if not enlace.strip():
        raise HTTPException(409, "Pega primero el enlace de tu cuenta de Instagram.")
    n = get_settings().instagram_imagenes
    if avanzar:
        progreso.poner(s.id, 3, "Leyendo tu cuenta de Instagram…")
    try:
        datos = copy.deepcopy(instagram.leer(db, enlace, rutas_instagram.cliente_http, imagenes=n))
    except instagram.ErrorInstagram as e:
        raise HTTPException(400, str(e))
    imagenes = datos.pop("imagenes_b64", None) or []
    if avanzar:
        progreso.poner(s.id, 25, "Cuenta leída")
    if mirar_imagenes and imagenes:
        describir_imagenes(datos, imagenes, progreso.tramo(s.id, 25, 45, "Mirando las imágenes ({hechos} de {total})…") if avanzar else None)
    leida = {"r": "cuenta", "datos": datos, "ficha": instagram.ficha(datos)}
    s.mensajes = [m for m in s.mensajes if m.get("r") != "cuenta"] + [leida]
    db.commit()
    return leida


def hilo(s: Sesion) -> dict | None:
    """Actividad de comunidad: la conversación con los seguidores (una vez publicada)."""
    for m in s.mensajes:
        if m.get("r") == "hilo":
            # Copia profunda: si se modificara en el sitio, SQLAlchemy no vería el cambio al guardarlo.
            return copy.deepcopy({k: v for k, v in m.items() if k != "r"})
    return None


def _guardar_hilo(s: Sesion, h: dict) -> None:
    s.mensajes = [m for m in s.mensajes if m.get("r") != "hilo"] + [{"r": "hilo", **h}]


def material(s: Sesion) -> list[dict]:
    """Lo que Galena valora, con lo ya guardado (sin volver a leer Instagram)."""
    if s.caso.tipo == "comunidad" and hilo(s):
        h = hilo(s)
        pub = prompts.publicacion_texto(h["publicacion"]) if h.get("publicacion") else campos(s)[0]["texto"]
        return [{"apartado": "Publicación del alumno (leída de Instagram)", "texto": pub},
                {"apartado": "Comentario del seguidor y respuestas del alumno", "texto": prompts.hilo_texto(h)}]
    if s.caso.tipo == "cuenta" and cuenta(s):
        leida = cuenta(s)
        return [*campos(s), {"apartado": f"Datos leídos de Instagram ({leida['datos']['leida'][:10]})", "texto": leida["ficha"]}]
    return campos(s)


def _para_galena(db: Session, s: Sesion, releer: bool) -> list[dict]:
    """Lo que Galena valora: los apartados escritos o, en una actividad de cuenta, la cuenta leída."""
    if s.caso.tipo != "cuenta":
        return material(s)
    try:
        usuario = instagram.extraer_usuario(campos(s)[0]["texto"])
    except instagram.ErrorInstagram as e:
        raise HTTPException(400, str(e))
    previa = cuenta(s)
    if releer or not previa or previa["datos"]["usuario"].lower() != usuario.lower():
        previa = _leer_cuenta(db, s, mirar_imagenes=releer, avanzar=releer)
    return [{"apartado": "Enlace de la cuenta", "texto": campos(s)[0]["texto"]},
            {"apartado": f"Datos leídos de Instagram ({previa['datos']['leida'][:10]})", "texto": previa["ficha"]},
            {"apartado": "Estadísticas que cuenta el alumno (no se ven desde fuera)",
             "texto": estadisticas(s) or "(el alumno no ha escrito nada)"}]


def propuesta(s: Sesion) -> dict | None:
    """Si es una actividad de mejora que propuso Galena: de qué valoración sale y por qué."""
    for m in s.mensajes:
        if m.get("r") == "propuesta":
            return {k: v for k, v in m.items() if k != "r"}
    return None


def _mejoras_de(db: Session, s: Sesion) -> list[Sesion]:
    q = select(Sesion).where(Sesion.alumno_id == s.alumno_id, Sesion.id != s.id, Sesion.inicio >= s.inicio)
    return [m for m in db.scalars(q.order_by(Sesion.id)) if (propuesta(m) or {}).get("origen") == s.id]


MAX_MEJORAS = 3


def proponer_mejoras(db: Session, s: Sesion) -> None:
    """Tras valorar una actividad, Galena propone las actividades de mejora que trabajan
    los criterios que no ha logrado, con lo que ha encontrado y una idea para mejorarlo."""
    if s.caso.mejora_de or not s.propuesta_ia:
        return
    rubrica = {r["id"]: r for r in s.rubrica}
    flojos = {c["id"]: c for c in s.propuesta_ia["criterios"] if c["nivel"] != "logrado" and c["id"] in rubrica
              # lo que Galena no ha podido comprobar lo revisa la profesora: no es motivo para proponer nada
              and not (c.get("encontrado") or "").lower().startswith("no se puede comprobar")}
    if not flojos:
        return
    candidatas = []
    for c in db.scalars(select(Caso).where(Caso.publicado.is_(True))):
        enlace = c.mejora_de or {}
        if enlace.get("actividad") != s.caso_id:
            continue
        comunes = [i for i in enlace.get("criterios", []) if i in flojos]
        if comunes:
            # Primero las que trabajan más criterios no logrados y los que tienen menos puntos.
            candidatas.append((-len(comunes), sum(flojos[i]["puntos"] for i in comunes), c.titulo, c, comunes))
    en_curso = set(db.scalars(select(Sesion.caso_id).where(Sesion.alumno_id == s.alumno_id,
                                                            Sesion.estado == "en_curso")))
    creadas = 0
    for *_, c, comunes in sorted(candidatas, key=lambda x: x[:3]):
        if creadas >= MAX_MEJORAS:
            break
        if c.id in en_curso:  # ya la tiene empezada
            continue
        motivo = {"r": "propuesta", "origen": s.id, "origen_titulo": s.caso_titulo, "criterios": [
            {"texto": rubrica[i]["texto"], "puntos": flojos[i]["puntos"], "max": float(rubrica[i]["puntos"]),
             "razonamiento": flojos[i].get("razonamiento", ""), "mejora": flojos[i].get("mejora", "")}
            for i in comunes]}
        vacia = [{"apartado": a, "texto": ""} for a in apartados(c)]
        db.add(Sesion(alumno_id=s.alumno_id, caso_id=c.id, caso_titulo=c.titulo, rubrica=list(c.rubrica),
                      idioma=s.idioma, mensajes=[motivo, {"r": "entrega", "campos": vacia}]))
        en_curso.add(c.id)
        creadas += 1


def _con_campos(s: Sesion, nuevos: list[dict]) -> list[dict]:
    return [{"r": "entrega", "campos": nuevos} if m.get("r") == "entrega" else m for m in s.mensajes]


def _max(s: Sesion) -> float:
    return sum(float(r["puntos"]) for r in s.rubrica)


def _total_ia(s: Sesion) -> float | None:
    return sum(c["puntos"] for c in s.propuesta_ia["criterios"]) if s.propuesta_ia else None


def _total_profe(s: Sesion) -> float | None:
    if not s.evaluacion_profe:
        return None
    return sum(float(s.evaluacion_profe["puntos"].get(r["id"], 0)) for r in s.rubrica)


def nota(s: Sesion) -> dict | None:
    """Puntuación simplificada (total y por bloques): la de la profesora si ya la ha puesto; si no, la de Galena."""
    if s.evaluacion_profe:
        criterios = [{"id": r["id"], "puntos": float(s.evaluacion_profe["puntos"].get(r["id"], 0)), "nivel": "revisado"}
                     for r in s.rubrica]
    elif s.propuesta_ia:
        criterios = s.propuesta_ia["criterios"]
    else:
        return None
    return {**resumen(s.rubrica, criterios), "de": "profesora" if s.evaluacion_profe else "galena"}


def _out(s: Sesion, para_profe: bool, db: Session | None = None) -> SesionOut:
    ver_rubrica = para_profe or s.caso.rubrica_visible or s.estado != "en_curso"
    return SesionOut(
        id=s.id, caso_id=s.caso_id, caso_titulo=s.caso_titulo, modulo=s.caso.modulo, instrucciones=s.caso.situacion,
        rubrica=s.rubrica if ver_rubrica else [], estado=s.estado, idioma=s.idioma, pistas=s.pistas,
        tipo=s.caso.tipo or "entrega", cuenta=cuenta(s) if para_profe else None, hilo=hilo(s), campos=campos(s), nota=nota(s),
        mensajes=[m for m in s.mensajes if m.get("r") in ("cliente", "alumno")],
        propuesta_ia=s.propuesta_ia, evaluacion_profe=s.evaluacion_profe, propuesta=propuesta(s),
        mejoras_propuestas=[{"id": m.id, "titulo": m.caso_titulo, "estado": m.estado,
                             "criterios": [c["texto"] for c in propuesta(m)["criterios"]]} for m in _mejoras_de(db, s)]
        if db else [],
        inicio=s.inicio, fin=s.fin,
        alias=s.alumno.alias if para_profe else None, grupo=s.alumno.grupo.nombre if para_profe else None,
    )


def _resumen(s: Sesion, para_profe: bool) -> SesionResumen:
    motivo = propuesta(s)
    return SesionResumen(
        es_mejora=motivo is not None, origen_titulo=motivo["origen_titulo"] if motivo else None,
        id=s.id, caso_id=s.caso_id, caso_titulo=s.caso_titulo, estado=s.estado, inicio=s.inicio, fin=s.fin,
        puntos_ia=_total_ia(s), puntos_profe=_total_profe(s), puntos_max=_max(s), nota=nota(s),
        alias=s.alumno.alias if para_profe else None, grupo=s.alumno.grupo.nombre if para_profe else None,
    )


def _sesion_visible(db: Session, sesion_id: int, u: Usuario) -> Sesion:
    s = db.get(Sesion, sesion_id)
    if s:
        if u.rol == "alumno" and s.alumno_id == u.alumno.id:
            return s
        if u.rol == "profe" and s.alumno.grupo.profesor_id == u.profesor.id:
            return s
    raise HTTPException(404, "Entrega no encontrada.")


def _sesion_propia_en_curso(db: Session, sesion_id: int, alumno: Alumno) -> Sesion:
    s = db.get(Sesion, sesion_id)
    if not s or s.alumno_id != alumno.id:
        raise HTTPException(404, "Entrega no encontrada.")
    if s.estado != "en_curso":
        raise HTTPException(409, "Este trabajo ya está entregado.")
    if not campos(s):
        raise HTTPException(409, "Esta práctica es del antiguo simulador de mostrador y ya no se puede continuar.")
    return s


# ---------- alumnado ----------

@router.post("/sesiones", response_model=SesionOut)
def empezar(d: NuevaSesion, alumno: Alumno = Depends(solo_alumno), db: Session = Depends(get_db)):
    caso = db.get(Caso, d.caso_id)
    if not caso or not caso.publicado:
        raise HTTPException(404, "Esa actividad no está disponible.")
    vacia = [{"apartado": a, "texto": ""} for a in apartados(caso)]
    s = Sesion(alumno_id=alumno.id, caso_id=caso.id, caso_titulo=caso.titulo, rubrica=list(caso.rubrica),
               idioma=d.idioma, mensajes=[{"r": "entrega", "campos": vacia}])
    db.add(s)
    db.commit()
    return _out(s, False, db)


@router.get("/sesiones", response_model=list[SesionResumen])
def mis_sesiones(alumno: Alumno = Depends(solo_alumno), db: Session = Depends(get_db)):
    q = select(Sesion).where(Sesion.alumno_id == alumno.id).order_by(Sesion.inicio.desc())
    return [_resumen(s, False) for s in db.scalars(q)]


@router.get("/sesiones/{sesion_id}", response_model=SesionOut)
def ver(sesion_id: int, u: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    return _out(_sesion_visible(db, sesion_id, u), u.rol == "profe", db)


@router.put("/sesiones/{sesion_id}/entrega", response_model=SesionOut)
def guardar(sesion_id: int, d: Entrega, alumno: Alumno = Depends(solo_alumno), db: Session = Depends(get_db)):
    """Guarda el borrador. No usa la IA."""
    s = _sesion_propia_en_curso(db, sesion_id, alumno)
    if hilo(s):
        raise HTTPException(409, "Tu publicación ya está publicada. Ahora responde a los comentarios.")
    actuales = campos(s)
    if len(d.textos) != len(actuales):
        raise HTTPException(422, "La entrega no tiene los mismos apartados que la actividad. Recarga la página.")
    for t, c in zip(d.textos, actuales):
        if len(t) > MAX_CARACTERES_APARTADO:
            raise HTTPException(422, f"El apartado «{c['apartado'][:60]}» es demasiado largo (máximo {MAX_CARACTERES_APARTADO} caracteres).")
    s.mensajes = _con_campos(s, [{"apartado": c["apartado"], "texto": t.strip()} for c, t in zip(actuales, d.textos)])
    db.commit()
    return _out(s, False, db)


def _sin_contenido(s: Sesion) -> bool:
    return not any(c["texto"].strip() for c in campos(s))


MAX_RESPUESTAS = 3  # respuestas de la farmacia por comentario


def _limpio(texto, largo: int) -> str:
    return " ".join(str(texto or "").split())[:largo]


@router.post("/sesiones/{sesion_id}/publicar", response_model=SesionOut)
def publicar(sesion_id: int, alumno: Alumno = Depends(solo_alumno), db: Session = Depends(get_db)):
    """Actividad de comunidad: Galena lee la publicación del enlace, mira su imagen y escribe
    el comentario de un seguidor con dudas sobre ella."""
    s = _sesion_propia_en_curso(db, sesion_id, alumno)
    if s.caso.tipo != "comunidad":
        raise HTTPException(409, "Esta actividad no es de comunidad.")
    if hilo(s):
        raise HTTPException(409, "Galena ya ha leído tu publicación.")
    progreso.iniciar(s.id, "Leyendo tu publicación…")
    try:
        return _publicar(db, s, alumno)
    finally:
        progreso.terminar(s.id)


def _publicar(db: Session, s: Sesion, alumno: Alumno):
    try:
        pub = copy.deepcopy(instagram_web.leer_publicacion(campos(s)[0]["texto"]))
    except instagram.ErrorInstagram as e:
        raise HTTPException(400, str(e))
    imagen = pub.pop("imagen_b64", None)
    consumir_mensaje_ia(alumno.id)
    progreso.poner(s.id, 35, "Galena está mirando la imagen…")
    if imagen:
        vista = get_ia().describir_imagenes([imagen], prompts.describir_imagenes([pub]))
        if vista and vista[0]:
            pub["imagen"] = vista[0][:600]
    tipos = ["dudas"]
    progreso.poner(s.id, 65, "Un seguidor está escribiendo un comentario…")
    bruto = get_ia().json(prompts.comentarios(s.caso_titulo, prompts.publicacion_texto(pub), s.caso.personaje, s.idioma, tipos),
                          prompts.ESQUEMA_COMENTARIOS, max_tokens=500)
    lista = []
    for n, c in enumerate([c for c in bruto.get("comentarios", []) if isinstance(c, dict)][:len(tipos)]):
        usuario = re.sub(r"[^a-z0-9._]", "", _limpio(c.get("usuario"), 30).lower().lstrip("@")) or f"seguidor{n + 1}"
        if not _limpio(c.get("texto"), 400):
            continue
        lista.append({"usuario": usuario, "quien": _limpio(c.get("quien"), 300), "tipo": tipos[n],
                      "texto": _limpio(c.get("texto"), 400), "respuestas": [], "cerrado": False})
    if not lista:
        raise HTTPException(502, "Galena no ha podido escribir el comentario. Pulsa otra vez en «Leer publicación».")
    _guardar_hilo(s, {"publicado": datetime.now(timezone.utc).isoformat(), "publicacion": pub, "comentarios": lista})
    db.commit()
    return _out(s, False, db)


@router.post("/sesiones/{sesion_id}/responder", response_model=SesionOut)
def responder(sesion_id: int, d: Respuesta, alumno: Alumno = Depends(solo_alumno), db: Session = Depends(get_db)):
    """El alumno responde a un comentario como la farmacia y Galena contesta como ese seguidor."""
    s = _sesion_propia_en_curso(db, sesion_id, alumno)
    h = hilo(s)
    if not h:
        raise HTTPException(409, "Pulsa primero «Leer publicación».")
    if d.comentario >= len(h["comentarios"]):
        raise HTTPException(404, "Ese comentario no existe.")
    c = h["comentarios"][d.comentario]
    if c["cerrado"]:
        raise HTTPException(409, f"La conversación con @{c['usuario']} ya ha terminado.")
    consumir_mensaje_ia(alumno.id)
    c["respuestas"].append({"de": "farmacia", "t": d.texto.strip()})
    pub = prompts.publicacion_texto(h["publicacion"]) if h.get("publicacion") else campos(s)[0]["texto"]
    r = get_ia().json(prompts.reaccion(pub, c, s.idioma), prompts.ESQUEMA_REACCION, max_tokens=250)
    contesta = _limpio(r.get("texto"), 400)
    if contesta:
        c["respuestas"].append({"de": "seguidor", "t": contesta})
    respondidas = sum(1 for x in c["respuestas"] if x["de"] == "farmacia")
    c["resuelto"] = bool(r.get("resuelto"))
    c["cerrado"] = c["resuelto"] or respondidas >= MAX_RESPUESTAS
    _guardar_hilo(s, h)
    db.commit()
    return _out(s, False, db)


@router.post("/sesiones/{sesion_id}/terminar", response_model=SesionOut)
def entregar(sesion_id: int, alumno: Alumno = Depends(solo_alumno), db: Session = Depends(get_db)):
    s = _sesion_propia_en_curso(db, sesion_id, alumno)
    if _sin_contenido(s):
        raise HTTPException(409, "Pega primero el enlace." if s.caso.tipo in ("cuenta", "comunidad")
                            else "La entrega está vacía. Rellena los apartados antes de entregar.")
    if s.caso.tipo == "comunidad":
        h = hilo(s)
        if not h:
            raise HTTPException(409, "Pulsa primero «Leer publicación» y responde al comentario.")
        sin = [c["usuario"] for c in h["comentarios"] if not any(r["de"] == "farmacia" for r in c["respuestas"])]
        if sin:
            raise HTTPException(409, "Responde antes a " + ", ".join("@" + u for u in sin) + ".")
    progreso.iniciar(s.id, "Preparando la evaluación…")
    try:
        return _entregar(db, s, alumno)
    finally:
        progreso.terminar(s.id)


@router.get("/sesiones/{sesion_id}/progreso")
def ver_progreso(sesion_id: int, alumno: Alumno = Depends(solo_alumno), db: Session = Depends(get_db)):
    """Cómo va la evaluación en curso (la pantalla lo pregunta cada segundo para pintar la barra)."""
    s = db.get(Sesion, sesion_id)
    if not s or s.alumno_id != alumno.id:
        raise HTTPException(404, "Entrega no encontrada.")
    return progreso.leer(sesion_id)


def _entregar(db: Session, s: Sesion, alumno: Alumno):
    para = _para_galena(db, s, releer=True)  # se evalúa la cuenta tal como está al entregar
    consumir_mensaje_ia(alumno.id)
    indicaciones = s.caso.personaje or ""
    motivo = propuesta(s)
    if motivo:  # actividad de mejora: Galena tiene en cuenta qué fallaba en la valoración anterior
        indicaciones = (indicaciones + "\n\n" + prompts.prompt_mejora(motivo["origen_titulo"], motivo["criterios"])).strip()
    desde = 45 if s.caso.tipo == "cuenta" else 5
    progreso.poner(s.id, desde, "Galena está puntuando los criterios…")
    bruto = evaluar(get_ia(), s.rubrica, lambda lote: prompts.evaluacion(
        s.caso_titulo, lote, para, indicaciones, s.idioma, tipo=s.caso.tipo or "entrega"),
        progreso.tramo(s.id, desde, 95, "Puntuando los criterios ({hechos} de {total} grupos)…"))
    progreso.poner(s.id, 96, "Preparando tus puntos a mejorar…")

    s.propuesta_ia = valorar(s.rubrica, bruto)
    s.estado = "entregada"
    s.fin = datetime.now(timezone.utc)
    proponer_mejoras(db, s)
    db.commit()
    return _out(s, False, db)


# ---------- profesorado ----------

@router.get("/entregas", response_model=list[SesionResumen])
def entregas(estado: str | None = None, grupo_id: int | None = None,
             profe: Profesor = Depends(solo_profe), db: Session = Depends(get_db)):
    q = (select(Sesion).join(Alumno).join(Grupo).where(Grupo.profesor_id == profe.id)
         .order_by(Sesion.inicio.desc()).limit(500))
    if estado:
        q = q.where(Sesion.estado == estado)
    if grupo_id:
        q = q.where(Grupo.id == grupo_id)
    return [_resumen(s, True) for s in db.scalars(q)]


@router.get("/entregas/excel")
def entregas_excel(estado: str | None = None, grupo_id: int | None = None,
                   profe: Profesor = Depends(solo_profe), db: Session = Depends(get_db)):
    """Las entregas (con los mismos filtros que la lista) en un Excel con la rúbrica de cada una."""
    from ..excel import libro
    q = (select(Sesion).join(Alumno).join(Grupo).where(Grupo.profesor_id == profe.id, Sesion.estado != "en_curso")
         .order_by(Grupo.nombre, Alumno.alias, Sesion.inicio).limit(500))
    if estado:
        q = q.where(Sesion.estado == estado)
    if grupo_id:
        q = q.where(Grupo.id == grupo_id)
    nombre = f"galena_resultados_{datetime.now():%Y%m%d_%H%M}.xlsx"
    return Response(libro(list(db.scalars(q))),
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{nombre}"'})


@router.put("/sesiones/{sesion_id}/nota", response_model=SesionOut)
def poner_nota(sesion_id: int, d: NotaProfe, profe: Profesor = Depends(solo_profe), db: Session = Depends(get_db)):
    s = _sesion_visible(db, sesion_id, Usuario("profe", profesor=profe))
    if s.estado == "en_curso":
        raise HTTPException(409, "El alumno todavía no ha entregado este trabajo.")
    puntos = {}
    for r in s.rubrica:
        maximo = float(r["puntos"])
        v = float(d.puntos.get(r["id"], 0))
        puntos[r["id"]] = maximo if maximo > 0 and v >= maximo / 2 else 0.0  # cada criterio es Sí o No
    s.evaluacion_profe = {"puntos": puntos, "comentario": d.comentario.strip(), "profesor": profe.nombre,
                          "fecha": datetime.now(timezone.utc).isoformat()}
    s.estado = "revisada"
    db.commit()
    return _out(s, True, db)
