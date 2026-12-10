"""Lectura de Instagram con navegador: el analizador de datos, el navegador de verdad
contra un Instagram simulado en local, y la entrega con imágenes que mira Galena."""
import base64
import io
import json
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient

from app import instagram, instagram_web as web
from app.db import SessionLocal
from app.main import app
from app.models import Profesor
from app.security import hash_secreto

c = TestClient(app)
HACE_3_DIAS = int(datetime.now(timezone.utc).timestamp()) - 3 * 86400

# Formato antiguo de la web (GraphQL, «edge_…»)
ANTIGUO = {"data": {"user": {
    "username": "farmacia_lopez", "full_name": "Farmacia López", "biography": "Dermocosmética. C/ Mayor 1",
    "external_url": "https://farmacialopez.es", "category_name": "Farmacia", "is_private": False,
    "edge_followed_by": {"count": 230}, "edge_follow": {"count": 41},
    "edge_owner_to_timeline_media": {"count": 2, "edges": [
        {"node": {"__typename": "GraphVideo", "shortcode": "AAA", "is_video": True, "taken_at_timestamp": HACE_3_DIAS,
                  "display_url": "http://img/1.jpg", "edge_liked_by": {"count": 25}, "edge_media_to_comment": {"count": 4},
                  "edge_media_to_caption": {"edges": [{"node": {"text": "Sérum de @larocheposay_es #LaRochePosay"}}]}}},
        {"node": {"__typename": "GraphSidecar", "shortcode": "BBB", "taken_at_timestamp": HACE_3_DIAS - 86400,
                  "display_url": "http://img/2.jpg", "edge_media_preview_like": {"count": 8},
                  "edge_media_to_comment": {"count": 0}, "edge_media_to_caption": {"edges": []},
                  "edge_sidecar_to_children": {"edges": [{"node": {"display_url": "http://img/2a.jpg"}},
                                                         {"node": {"display_url": "http://img/2b.jpg"}}]}}},
    ]}}}}

# Formato nuevo (API v1: items con code y taken_at), repartido en dos respuestas y con un duplicado
PERFIL_NUEVO = {"data": {"user": {"username": "farmacia_lopez", "full_name": "Farmacia López", "biography": "Dermocosmética",
                                  "bio_links": [{"url": "https://farmacialopez.es"}], "follower_count": 230,
                                  "following_count": 41, "media_count": 3, "highlight_reel_count": 5,
                                  "profile_pic_url_hd": "http://img/perfil.jpg"}}}
POSTS_NUEVO = {"data": {"xdt_api__v1__feed__user_timeline_graphql_connection": {"edges": [
    {"node": {"code": "C1", "taken_at": HACE_3_DIAS, "media_type": 2, "product_type": "clips", "like_count": 25,
              "comment_count": 4, "caption": {"text": "Reel del protector #ISDIN"}, "user": {"username": "farmacia_lopez"},
              "image_versions2": {"candidates": [{"url": "http://img/grande.jpg", "width": 1080},
                                                 {"url": "http://img/media.jpg", "width": 640},
                                                 {"url": "http://img/peque.jpg", "width": 150}]}}},
    {"node": {"code": "C2", "taken_at": HACE_3_DIAS - 86400, "media_type": 8, "like_count": 3, "comment_count": 1,
              "caption": None, "user": {"username": "farmacia_lopez"},
              "carousel_media": [{"image_versions2": {"candidates": [{"url": "http://img/c1.jpg", "width": 640}]}},
                                 {"image_versions2": {"candidates": [{"url": "http://img/c2.jpg", "width": 640}]}}]}},
    {"node": {"code": "OTRO", "taken_at": HACE_3_DIAS, "media_type": 1, "user": {"username": "otra_cuenta"}}},
]}}}


