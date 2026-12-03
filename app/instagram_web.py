"""Lectura de cuentas de Instagram con un navegador (Playwright + Chromium).

Alternativa a la API de Meta: Galena abre Instagram en un navegador sin
ventana, con la sesión de una cuenta de Instagram del centro, entra en el
perfil público que entrega el alumno y recoge lo que la propia web de
Instagram carga para mostrarlo: el perfil, las últimas publicaciones y sus
imágenes (las imágenes las mira después la IA de Galena).

Cómo se inicia sesión: una persona del centro ejecuta «Conectar Instagram.bat»
(scripts/conectar_instagram.py), entra a mano con la cuenta del centro y la
sesión queda guardada en la carpeta instagram_sesion/ de este ordenador. Galena
nunca ve ni guarda la contraseña.

Límites deliberados: una lectura cada vez, cada cuenta se lee como mucho una
vez cada media hora (después se reutiliza) y, si Instagram pide verificar la
cuenta, muestra un CAPTCHA o bloquea, Galena se detiene y lo avisa: no intenta
saltárselo.
"""
import base64
import importlib.util
import io
import json
import re
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from .instagram import ErrorInstagram, extraer_usuario

RAIZ = Path(__file__).resolve().parent.parent
CARPETA = RAIZ / "instagram_sesion"          # perfil del navegador con la sesión (contiene cookies: no compartir)
MARCA = CARPETA / "galena_sesion.json"       # quién inició sesión y cuándo
BASE = "https://www.instagram.com"           # las pruebas lo cambian por un servidor local
PUBLICACIONES = 12
REUTILIZAR_SEGUNDOS = 30 * 60
ESPERA_DATOS = 20                            # segundos máximos esperando a que la web cargue el perfil

_cerrojo = threading.Lock()
_cache: dict[str, tuple[float, dict]] = {}


# ---------- estado de la sesión ----------

def playwright_instalado() -> bool:
    return importlib.util.find_spec("playwright") is not None


