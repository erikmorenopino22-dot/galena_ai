"""Lectura de cuentas de Instagram con la API oficial de Meta (Business Discovery).

Business Discovery permite que la cuenta profesional del centro consulte los
datos públicos de otras cuentas profesionales (empresa o creador): perfil y
últimas publicaciones. No sirve para cuentas personales ni privadas.

La conexión (ID de la cuenta del centro y clave de acceso) se guarda en la
base de datos desde la pestaña Grupos; la guía está en CONECTAR_INSTAGRAM.md.
Es lo único de Galena que necesita internet en el momento de usarlo.
"""
import re
from datetime import date, datetime, timezone

import httpx
from sqlalchemy.orm import Session

from .models import Ajuste

CLAVE = "instagram"
VERSION_API = "v27.0"
PUBLICACIONES = 12

CAMPOS_PERFIL = "username,name,biography,website,followers_count,follows_count,media_count"
CAMPOS_MEDIA = "caption,media_type,media_product_type,timestamp,like_count,comments_count,permalink"
# Si la API rechaza algún campo, se reintenta con estos, que siempre están disponibles.
CAMPOS_PERFIL_MIN = "username,biography,followers_count,media_count"
CAMPOS_MEDIA_MIN = "caption,media_type,timestamp,like_count,comments_count"

RE_USUARIO = re.compile(r"^[A-Za-z0-9._]{1,30}$")
TIPOS = {"IMAGE": "imagen", "VIDEO": "vídeo", "CAROUSEL_ALBUM": "carrusel"}


class ErrorInstagram(Exception):
    """Mensaje pensado para mostrarse tal cual al alumno o a la profesora."""


# ---------- configuración ----------

def config(db: Session) -> dict:
    a = db.get(Ajuste, CLAVE)
    return dict(a.valor) if a else {}


def guardar_config(db: Session, ig_user_id: str, token: str, version: str | None = None) -> None:
    a = db.get(Ajuste, CLAVE) or Ajuste(clave=CLAVE, valor={})
    a.valor = {**(a.valor or {}), "ig_user_id": ig_user_id.strip(), "token": token.strip(), "version": (version or VERSION_API).strip(),
               "actualizado": datetime.now(timezone.utc).isoformat(timespec="minutes")}
    db.merge(a)
    db.commit()


def configurada(db: Session) -> bool:
    c = config(db)
    return bool(c.get("ig_user_id") and c.get("token"))


# ---------- método de lectura ----------
# "meta": API oficial (Business Discovery). "navegador": un navegador con la sesión de una
# cuenta de Instagram del centro (instagram_web.py). Lo elige el profesorado en la pestaña Grupos.

def modo(db: Session) -> str:
    # La pantalla solo ofrece el navegador; la API de Meta queda en el código por si se recupera.
    return "meta" if config(db).get("modo") == "meta" else "navegador"


def guardar_modo(db: Session, m: str) -> None:
    a = db.get(Ajuste, CLAVE) or Ajuste(clave=CLAVE, valor={})
    a.valor = {**(a.valor or {}), "modo": m}
    db.merge(a)
    db.commit()


def leer(db: Session, enlace: str, cliente: httpx.Client | None = None, imagenes: int = 4) -> dict:
    """Lee la cuenta con el método elegido. Con el navegador, devuelve también las imágenes
    («imagenes_b64», solo en memoria)."""
    if modo(db) == "navegador":
        from . import instagram_web
        return instagram_web.leer_cuenta(enlace, imagenes)
    return leer_cuenta(db, enlace, cliente)


# ---------- enlace -> usuario ----------

def extraer_usuario(enlace: str) -> str:
    """Admite https://www.instagram.com/usuario/, instagram.com/usuario?igsh=..., @usuario o usuario."""
    t = (enlace or "").strip()
    m = re.search(r"instagram\.com/([^/?#\s]+)", t, re.I)
    usuario = m.group(1) if m else t.lstrip("@")
    usuario = usuario.strip().strip("/")
    if usuario.lower() in ("p", "reel", "reels", "stories", "explore", "accounts", ""):
        raise ErrorInstagram("Ese enlace no es el de un perfil. Copia el enlace de tu perfil, por ejemplo https://www.instagram.com/farmacia_ejemplo/")
    if not RE_USUARIO.match(usuario):
        raise ErrorInstagram("No reconozco ese enlace. Copia el enlace de tu perfil, por ejemplo https://www.instagram.com/farmacia_ejemplo/")
    return usuario


# ---------- lectura ----------