def test_extrae_formato_antiguo():
    d = web.extraer([ANTIGUO], "Farmacia_Lopez")
    assert d["nombre"] == "Farmacia López" and d["web"] == "https://farmacialopez.es" and d["categoria"] == "Farmacia"
    assert d["seguidores"] == 230 and d["publicaciones_total"] == 2
    p1, p2 = d["publicaciones"]
    assert (p1["tipo"], p1["me_gusta"], p1["comentarios"]) == ("vídeo", 25, 4) and "@larocheposay_es" in p1["texto"]
    assert p2["tipo"] == "carrusel" and p2["me_gusta"] == 8 and p2["texto"] == ""
    assert p2["_imagenes"] == ["http://img/2.jpg", "http://img/2b.jpg"]


def test_extrae_formato_nuevo_sin_duplicados_ni_otras_cuentas():
    d = web.extraer([PERFIL_NUEVO, POSTS_NUEVO, POSTS_NUEVO], "farmacia_lopez")
    assert d["web"] == "https://farmacialopez.es" and d["seguidos"] == 41
    assert [p["enlace"][-3:] for p in d["publicaciones"]] == ["C1/", "C2/"]
    assert d["publicaciones"][0]["tipo"] == "reel" and d["publicaciones"][0]["_imagenes"] == ["http://img/media.jpg"]
    assert d["publicaciones"][1]["tipo"] == "carrusel"
    assert web.extraer([POSTS_NUEVO], "farmacia_lopez") == {}  # sin perfil no hay lectura


# ---------- navegador de verdad contra un Instagram simulado ----------

def _png(color) -> bytes:
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (900, 900), color).save(buf, "PNG")
    return buf.getvalue()