def sesion() -> dict | None:
    """Datos de la sesión guardada ({"usuario", "fecha"}), o None si no hay."""
    try:
        return json.loads(MARCA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def guardar_marca(usuario: str) -> None:
    CARPETA.mkdir(exist_ok=True)
    MARCA.write_text(json.dumps({"usuario": usuario.lstrip("@"),
                                 "fecha": datetime.now(timezone.utc).isoformat(timespec="minutes")}), encoding="utf-8")


def marcar_caducada() -> None:
    try:
        MARCA.unlink()
    except OSError:
        pass


# ---------- extracción de los datos que carga la web ----------

def _recorrer(o):
    """Todos los diccionarios anidados de una respuesta JSON."""
    pila = [o]
    while pila:
        x = pila.pop()
        if isinstance(x, dict):
            yield x
            pila.extend(x.values())
        elif isinstance(x, list):
            pila.extend(x)


def _cuenta(d: dict, *claves):
    for k in claves:
        v = d.get(k)
        if isinstance(v, dict):
            v = v.get("count")
        if isinstance(v, int):
            return v
    return None


def _texto(d: dict) -> str:
    c = d.get("caption")
    if isinstance(c, dict):
        return c.get("text") or ""
    if isinstance(c, str):
        return c
    edges = (d.get("edge_media_to_caption") or {}).get("edges") or []
    return (edges[0].get("node") or {}).get("text", "") if edges else ""


def _imagen(d: dict) -> str:
    cands = (d.get("image_versions2") or {}).get("candidates") or []
    if cands:
        # La más pequeña que tenga al menos 600 px de ancho: suficiente para la IA y más rápida de descargar.
        buenas = sorted((c for c in cands if c.get("url")), key=lambda c: c.get("width") or 0)
        return next((c["url"] for c in buenas if (c.get("width") or 0) >= 600), buenas[-1]["url"] if buenas else "")
    return d.get("display_url") or d.get("thumbnail_src") or ""


def _tipo(d: dict) -> str:
    if d.get("product_type") == "clips" or d.get("clips_metadata"):
        return "reel"
    t = d.get("media_type")
    nombre = d.get("__typename") or ""
    if t == 8 or nombre in ("GraphSidecar", "XDTGraphSidecar") or d.get("carousel_media") or d.get("edge_sidecar_to_children"):
        return "carrusel"
    if t == 2 or d.get("is_video") or nombre in ("GraphVideo", "XDTGraphVideo"):
        return "vídeo"
    return "imagen"


def _hijos(d: dict) -> list[str]:
    hijos = [_imagen(h) for h in d.get("carousel_media") or []]
    hijos += [_imagen(e.get("node") or {}) for e in (d.get("edge_sidecar_to_children") or {}).get("edges") or []]
    return [u for u in hijos if u]


def _dueno(d: dict) -> str:
    for k in ("user", "owner"):
        u = d.get(k)
        if isinstance(u, dict) and u.get("username"):
            return u["username"].lower()
    return ""


def extraer(respuestas: list, usuario: str) -> dict:
    """Busca el perfil y las publicaciones de `usuario` en las respuestas JSON que cargó la web.
    Admite el formato antiguo (GraphQL: edge_...) y el nuevo (API v1: items con code/taken_at)."""
    u = usuario.lower()
    perfil: dict = {}
    publicaciones: dict[str, dict] = {}
    for r in respuestas:
        for d in _recorrer(r):
            if (d.get("username") or "").lower() == u and ("biography" in d or "full_name" in d):
                perfil.update({k: v for k, v in d.items() if v not in (None, "", [], {})})
            codigo = d.get("code") or d.get("shortcode")
            fecha = d.get("taken_at") or d.get("taken_at_timestamp")
            if codigo and isinstance(fecha, int) and (not _dueno(d) or _dueno(d) == u):
                previa = publicaciones.get(codigo, {})
                publicaciones[codigo] = {**previa, **{k: v for k, v in d.items() if v not in (None, "", [], {})}}
    if not perfil:
        return {}
    lista = []
    for codigo, d in publicaciones.items():
        fecha = d.get("taken_at") or d.get("taken_at_timestamp")
        lista.append({
            "tipo": _tipo(d),
            "fecha": datetime.fromtimestamp(fecha, timezone.utc).date().isoformat(),
            "texto": _texto(d),
            "me_gusta": _cuenta(d, "like_count", "edge_liked_by", "edge_media_preview_like"),
            "comentarios": _cuenta(d, "comment_count", "edge_media_to_comment", "edge_media_preview_comment"),
            "enlace": f"https://www.instagram.com/p/{codigo}/",
            "_orden": fecha,
            "_imagenes": ([_imagen(d)] if _imagen(d) else []) + _hijos(d)[1:3],
        })
    lista.sort(key=lambda p: p["_orden"], reverse=True)
    bio_links = perfil.get("bio_links") or []
    web = perfil.get("external_url") or (bio_links[0].get("url") if bio_links and isinstance(bio_links[0], dict) else "")
    return {
        "usuario": perfil.get("username") or usuario,
        "nombre": perfil.get("full_name") or "",
        "biografia": perfil.get("biography") or "",
        "web": web or "",
        "categoria": perfil.get("category_name") or perfil.get("category") or "",
        "seguidores": _cuenta(perfil, "follower_count", "edge_followed_by"),
        "seguidos": _cuenta(perfil, "following_count", "edge_follow"),
        "publicaciones_total": _cuenta(perfil, "media_count", "edge_owner_to_timeline_media"),
        "destacadas": _cuenta(perfil, "highlight_reel_count"),
        "_foto_perfil": perfil.get("profile_pic_url_hd") or (perfil.get("hd_profile_pic_url_info") or {}).get("url")
                        or perfil.get("profile_pic_url") or "",
        "privada": bool(perfil.get("is_private")),
        "profesional": perfil.get("is_professional_account", perfil.get("is_business_account")),
        "publicaciones": lista[:PUBLICACIONES],
    }


def _jsons_de_la_pagina(page) -> list:
    """Datos que Instagram incrusta en el propio HTML (<script type="application/json">)."""
    salida = []
    for texto in page.eval_on_selector_all('script[type="application/json"]', "els => els.map(e => e.textContent)"):
        if texto and ("biography" in texto or "taken_at" in texto):
            try:
                salida.append(json.loads(texto))
            except ValueError:
                pass
    return salida


# ---------- imágenes ----------

def _reducir(contenido: bytes, lado: int = 640) -> str | None:
    """JPEG en base64, como mucho de `lado` píxeles, para mandárselo a la IA."""
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(contenido)).convert("RGB")
        im.thumbnail((lado, lado))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=80)
        return base64.b64encode(buf.getvalue()).decode()
    except Exception:
        return None