def _pedir(c: httpx.Client, cfg: dict, usuario: str, perfil: str, media: str) -> httpx.Response:
    campos = f"business_discovery.username({usuario}){{{perfil},media.limit({PUBLICACIONES}){{{media}}}}}"
    return c.get(f"https://graph.facebook.com/{cfg.get('version') or VERSION_API}/{cfg['ig_user_id']}",
                 params={"fields": campos, "access_token": cfg["token"]})


def _error(r: httpx.Response, usuario: str) -> ErrorInstagram:
    try:
        e = r.json().get("error", {})
    except ValueError:
        e = {}
    codigo, texto = e.get("code"), (e.get("message") or "").lower()
    if codigo == 190 or "access token" in texto or "session has expired" in texto:
        return ErrorInstagram("La conexión del centro con Instagram ha caducado. Avisa a tu profesora para que la renueve.")
    if codigo in (4, 17, 32, 613) or "limit" in texto:
        return ErrorInstagram("Instagram está limitando las consultas en este momento. Espera unos minutos y vuelve a intentarlo.")
    return ErrorInstagram(f"No se puede leer la cuenta @{usuario}. Comprueba que existe, que es pública y que es una cuenta "
                          "profesional (de empresa o de creador): en Instagram, Configuración > Tipo de cuenta.")


def leer_cuenta(db: Session, enlace: str, cliente: httpx.Client | None = None) -> dict:
    """Devuelve los datos públicos de la cuenta, listos para guardar."""
    cfg = config(db)
    if not (cfg.get("ig_user_id") and cfg.get("token")):
        raise ErrorInstagram("Galena todavía no está conectada con Instagram. Avisa a tu profesora.")
    usuario = extraer_usuario(enlace)
    propio = cliente is None
    c = cliente or httpx.Client(timeout=20)
    try:
        try:
            r = _pedir(c, cfg, usuario, CAMPOS_PERFIL, CAMPOS_MEDIA)
            if r.status_code >= 400 and (r.json().get("error", {}).get("code") == 100) and "field" in r.text.lower():
                r = _pedir(c, cfg, usuario, CAMPOS_PERFIL_MIN, CAMPOS_MEDIA_MIN)
        except httpx.HTTPError as e:
            raise ErrorInstagram("No hay conexión con Instagram desde el ordenador de Galena. Comprueba que tiene internet.") from e
        if r.status_code >= 400:
            raise _error(r, usuario)
        d = r.json().get("business_discovery") or {}
        if not d:
            raise _error(r, usuario)
    finally:
        if propio:
            c.close()
    publicaciones = []
    for m in (d.get("media") or {}).get("data", []):
        publicaciones.append({
            "tipo": "reel" if m.get("media_product_type") == "REELS" else TIPOS.get(m.get("media_type"), (m.get("media_type") or "").lower()),
            "fecha": (m.get("timestamp") or "")[:10],
            "texto": m.get("caption") or "",
            "me_gusta": m.get("like_count"),
            "comentarios": m.get("comments_count"),
            "enlace": m.get("permalink") or "",
        })
    return {
        "usuario": d.get("username") or usuario,
        "nombre": d.get("name") or "",
        "biografia": d.get("biography") or "",
        "web": d.get("website") or "",
        "seguidores": d.get("followers_count"),
        "seguidos": d.get("follows_count"),
        "publicaciones_total": d.get("media_count"),
        "publicaciones": publicaciones,
        "leida": datetime.now(timezone.utc).isoformat(timespec="minutes"),
    }


# ---------- ficha para Galena ----------

def _hashtags(t: str) -> list[str]:
    return re.findall(r"#[\wáéíóúüñÁÉÍÓÚÜÑ]+", t)


def _menciones(t: str) -> list[str]:
    return re.findall(r"@[\w.]+", t)


