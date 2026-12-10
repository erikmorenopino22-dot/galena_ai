"""Actividad de cuenta de Instagram, contra una API de Meta simulada."""
import httpx
import pytest
from fastapi.testclient import TestClient

from app import instagram
from app.db import SessionLocal
from app.main import app
from app.models import Profesor
from app.routers import instagram as rutas
from app.security import hash_secreto

c = TestClient(app)
LLAMADAS = []

CUENTA = {
    "business_discovery": {
        "username": "farmacia_lopez", "name": "Farmacia López", "biography": "Dermocosmética y consejo farmacéutico. C/ Mayor 1, València. 960000000",
        "website": "https://farmacialopez.es", "followers_count": 230, "follows_count": 41, "media_count": 18,
        "media": {"data": [
            {"caption": "¿Piel seca? Te explicamos cómo usar el sérum de @larocheposay_es #LaRochePosay #pielseca", "media_type": "VIDEO",
             "media_product_type": "REELS", "timestamp": "2026-11-02T10:00:00+0000", "like_count": 25, "comments_count": 4, "permalink": "https://instagram.com/p/1"},
            {"caption": "Nuevo horario", "media_type": "IMAGE", "timestamp": "2026-10-20T10:00:00+0000", "like_count": 8, "comments_count": 0},
        ]},
    },
    "id": "17841400000000001",
}


def meta(req: httpx.Request) -> httpx.Response:
    LLAMADAS.append(str(req.url))
    token = req.url.params.get("access_token")
    if token == "caducada" + "x" * 20:
        return httpx.Response(400, json={"error": {"code": 190, "message": "Error validating access token: Session has expired"}})
    campos = req.url.params.get("fields", "")
    if campos == "username":
        return httpx.Response(200, json={"username": "galena_centro", "id": "17841400000000000"})
    if "username(personal_ana)" in campos:
        return httpx.Response(400, json={"error": {"code": 110, "message": "Invalid user id"}})
    if "username(farmacia_lopez)" in campos:
        return httpx.Response(200, json=CUENTA)
    return httpx.Response(400, json={"error": {"code": 100, "message": "Unknown"}})


@pytest.fixture(scope="module")
def ent():
    rutas.cliente_http = httpx.Client(transport=httpx.MockTransport(meta))
    with SessionLocal() as db:
        db.add(Profesor(email="ig@centro.es", nombre="Ines", password_hash=hash_secreto("contraseña-segura")))
        db.commit()
    tp = c.post("/api/profe/login", json={"email": "ig@centro.es", "password": "contraseña-segura"}).json()["token"]
    g = c.post("/api/grupos", json={"nombre": "2º Farmacia"}, headers={"Authorization": f"Bearer {tp}"}).json()
    ta = c.post("/api/alumno/entrar", json={"codigo": g["codigo"], "alias": "Nerea", "pin": "1111"}).json()["token"]
    c.put("/api/instagram/modo", json={"modo": "meta"}, headers={"Authorization": f"Bearer {tp}"})  # estas pruebas usan la API de Meta
    yield {"p": {"Authorization": f"Bearer {tp}"}, "a": {"Authorization": f"Bearer {ta}"}}
    rutas.cliente_http = None


@pytest.mark.parametrize("enlace,usuario", [
    ("https://www.instagram.com/farmacia_lopez/", "farmacia_lopez"),
    ("instagram.com/farmacia_lopez?igsh=abc123", "farmacia_lopez"),
    ("@farmacia_lopez", "farmacia_lopez"),
    ("farmacia_lopez", "farmacia_lopez"),
])
def test_extraer_usuario(enlace, usuario):
    assert instagram.extraer_usuario(enlace) == usuario


@pytest.mark.parametrize("malo", ["https://www.instagram.com/p/Cx123/", "hola que tal", ""])
def test_enlaces_no_validos(malo):
    with pytest.raises(instagram.ErrorInstagram):
        instagram.extraer_usuario(malo)


def test_sin_conexion_avisa(ent):
    s = c.post("/api/sesiones", json={"caso_id": "instagram-5-cuenta"}, headers=ent["a"]).json()
    c.put(f"/api/sesiones/{s['id']}/entrega", json={"textos": ["https://www.instagram.com/farmacia_lopez/", "Mi público: 70 % mujeres de 25 a 44 años, de València. Alcancé 1.200 cuentas en 30 días. Miro «Ver estadísticas» bajo cada publicación."]}, headers=ent["a"])
    r = c.post(f"/api/sesiones/{s['id']}/terminar", headers=ent["a"])
    assert r.status_code == 400 and "no está conectada" in r.json()["detail"]
    assert c.get(f"/api/sesiones/{s['id']}", headers=ent["a"]).json()["estado"] == "en_curso"  # puede volver a intentarlo


def test_conexion_solo_profesorado_y_se_comprueba(ent):
    datos = {"ig_user_id": "17841400000000000", "token": "buena" + "x" * 20}
    assert c.put("/api/instagram", json=datos, headers=ent["a"]).status_code == 403
    malo = c.put("/api/instagram", json={**datos, "token": "caducada" + "x" * 20}, headers=ent["p"])
    assert malo.status_code == 400 and "Meta no acepta" in malo.json()["detail"]
    r = c.put("/api/instagram", json=datos, headers=ent["p"]).json()
    assert r["configurada"] and r["cuenta"] == "galena_centro" and r["token_final"] == "xxxx"
    assert "token" not in r  # la clave completa nunca vuelve al navegador
    with SessionLocal() as db:
        ficha = instagram.ficha(instagram.leer_cuenta(db, "@farmacia_lopez", rutas.cliente_http))
    assert "Biografía: Dermocosmética" in ficha and "Hashtags: #LaRochePosay #pielseca" in ficha