def _descargar(ctx, url: str) -> str | None:
    try:
        r = ctx.request.get(url, timeout=15000)
        return _reducir(r.body()) if r.ok else None
    except Exception:
        return None


# ---------- lectura ----------

def leer_cuenta(enlace: str, imagenes: int = 4) -> dict:
    """Lee la cuenta como la vería una persona con la sesión del centro.

    Devuelve los mismos datos que la lectura con la API de Meta y, además,
    «imagenes_b64»: las imágenes de las `imagenes` publicaciones más recientes
    (solo en memoria; no se guardan)."""
    usuario = extraer_usuario(enlace)
    clave = usuario.lower()
    guardada = _cache.get(clave)
    if guardada and time.time() - guardada[0] < REUTILIZAR_SEGUNDOS:
        return guardada[1]
    if not sesion() or not playwright_instalado():
        raise ErrorInstagram("Galena todavía no está conectada con Instagram. Avisa a tu profesora: tiene que abrir "
                             "«Conectar Instagram» en el ordenador de Galena.")
    from playwright.sync_api import Error as ErrorPW
    from playwright.sync_api import sync_playwright

    with _cerrojo:  # una lectura cada vez: menos carga y menos riesgo de que Instagram bloquee
        try:
            with sync_playwright() as p:
                ctx = p.chromium.launch_persistent_context(
                    str(CARPETA), headless=True, locale="es-ES", viewport={"width": 1280, "height": 900})
                try:
                    datos = _leer(ctx, usuario, imagenes)
                finally:
                    ctx.close()
        except ErrorInstagram:
            raise
        except ErrorPW as e:
            texto = str(e)
            if "net::" in texto:
                raise ErrorInstagram("No hay conexión con Instagram desde el ordenador de Galena. Comprueba que tiene internet.") from e
            if "Executable doesn't exist" in texto or "playwright install" in texto:
                raise ErrorInstagram("Falta preparar el navegador de Galena. Avisa a tu profesora: tiene que abrir «Conectar Instagram» "
                                     "en el ordenador de Galena.") from e
            raise ErrorInstagram("Galena no ha podido abrir Instagram. Inténtalo otra vez dentro de un momento.") from e
    _cache[clave] = (time.time(), datos)
    return datos