def resumen_calculado(datos: dict, hoy: date | None = None) -> list[str]:
    """Cifras ya calculadas (la IA local se equivoca con las cuentas): frecuencia, formatos e interacción."""
    hoy = hoy or date.today()
    pubs = datos["publicaciones"]
    fechas = []
    for p in pubs:
        try:
            fechas.append(date.fromisoformat((p.get("fecha") or "")[:10]))
        except ValueError:
            pass
    lineas = ["Datos calculados por Galena (fíate de ellos):"]
    if fechas:
        ult30 = sum(1 for f in fechas if (hoy - f).days <= 30)
        lineas.append(f"- Publicaciones en los últimos 30 días: {ult30}. La más reciente es de hace {(hoy - max(fechas)).days} días.")
        if len(fechas) > 1:
            dias = (max(fechas) - min(fechas)).days
            lineas.append(f"- Las {len(fechas)} últimas publicaciones abarcan {dias} días (una cada {dias / (len(fechas) - 1):.1f} días de media).")
    videos = sum(1 for p in pubs if p["tipo"] in ("reel", "vídeo"))
    carruseles = sum(1 for p in pubs if p["tipo"] == "carrusel")
    lineas.append(f"- Vídeos o reels: {videos} de {len(pubs)} ({round(100 * videos / len(pubs))} %). Carruseles: {carruseles}.")
    gustas = [p["me_gusta"] for p in pubs if isinstance(p.get("me_gusta"), int)]
    coments = [p["comentarios"] for p in pubs if isinstance(p.get("comentarios"), int)]
    if gustas or coments:
        mg = sum(gustas) / len(gustas) if gustas else 0
        mc = sum(coments) / len(coments) if coments else 0
        linea = f"- Media por publicación: {mg:.1f} me gusta y {mc:.1f} comentarios"
        if datos.get("seguidores"):
            linea += f"; tasa de interacción: {100 * (mg + mc) / datos['seguidores']:.1f} % de los seguidores"
        lineas.append(linea + ".")
    con_h = sum(1 for p in pubs if _hashtags(p["texto"]))
    con_m = sum(1 for p in pubs if _menciones(p["texto"]))
    lineas.append(f"- Publicaciones con hashtags: {con_h} de {len(pubs)}. Con menciones (@): {con_m} de {len(pubs)}.")
    return lineas


def ficha(datos: dict) -> str:
    """Resumen de la cuenta en texto, que es lo que lee Galena para valorar."""
    def n(v):
        return "no disponible" if v is None else str(v)
    lineas = [
        f"Usuario (handle): @{datos['usuario']}",
        f"Nombre del perfil: {datos['nombre'] or '(no disponible)'}",
        f"Biografía: {datos['biografia'] or '(vacía)'}",
        f"Enlace en el perfil: {datos['web'] or '(ninguno)'}",
        *([f"Categoría del perfil: {datos['categoria']}"] if datos.get("categoria") else []),
        *([f"Foto de perfil (la ha mirado Galena): {datos['foto_perfil']}"] if datos.get("foto_perfil") else []),
        *([f"Historias destacadas: {datos['destacadas']}"] if datos.get("destacadas") is not None else []),
        f"Seguidores: {n(datos['seguidores'])} · Seguidos: {n(datos['seguidos'])} · Publicaciones en total: {n(datos['publicaciones_total'])}",
        "",
    ]
    pubs = datos["publicaciones"]
    if not pubs:
        lineas.append("La cuenta no tiene publicaciones.")
    else:
        tipos = {}
        for p in pubs:
            tipos[p["tipo"]] = tipos.get(p["tipo"], 0) + 1
        lineas.append(f"Últimas {len(pubs)} publicaciones: " + ", ".join(f"{v} {k}" for k, v in tipos.items()) + ".")
        lineas += resumen_calculado(datos)
        for i, p in enumerate(pubs, 1):
            lineas += [
                "",
                f"Publicación {i} ({p['tipo']}, {p['fecha'] or 'fecha desconocida'}) · me gusta: {n(p['me_gusta'])} · comentarios: {n(p['comentarios'])}",
                f"Texto: {p['texto'] or '(sin texto)'}",
            ]
            if p.get("imagen"):
                lineas.append(f"Lo que se ve en la imagen{' (portada del vídeo)' if p['tipo'] in ('reel', 'vídeo') else ''} "
                              f"(lo ha mirado Galena): {p['imagen']}")
            h, m = _hashtags(p["texto"]), _menciones(p["texto"])
            if h:
                lineas.append("Hashtags: " + " ".join(h))
            if m:
                lineas.append("Menciones: " + " ".join(m))
    vistas = sum(1 for p in pubs if p.get("imagen"))
    if datos.get("metodo") == "navegador":
        total = datos.get("publicaciones_total")
        lineas += ["", f"Se han podido leer {len(pubs)} publicaciones"
                   + (f" de las {min(total, PUBLICACIONES)} más recientes" if total else "") + ". "
                   + (f"Galena ha mirado las imágenes de las {vistas} más recientes; de los vídeos y reels solo ve la portada, "
                      "no el vídeo. Lo que no aparece aquí no se ha podido comprobar." if vistas else
                      "No se han podido mirar las imágenes: valora solo con los textos y los datos.")]
    return "\n".join(lineas)