class FalsoInstagram(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _enviar(self, codigo, tipo, cuerpo: bytes, extra=None):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(cuerpo)

    def do_GET(self):
        base = f"http://127.0.0.1:{self.server.server_port}"
        if self.path == "/farmacia_lopez/":
            perfil = json.dumps(PERFIL_NUEVO).replace("http://img", base + "/img").replace("</", "<\\/")
            html = f"""<html><body><h1>farmacia_lopez</h1>
<script type="application/json">{perfil}</script>
<script>setTimeout(() => fetch("/graphql/query"), 300)</script></body></html>"""
            return self._enviar(200, "text/html; charset=utf-8", html.encode())
        if self.path == "/graphql/query":
            posts = json.loads(json.dumps(POSTS_NUEVO).replace("http://img", base + "/img"))
            return self._enviar(200, "application/json", json.dumps(posts).encode())
        if self.path == "/p/C1/":
            post = json.dumps(POSTS_NUEVO).replace("http://img", base + "/img").replace("</", "<\\/")
            html = f"""<html><body><script type="application/json">{post}</script></body></html>"""
            return self._enviar(200, "text/html; charset=utf-8", html.encode())
        if self.path.startswith("/img/"):
            return self._enviar(200, "image/png", _png((200, 40, 40)))
        if self.path == "/caducada/":
            return self._enviar(302, "text/html", b"", {"Location": "/accounts/login/?next=/caducada/"})
        if self.path.startswith("/accounts/login"):
            return self._enviar(200, "text/html", b"<html><body>Inicia sesion</body></html>")
        return self._enviar(404, "text/html; charset=utf-8", "Esta página no está disponible.".encode())

    def do_POST(self):
        self.do_GET()


def _chromium_disponible() -> bool:
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            p.chromium.launch().close()
        return True
    except Exception:
        return False


@pytest.fixture()
def falso_instagram(tmp_path, monkeypatch):
    if not _chromium_disponible():
        pytest.skip("Chromium no está disponible para Playwright en este equipo")
    srv = ThreadingHTTPServer(("127.0.0.1", 0), FalsoInstagram)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setattr(web, "BASE", f"http://127.0.0.1:{srv.server_port}")
    monkeypatch.setattr(web, "CARPETA", tmp_path / "sesion")
    monkeypatch.setattr(web, "MARCA", tmp_path / "sesion" / "galena_sesion.json")
    monkeypatch.setattr(web, "ESPERA_DATOS", 8)
    web._cache.clear()
    yield srv
    srv.shutdown()
    web._cache.clear()


def test_navegador_lee_perfil_publicaciones_e_imagenes(falso_instagram):
    with pytest.raises(instagram.ErrorInstagram, match="no está conectada"):
        web.leer_cuenta("https://www.instagram.com/farmacia_lopez/")  # sin sesión del centro
    web.guardar_marca("@galena_centro")
    assert web.sesion()["usuario"] == "galena_centro"
    d = web.leer_cuenta("https://www.instagram.com/farmacia_lopez/", imagenes=4)
    assert d["metodo"] == "navegador" and d["nombre"] == "Farmacia López" and len(d["publicaciones"]) == 2
    assert [x["publicacion"] for x in d["imagenes_b64"]] == [-1, 0, 1]  # -1: la foto de perfil
    assert d["destacadas"] == 5 and "_foto_perfil" not in d
    from PIL import Image
    im = Image.open(io.BytesIO(base64.b64decode(d["imagenes_b64"][0]["b64"])))
    assert max(im.size) <= 640  # se reduce antes de mandarla a la IA
    assert "_imagenes" not in d["publicaciones"][0]
    assert web.leer_cuenta("farmacia_lopez") is d  # la segunda vez reutiliza la lectura

    # Una publicación concreta (actividad de comunidad)
    pub = web.leer_publicacion("https://www.instagram.com/reel/C1/?igsh=abc")
    assert pub["codigo"] == "C1" and pub["tipo"] == "reel" and pub["texto"] == "Reel del protector #ISDIN"
    assert pub["usuario"] == "farmacia_lopez" and pub["imagen_b64"] and "_imagen" not in pub
    with pytest.raises(instagram.ErrorInstagram, match="no parece de una publicación"):
        web.leer_publicacion("https://www.instagram.com/farmacia_lopez/")
    with pytest.raises(instagram.ErrorInstagram, match="no existe"):
        web.leer_publicacion("https://www.instagram.com/p/NOEXISTE/")


def test_navegador_avisa_si_la_sesion_caduca_o_no_existe(falso_instagram):
    web.guardar_marca("galena_centro")
    with pytest.raises(instagram.ErrorInstagram, match="no existe"):
        web.leer_cuenta("cuenta_inexistente")
    with pytest.raises(instagram.ErrorInstagram, match="caducado"):
        web.leer_cuenta("caducada")
    assert web.sesion() is None  # se borra para que la profesora vuelva a conectar


# ---------- entrega: Galena mira las imágenes ----------

def test_entrega_con_navegador_mira_las_imagenes(monkeypatch):
    lecturas = []

    def leer_falso(enlace, imagenes=4):
        lecturas.append(imagenes)
        d = web.extraer([ANTIGUO], "farmacia_lopez")
        for p in d["publicaciones"]:
            p.pop("_imagenes"), p.pop("_orden")
        return {**d, "metodo": "navegador", "leida": "2026-11-26T10:00+00:00",
                "imagenes_b64": [{"publicacion": -1, "b64": "PPP"}, {"publicacion": 0, "b64": "AAA"},
                                 {"publicacion": 1, "b64": "BBB"}]}
    monkeypatch.setattr(web, "leer_cuenta", leer_falso)

    with SessionLocal() as db:
        db.add(Profesor(email="nav@centro.es", nombre="Pau", password_hash=hash_secreto("contraseña-segura")))
        db.commit()
    tp = {"Authorization": "Bearer " + c.post("/api/profe/login", json={"email": "nav@centro.es", "password": "contraseña-segura"}).json()["token"]}
    assert c.put("/api/instagram/modo", json={"modo": "navegador"}, headers=tp).json()["modo"] == "navegador"
    est = c.get("/api/instagram", headers=tp).json()
    assert "navegador" in est and "preparado" in est["navegador"]
    for ruta in ("/api/instagram/probar", "/api/instagram/evaluar"):  # el evaluador de la pantalla de inicio ya no existe
        assert c.post(ruta, json={"enlace": "x"}, headers=tp).status_code in (404, 405)

    g = c.post("/api/grupos", json={"nombre": "Navegador"}, headers=tp).json()
    ha = {"Authorization": "Bearer " + c.post("/api/alumno/entrar", json={"codigo": g["codigo"], "alias": "Leo", "pin": "3333"}).json()["token"]}
    s = c.post("/api/sesiones", json={"caso_id": "instagram-5-cuenta"}, headers=ha).json()
    c.put(f"/api/sesiones/{s['id']}/entrega", json={"textos": ["https://www.instagram.com/farmacia_lopez/", "Mi público: 70 % mujeres de 25 a 44 años, de València. Alcancé 1.200 cuentas en 30 días. Miro «Ver estadísticas» bajo cada publicación."]}, headers=ha)
    fin = c.post(f"/api/sesiones/{s['id']}/terminar", headers=ha).json()
    assert fin["estado"] == "entregada" and fin["cuenta"] is None  # el alumno no ve lo que ha leído Galena
    vista = c.get(f"/api/sesiones/{s['id']}", headers=tp).json()
    cuenta, pubs = vista["cuenta"], vista["cuenta"]["datos"]["publicaciones"]
    assert "Descripción simulada" in pubs[0]["imagen"] and "Descripción simulada" in pubs[1]["imagen"]
    assert "Descripción simulada" in cuenta["datos"]["foto_perfil"]
    assert "imagenes_b64" not in cuenta["datos"]  # las imágenes no se guardan
    assert "Foto de perfil (la ha mirado Galena)" in cuenta["ficha"]
    assert "Lo que se ve en la imagen (portada del vídeo)" in cuenta["ficha"]
    assert "Galena ha mirado las imágenes de las 2 más recientes" in cuenta["ficha"]
    c.put("/api/instagram/modo", json={"modo": "meta"}, headers=tp)


def test_sesion_se_lleva_a_otro_equipo(falso_instagram, tmp_path, monkeypatch):
    """--exportar en el ordenador y --importar en el servidor (despliegue con Docker)."""
    from playwright.sync_api import sync_playwright
    from scripts import conectar_instagram as ci
    with sync_playwright() as p:  # ordenador con la sesión iniciada
        ctx = p.chromium.launch_persistent_context(str(web.CARPETA), headless=True)
        ctx.add_cookies([{"name": "sessionid", "value": "s3cr3t", "domain": ".instagram.com", "path": "/", "secure": True, "expires": 2000000000},
                         {"name": "otra", "value": "x", "domain": ".ejemplo.com", "path": "/", "expires": 2000000000}])
        ctx.close()
    web.guardar_marca("galena_centro")
    archivo = tmp_path / "instagram_sesion.json"
    ci.exportar(web, str(archivo))
    datos = json.loads(archivo.read_text(encoding="utf-8"))
    assert datos["usuario"] == "galena_centro" and [c["name"] for c in datos["cookies"]] == ["sessionid"]

    monkeypatch.setattr(web, "CARPETA", tmp_path / "servidor")  # el servidor, sin sesión
    monkeypatch.setattr(web, "MARCA", tmp_path / "servidor" / "galena_sesion.json")
    assert web.sesion() is None
    ci.importar(web, str(archivo))
    assert web.sesion()["usuario"] == "galena_centro"
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(str(web.CARPETA), headless=True)
        assert {c["name"]: c["value"] for c in ctx.cookies()} == {"sessionid": "s3cr3t"}
        ctx.close()
    with pytest.raises(SystemExit):
        ci.importar(web, str(tmp_path / "no_existe.json"))