def _leer(ctx, usuario: str, n_imagenes: int) -> dict:
    respuestas: list = []

    def al_responder(r):
        tipo = r.headers.get("content-type") or ""
        if ("graphql" in r.url or "/api/v1/" in r.url) and ("json" in tipo or "javascript" in tipo):
            try:
                respuestas.append(r.json())
            except Exception:
                pass

    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.on("response", al_responder)
    page.goto(f"{BASE}/{usuario}/", wait_until="domcontentloaded", timeout=30000)

    datos: dict = {}
    limite = time.time() + ESPERA_DATOS
    while time.time() < limite:
        url = page.url
        if "/accounts/login" in url:
            marcar_caducada()
            raise ErrorInstagram("La sesión de Instagram del centro ha caducado. Avisa a tu profesora: tiene que volver a abrir "
                                 "«Conectar Instagram» en el ordenador de Galena.")
        if "/challenge" in url or "/checkpoint" in url or "/suspended" in url:
            raise ErrorInstagram("Instagram pide verificar la cuenta del centro y Galena se ha detenido. Avisa a tu profesora: "
                                 "tiene que abrir «Conectar Instagram» y completar la verificación.")
        datos = extraer(respuestas + _jsons_de_la_pagina(page), usuario)
        total = datos.get("publicaciones_total") or 0
        if datos and (len(datos["publicaciones"]) >= min(PUBLICACIONES, total) or datos.get("privada")):
            break
        page.wait_for_timeout(700)
    if datos and len(datos["publicaciones"]) < min(PUBLICACIONES, datos.get("publicaciones_total") or 0):
        page.mouse.wheel(0, 2500)  # carga el resto de las últimas publicaciones, como al bajar en el perfil
        page.wait_for_timeout(2500)
        datos = extraer(respuestas + _jsons_de_la_pagina(page), usuario) or datos

    if not datos:
        texto = (page.inner_text("body") or "").lower() if page.query_selector("body") else ""
        if "no está disponible" in texto or "isn't available" in texto:
            raise ErrorInstagram(f"La cuenta @{usuario} no existe. Revisa el enlace.")
        raise ErrorInstagram(f"No se ha podido leer la cuenta @{usuario}. Puede que Instagram esté limitando las consultas: "
                             "espera unos minutos y vuelve a intentarlo.")
    if datos["privada"] and not datos["publicaciones"]:
        raise ErrorInstagram(f"La cuenta @{usuario} es privada. Tiene que ser pública para que Galena pueda valorarla.")

    # La foto de perfil y las imágenes de las publicaciones más recientes (la portada en los reels y vídeos).
    imagenes = []
    foto = datos.pop("_foto_perfil", "")
    if foto and n_imagenes:
        b64 = _descargar(ctx, foto)
        if b64:
            imagenes.append({"publicacion": -1, "b64": b64})  # -1 = foto de perfil
    for i, pub in enumerate(datos["publicaciones"][:n_imagenes]):
        for url in pub["_imagenes"][:1]:
            b64 = _descargar(ctx, url)
            if b64:
                imagenes.append({"publicacion": i, "b64": b64})
    for pub in datos["publicaciones"]:
        pub.pop("_imagenes", None)
        pub.pop("_orden", None)
    datos["imagenes_b64"] = imagenes
    datos["metodo"] = "navegador"
    datos["leida"] = datetime.now(timezone.utc).isoformat(timespec="minutes")
    return datos


# ---------- una publicación concreta (actividad de comunidad) ----------

def extraer_codigo(enlace: str) -> str:
    """Código de una publicación a partir de su enlace (instagram.com/p/…, /reel/… o /tv/…)."""
    m = re.search(r"instagram\.com/(?:[\w.]+/)?(?:p|reel|reels|tv)/([A-Za-z0-9_-]{2,60})", (enlace or "").strip())
    if not m:
        raise ErrorInstagram("Ese enlace no parece de una publicación de Instagram. Abre la publicación, pulsa los tres puntos "
                             "(…) > «Copiar enlace» y pégalo aquí.")
    return m.group(1)


def extraer_publicacion(respuestas: list, codigo: str) -> dict:
    """Busca la publicación `codigo` en las respuestas JSON que cargó la web."""
    datos: dict = {}
    for r in respuestas:
        for d in _recorrer(r):
            if (d.get("code") or d.get("shortcode")) == codigo and (d.get("taken_at") or d.get("taken_at_timestamp")):
                datos.update({k: v for k, v in d.items() if v not in (None, "", [], {})})
    if not datos:
        return {}
    fecha = datos.get("taken_at") or datos.get("taken_at_timestamp")
    return {"codigo": codigo, "usuario": _dueno(datos), "tipo": _tipo(datos), "texto": _texto(datos),
            "fecha": datetime.fromtimestamp(fecha, timezone.utc).date().isoformat(),
            "me_gusta": _cuenta(datos, "like_count", "edge_liked_by", "edge_media_preview_like"),
            "comentarios": _cuenta(datos, "comment_count", "edge_media_to_comment", "edge_media_preview_comment"),
            "enlace": f"https://www.instagram.com/p/{codigo}/", "_imagen": _imagen(datos)}