def test_actividad_de_cuenta_completa(ent):
    act = next(a for a in c.get("/api/casos", headers=ent["a"]).json() if a["id"] == "instagram-5-cuenta")
    assert act["tipo"] == "cuenta" and act["apartados"] == ["Enlace de tu cuenta de Instagram", "Tus estadísticas de Instagram"] and len(act["rubrica"]) == 25
    s = c.post("/api/sesiones", json={"caso_id": "instagram-5-cuenta"}, headers=ent["a"]).json()
    assert s["tipo"] == "cuenta" and s["cuenta"] is None

    # Solo hay que pegar el enlace y pulsar «Evaluar mi cuenta» (entregar)
    c.put(f"/api/sesiones/{s['id']}/entrega", json={"textos": ["instagram.com/personal_ana", ""]}, headers=ent["a"])
    r = c.post(f"/api/sesiones/{s['id']}/terminar", headers=ent["a"])
    assert r.status_code == 400 and "profesional" in r.json()["detail"]

    c.put(f"/api/sesiones/{s['id']}/entrega", json={"textos": ["https://www.instagram.com/farmacia_lopez/", "Mi público: 70 % mujeres de 25 a 44 años, de València. Alcancé 1.200 cuentas en 30 días. Miro «Ver estadísticas» bajo cada publicación."]}, headers=ent["a"])
    antes = len(LLAMADAS)
    fin = c.post(f"/api/sesiones/{s['id']}/terminar", headers=ent["a"]).json()
    assert len(LLAMADAS) == antes + 1 and fin["estado"] == "entregada"
    crit = {x["id"]: x for x in fin["propuesta_ia"]["criterios"]}
    assert len(crit) == 25 and all(crit[i]["nivel"] != "pendiente" for i in ("c20", "c21", "c22"))  # Galena valora los 4 bloques
    # El alumno ve su puntuación por bloques, pero no lo que ha leído Galena
    assert fin["cuenta"] is None
    nota = fin["nota"]
    assert nota["maximo"] == 10 and nota["pendiente"] == 0 and len(nota["bloques"]) == 4
    assert [b["pendientes"] for b in nota["bloques"]] == [0, 0, 0, 0]  # la profesora no tiene que valorar nada
    # La profesora sí lo ve
    vista = c.get(f"/api/sesiones/{s['id']}", headers=ent["p"]).json()
    d = vista["cuenta"]["datos"]
    assert d["usuario"] == "farmacia_lopez" and d["seguidores"] == 230 and d["biografia"].startswith("Dermocosmética")
    assert [p["tipo"] for p in d["publicaciones"]] == ["reel", "imagen"]


def test_clave_caducada_se_explica(ent):
    c.put("/api/instagram", json={"ig_user_id": "17841400000000000", "token": "buena" + "x" * 20}, headers=ent["p"])
    with SessionLocal() as db:
        instagram.guardar_config(db, "17841400000000000", "caducada" + "x" * 20)
    with SessionLocal() as db, pytest.raises(instagram.ErrorInstagram, match="caducado"):
        instagram.leer_cuenta(db, "@farmacia_lopez", rutas.cliente_http)


def test_la_evaluacion_de_cuenta_avisa_de_lo_que_no_se_ve():
    from app import prompts
    t = prompts.evaluacion("5", [{"id": "c1", "texto": "x", "puntos": 1}], [{"apartado": "a", "texto": "b"}], "", "es", tipo="cuenta")
    assert "No se puede comprobar:" in t and "Fecha de hoy" in t


def test_resumen_calculado():
    from datetime import date
    datos = {"seguidores": 200, "publicaciones": [
        {"tipo": "reel", "fecha": "2026-11-20", "texto": "Hola #a @b", "me_gusta": 10, "comentarios": 2},
        {"tipo": "carrusel", "fecha": "2026-11-10", "texto": "Sin nada", "me_gusta": 4, "comentarios": 0},
        {"tipo": "imagen", "fecha": "2026-09-01", "texto": "#c", "me_gusta": 1, "comentarios": 1}]}
    r = "\n".join(instagram.resumen_calculado(datos, hoy=date(2026, 11, 26)))
    assert "últimos 30 días: 2" in r and "hace 6 días" in r and "Vídeos o reels: 1 de 3 (33 %). Carruseles: 1" in r
    assert "5.0 me gusta y 1.0 comentarios" in r and "3.0 % de los seguidores" in r
    assert "hashtags: 2 de 3" in r and "menciones (@): 1 de 3" in r


def test_las_estadisticas_del_alumno_llegan_a_la_ia():
    from app import prompts
    texto = prompts.evaluacion("Cuenta", [{"id": "c20", "texto": "Conocer el perfil demográfico", "puntos": 1}],
                               [{"apartado": "Estadísticas que cuenta el alumno (no se ven desde fuera)", "texto": "70 % mujeres, 25-44 años"}],
                               "", "es", tipo="cuenta")
    assert "70 % mujeres, 25-44 años" in texto and "SOLO con el apartado «Estadísticas que cuenta el alumno»" in texto