def leer_publicacion(enlace: str) -> dict:
    """Lee una publicación pública: texto, tipo, fecha y su imagen (en «imagen_b64», solo en memoria)."""
    codigo = extraer_codigo(enlace)
    guardada = _cache.get("p:" + codigo)
    if guardada and time.time() - guardada[0] < REUTILIZAR_SEGUNDOS:
        return guardada[1]
    if not sesion() or not playwright_instalado():
        raise ErrorInstagram("Galena todavía no está conectada con Instagram. Avisa a tu profesora: tiene que abrir "
                             "«Conectar Instagram» en el ordenador de Galena.")
    from playwright.sync_api import Error as ErrorPW
    from playwright.sync_api import sync_playwright
    with _cerrojo:
        try:
            with sync_playwright() as p:
                ctx = p.chromium.launch_persistent_context(
                    str(CARPETA), headless=True, locale="es-ES", viewport={"width": 1280, "height": 900})
                try:
                    datos = _leer_publicacion(ctx, codigo)
                finally:
                    ctx.close()
        except ErrorInstagram:
            raise
        except ErrorPW as e:
            if "net::" in str(e):
                raise ErrorInstagram("No hay conexión con Instagram desde el ordenador de Galena. Comprueba que tiene internet.") from e
            raise ErrorInstagram("Galena no ha podido abrir Instagram. Inténtalo otra vez dentro de un momento.") from e
    _cache["p:" + codigo] = (time.time(), datos)
    return datos


def _leer_publicacion(ctx, codigo: str) -> dict:
    respuestas: list = []

    def al_responder(r):
        tipo = r.headers.get("content-type") or ""
        if ("graphql" in r.url or "/api/v1/" in r.url) and ("json" in tipo or "javascript" in tipo):
            try:
                respuestas.append(r.json())
            except Exception:
                pass

    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.on("response", al_responder)
    page.goto(f"{BASE}/p/{codigo}/", wait_until="domcontentloaded", timeout=30000)
    datos: dict = {}
    limite = time.time() + ESPERA_DATOS
    while time.time() < limite:
        url = page.url
        if "/accounts/login" in url:
            marcar_caducada()
            raise ErrorInstagram("La sesión de Instagram del centro ha caducado. Avisa a tu profesora: tiene que volver a abrir "
                                 "«Conectar Instagram» en el ordenador de Galena.")
        if "/challenge" in url or "/checkpoint" in url or "/suspended" in url:
            raise ErrorInstagram("Instagram pide verificar la cuenta del centro y Galena se ha detenido. Avisa a tu profesora: "
                                 "tiene que abrir «Conectar Instagram» y completar la verificación.")
        datos = extraer_publicacion(respuestas + _jsons_de_la_pagina(page), codigo)
        if datos:
            break
        page.wait_for_timeout(700)
    if not datos:
        texto = (page.inner_text("body") or "").lower() if page.query_selector("body") else ""
        if "no está disponible" in texto or "isn't available" in texto:
            raise ErrorInstagram("Esa publicación no existe o es de una cuenta privada. Revisa el enlace.")
        raise ErrorInstagram("No se ha podido leer la publicación. Puede que Instagram esté limitando las consultas: "
                             "espera unos minutos y vuelve a intentarlo.")
    url = datos.pop("_imagen", "")
    datos["imagen_b64"] = _descargar(ctx, url) if url else None
    datos["leida"] = datetime.now(timezone.utc).isoformat(timespec="minutes")
    return datos
