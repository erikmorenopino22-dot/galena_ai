import pytest
from fastapi.testclient import TestClient

from app.db import SessionLocal
from app.main import app
from app.models import Profesor
from app.security import hash_secreto
from scripts.cargar_casos import main as cargar_casos

c = TestClient(app)
ACT = "prueba-estadisticas"


def auth(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def entorno():
    import sys
    sys.argv = ["cargar_casos"]
    cargar_casos()
    with SessionLocal() as db:
        db.add(Profesor(email="profe@centro.es", nombre="Marta", password_hash=hash_secreto("contraseña-segura")))
        db.add(Profesor(email="otro@centro.es", nombre="Otro", password_hash=hash_secreto("contraseña-segura")))
        db.commit()
    tp = c.post("/api/profe/login", json={"email": "profe@centro.es", "password": "contraseña-segura"}).json()["token"]
    grupo = c.post("/api/grupos", json={"nombre": "1º Farmacia A"}, headers=auth(tp)).json()
    ta = c.post("/api/alumno/entrar", json={"codigo": grupo["codigo"], "alias": "Lucía", "pin": "1234"}).json()["token"]
    tb = c.post("/api/alumno/entrar", json={"codigo": grupo["codigo"], "alias": "Pau", "pin": "5678"}).json()["token"]
    # Una actividad de entrega escrita, creada por la profesora desde el editor
    c.post("/api/casos", headers=auth(tp), json={
        "id": ACT, "titulo": "Leer las estadísticas", "modulo": "Instagram", "instrucciones": "Explica tus estadísticas.",
        "apartados": ["Perfil demográfico", "Cuentas alcanzadas", "Dónde se miran"],
        "indicaciones": "Pide cifras concretas.", "tipo": "entrega",
        "rubrica": [{"id": f"c{i}", "texto": f"Criterio {i}", "puntos": 1} for i in (1, 2, 3)]})
    return {"profe": tp, "a": ta, "b": tb, "grupo": grupo}


def test_login_incorrecto():
    r = c.post("/api/profe/login", json={"email": "profe@centro.es", "password": "mal"})
    assert r.status_code == 401


def test_pin_incorrecto(entorno):
    r = c.post("/api/alumno/entrar", json={"codigo": entorno["grupo"]["codigo"], "alias": "lucía", "pin": "0000"})
    assert r.status_code == 401


def test_actividades_y_lo_que_ve_el_alumno(entorno):
    acts = {a["id"]: a for a in c.get("/api/casos", headers=auth(entorno["a"])).json()}
    assert set(acts) == {"instagram-5-cuenta", "instagram-7-comunidad", ACT}  # las 6 de mejora no salen en la lista: las propone Galena
    cuenta = acts["instagram-5-cuenta"]
    assert cuenta["tipo"] == "cuenta" and len(cuenta["rubrica"]) == 25
    # Rúbrica de Spain Skills: 4 bloques de 2,5 puntos; el de estadísticas lo valora la profesora
    bloques = {}
    for r in cuenta["rubrica"]:
        bloques[r["seccion"]] = bloques.get(r["seccion"], 0) + r["puntos"]
    assert len(bloques) == 4 and all(abs(v - 2.5) < 0.01 for v in bloques.values())
    assert not any(r["manual"] for r in cuenta["rubrica"])  # Galena valora los 4 bloques
    assert "indicaciones" not in cuenta  # las indicaciones para Galena son solo del profesorado
    completas = {a["id"]: a for a in c.get("/api/casos", headers=auth(entorno["profe"])).json()}
    assert "Handle comprensible" in completas["instagram-5-cuenta"]["indicaciones"]
    mejoras = [a for a in completas.values() if a["mejoraDe"]]
    assert len(mejoras) == 6 and all(a["mejoraDe"]["actividad"] == "instagram-5-cuenta" for a in mejoras)


def test_alumno_no_puede_crear_actividades(entorno):
    r = c.post("/api/casos", json={"titulo": "x", "rubrica": [{"id": "c1", "texto": "t", "puntos": 1}]}, headers=auth(entorno["a"]))
    assert r.status_code == 403


def test_profesora_crea_actividad_con_rubrica_oculta(entorno):
    datos = {"titulo": "Story de una campaña", "modulo": "Instagram", "instrucciones": "Diseña una story.",
             "apartados": ["Texto de la story", " ", "Stickers"], "indicaciones": "Secreto para Galena",
             "rubricaVisible": False, "rubrica": [{"id": "c1", "texto": "Usa un sticker de pregunta", "puntos": 2}]}
    nueva = c.post("/api/casos", json=datos, headers=auth(entorno["profe"])).json()
    assert nueva["apartados"] == ["Texto de la story", "Stickers"]
    vista = next(a for a in c.get("/api/casos", headers=auth(entorno["a"])).json() if a["id"] == nueva["id"])
    assert vista["rubrica"] == [] and "Secreto" not in str(vista)
    s = c.post("/api/sesiones", json={"caso_id": nueva["id"]}, headers=auth(entorno["a"])).json()
    assert s["rubrica"] == [] and [x["apartado"] for x in s["campos"]] == ["Texto de la story", "Stickers"]


def test_flujo_completo(entorno):
    h = auth(entorno["a"])
    s = c.post("/api/sesiones", json={"caso_id": ACT, "idioma": "es"}, headers=h).json()
    assert len(s["campos"]) == 3 and all(x["texto"] == "" for x in s["campos"])

    # Entrega vacía: no se puede entregar. Ya no existe «pedir consejo».
    assert c.post(f"/api/sesiones/{s['id']}/terminar", headers=h).status_code == 409
    assert c.post(f"/api/sesiones/{s['id']}/pista", headers=h).status_code in (404, 405)

    # El borrador tiene que tener los mismos apartados
    assert c.put(f"/api/sesiones/{s['id']}/entrega", json={"textos": ["solo uno"]}, headers=h).status_code == 422
    assert c.put(f"/api/sesiones/{s['id']}/entrega", json={"textos": ["x" * 3001, "", ""]}, headers=h).status_code == 422
    textos = ["Soy Lucía. 25-34 años, 70 % mujeres, València", "1.240 cuentas en los últimos 30 días", ""]
    r = c.put(f"/api/sesiones/{s['id']}/entrega", json={"textos": textos}, headers=h).json()
    assert [x["texto"] for x in r["campos"]] == textos

    # Otro alumno no puede ver ni tocar esta entrega
    assert c.get(f"/api/sesiones/{s['id']}", headers=auth(entorno["b"])).status_code == 404
    assert c.put(f"/api/sesiones/{s['id']}/entrega", json={"textos": ["", "", ""]}, headers=auth(entorno["b"])).status_code == 404

    fin = c.post(f"/api/sesiones/{s['id']}/terminar", headers=h).json()
    assert fin["estado"] == "entregada"
    crit = fin["propuesta_ia"]["criterios"]
    # Cada criterio es Sí (todos sus puntos) o No (0)
    assert len(crit) == 3 and [x["cumple"] for x in crit] == [True, False, True]
    assert [x["puntos"] for x in crit] == [1, 0, 1] and [x["nivel"] for x in crit] == ["logrado", "no_logrado", "logrado"]
    assert fin["nota"]["total"] == 2 and fin["nota"]["maximo"] == 3 and fin["nota"]["de"] == "galena"

    # Entregada: ya no se puede cambiar
    assert c.put(f"/api/sesiones/{s['id']}/entrega", json={"textos": ["", "", ""]}, headers=h).status_code == 409

    # La barra de progreso: al terminar marca 100 y solo la ve su dueño
    p = c.get(f"/api/sesiones/{s['id']}/progreso", headers=h).json()
    assert p == {"activo": False, "porcentaje": 100, "texto": "Listo"}
    assert c.get(f"/api/sesiones/{s['id']}/progreso", headers=auth(entorno["b"])).status_code == 404

    lista = c.get("/api/entregas?estado=entregada", headers=auth(entorno["profe"])).json()
    assert any(e["id"] == s["id"] and e["alias"] == "Lucía" and e["caso_id"] == ACT and e["nota"]["total"] == 2 for e in lista)

    # Otro profesor no ve entregas de grupos ajenos
    to = c.post("/api/profe/login", json={"email": "otro@centro.es", "password": "contraseña-segura"}).json()["token"]
    assert c.get(f"/api/sesiones/{s['id']}", headers=auth(to)).status_code == 404

    nota = c.put(f"/api/sesiones/{s['id']}/nota", json={"puntos": {"c1": 1, "c2": 99, "c3": 0.2}, "comentario": "Bien"},
                 headers=auth(entorno["profe"])).json()
    assert nota["estado"] == "revisada"
    assert nota["evaluacion_profe"]["puntos"] == {"c1": 1, "c2": 1, "c3": 0}  # Sí o No: todos los puntos o ninguno
    assert nota["nota"]["de"] == "profesora" and nota["nota"]["total"] == 2
    assert nota["campos"][0]["texto"].startswith("Soy Lucía")

    mias = c.get("/api/sesiones", headers=h).json()
    entregada = next(m for m in mias if m["id"] == s["id"])
    assert entregada["puntos_profe"] == 2 and entregada["puntos_max"] == 3

    # Excel con el resumen y una hoja por entrega
    import io
    from openpyxl import load_workbook
    r = c.get("/api/entregas/excel?estado=revisada", headers=auth(entorno["profe"]))
    assert r.status_code == 200 and "spreadsheetml" in r.headers["content-type"] and ".xlsx" in r.headers["content-disposition"]
    wb = load_workbook(io.BytesIO(r.content))
    assert wb.sheetnames[0] == "Resumen" and len(wb.sheetnames) == 2
    hoja = wb[wb.sheetnames[1]]
    valores = [[x.value for x in fila] for fila in hoja.iter_rows()]
    filas = [f for f in valores if f[2] and str(f[2]).startswith("Criterio ")]
    assert [f[1] for f in filas] == ["Sí", "Sí", "No"]          # lo que ha decidido la profesora
    assert [f[4] for f in filas] == ["Sí", "No", "Sí"]          # lo que propuso Galena
    assert filas[0][3].startswith('=IF(B') and filas[0][3].endswith(',1.0,0)')  # los puntos son fórmulas
    assert hoja["C4"].value == "Lucía" and str(hoja["C7"].value).startswith("=SUM(")
    resumen = wb["Resumen"]
    assert resumen["A5"].value == "Lucía" and resumen["C5"].value == "Leer las estadísticas"
    # Otro profesor no descarga entregas ajenas
    vacio = load_workbook(io.BytesIO(c.get("/api/entregas/excel", headers=auth(to)).content))
    assert vacio.sheetnames == ["Resumen"]


def test_razonamiento_y_actividades_de_mejora(entorno):
    tp, h = auth(entorno["profe"]), auth(entorno["b"])
    base = {"modulo": "Instagram", "instrucciones": "Mejora.", "apartados": ["Tu propuesta"], "tipo": "entrega",
            "rubrica": [{"id": "m1", "texto": "Lo mejora", "puntos": 1}]}
    # No se puede enlazar a una actividad que no existe ni a criterios que no tiene
    assert c.post("/api/casos", headers=tp, json={**base, "titulo": "X", "mejoraDe": {"actividad": "no-existe", "criterios": ["c1"]}}).status_code == 422
    assert c.post("/api/casos", headers=tp, json={**base, "titulo": "X", "mejoraDe": {"actividad": ACT, "criterios": ["c9"]}}).status_code == 422
    m1 = c.post("/api/casos", headers=tp, json={**base, "titulo": "Mejora de c1 y c2", "mejoraDe": {"actividad": ACT, "criterios": ["c1", "c2"]}}).json()
    m2 = c.post("/api/casos", headers=tp, json={**base, "titulo": "Mejora de c3", "mejoraDe": {"actividad": ACT, "criterios": ["c3"]}}).json()
    oculta = c.post("/api/casos", headers=tp, json={**base, "titulo": "Borrador", "publicado": False, "mejoraDe": {"actividad": ACT, "criterios": ["c1"]}}).json()
    assert m1["mejoraDe"] == {"actividad": ACT, "criterios": ["c1", "c2"]}
    assert all(a["id"] not in (m1["id"], m2["id"]) for a in c.get("/api/casos", headers=h).json())

    s = c.post("/api/sesiones", json={"caso_id": ACT}, headers=h).json()
    c.put(f"/api/sesiones/{s['id']}/entrega", json={"textos": ["a", "b", "c"]}, headers=h)
    fin = c.post(f"/api/sesiones/{s['id']}/terminar", headers=h).json()
    crit = fin["propuesta_ia"]["criterios"][0]
    # Galena explica paso a paso cómo ha puntuado
    assert crit["mirado"] and crit["encontrado"] and crit["razonamiento"] and crit["mejora"]
    assert crit["nivel"] == "logrado" and crit["evidencia"] == crit["encontrado"]
    # Solo falla el criterio 2: propone la actividad que lo trabaja, no la del criterio 3, que sí se cumple
    propuestas = fin["mejoras_propuestas"]
    assert [p["titulo"] for p in propuestas] == ["Mejora de c1 y c2"]
    assert propuestas[0]["criterios"] == ["Criterio 2"] and propuestas[0]["estado"] == "en_curso"

    mias = {m["id"]: m for m in c.get("/api/sesiones", headers=h).json()}
    pm = mias[propuestas[0]["id"]]
    assert pm["es_mejora"] and pm["origen_titulo"] == "Leer las estadísticas" and pm["caso_id"] == m1["id"]
    assert all(m["caso_id"] != oculta["id"] for m in mias.values())
    detalle = c.get(f"/api/sesiones/{pm['id']}", headers=h).json()
    assert detalle["propuesta"]["origen"] == s["id"] and detalle["propuesta"]["criterios"][0]["mejora"]

    # Volver a entregar la actividad no duplica las mejoras que ya tiene empezadas
    s2 = c.post("/api/sesiones", json={"caso_id": ACT}, headers=h).json()
    c.put(f"/api/sesiones/{s2['id']}/entrega", json={"textos": ["a", "b", "c"]}, headers=h)
    assert c.post(f"/api/sesiones/{s2['id']}/terminar", headers=h).json()["mejoras_propuestas"] == []

    # Entregar una actividad de mejora no propone otras (no hay cadenas)
    c.put(f"/api/sesiones/{pm['id']}/entrega", json={"textos": ["Mi propuesta"]}, headers=h)
    fm = c.post(f"/api/sesiones/{pm['id']}/terminar", headers=h).json()
    assert fm["estado"] == "entregada" and fm["mejoras_propuestas"] == []
    n = len(c.get("/api/sesiones", headers=h).json())
    assert n == len(mias) + 1

    # La profesora ve de dónde sale
    lista = c.get("/api/entregas?estado=entregada", headers=tp).json()
    assert any(e["id"] == pm["id"] and e["es_mejora"] for e in lista)


def test_actividad_con_entregas_se_archiva(entorno):
    r = c.delete(f"/api/casos/{ACT}", headers=auth(entorno["profe"]))
    assert r.json() == {"archivado": True}
    acts = c.get("/api/casos", headers=auth(entorno["a"])).json()
    assert all(x["id"] != ACT for x in acts)
    c.put(f"/api/casos/{ACT}", headers=auth(entorno["profe"]), json={
        **{k: v for k, v in next(a for a in c.get("/api/casos", headers=auth(entorno["profe"])).json() if a["id"] == ACT).items()
           if k not in ("id",)}, "publicado": True})


def test_exportar_entrenamiento(entorno, tmp_path):
    import json
    import sys

    from scripts.exportar_entrenamiento import main as exportar
    sys.argv = ["exportar", str(tmp_path)]
    exportar()
    lineas = (tmp_path / "valoracion.jsonl").read_text(encoding="utf-8").splitlines()
    assert lineas
    ejemplo = json.loads(lineas[0])
    respuesta = json.loads(ejemplo["messages"][1]["content"])
    # La respuesta esperada es la nota de la profesora (c3 = 0, en blanco), no la de la IA (1)
    assert {c["id"]: c["puntos"] for c in respuesta["criterios"]}["c3"] == 0
    assert respuesta["mejorar"] == "Bien"
    todo = (tmp_path / "valoracion.jsonl").read_text(encoding="utf-8")
    assert "Lucía" not in todo and "[alumno]" in todo
    assert "Coincidencia" in (tmp_path / "resumen.txt").read_text(encoding="utf-8")
    assert not (tmp_path / "cliente.jsonl").exists()


def test_eliminar_grupo(entorno):
    h = auth(entorno["profe"])
    gid = entorno["grupo"]["id"]
    assert c.delete(f"/api/grupos/{gid}", headers=h).status_code == 409  # abierto: no se puede
    c.post(f"/api/grupos/{gid}/activo?activo=false", headers=h)
    # otro profesor no puede borrarlo
    to = c.post("/api/profe/login", json={"email": "otro@centro.es", "password": "contraseña-segura"}).json()["token"]
    assert c.delete(f"/api/grupos/{gid}", headers=auth(to)).status_code == 404
    r = c.delete(f"/api/grupos/{gid}", headers=h).json()
    assert r["eliminado"] and r["alumnos"] == 2 and r["practicas"] >= 1
    assert c.get("/api/entregas?estado=todas", headers=h).json() == []
    # el alumnado del grupo borrado ya no puede entrar con su sesión
    assert c.get("/api/sesiones", headers=auth(entorno["a"])).status_code == 401


def test_actividad_de_comunidad(monkeypatch):
    """El alumno da el enlace de su publicación, Galena la lee, escribe el comentario de un seguidor
    con dudas y le contesta según lo que responda; después se valora."""
    from app import instagram_web
    leidas = []

    def leer_falso(enlace):
        leidas.append(enlace)
        instagram_web.extraer_codigo(enlace)
        return {"codigo": "ABC123", "usuario": "farmacia_iker", "tipo": "reel", "fecha": "2026-11-30",
                "texto": "Protege tu piel en la nieve con @isdin_es #ISDIN", "enlace": enlace, "imagen_b64": "AAA"}
    monkeypatch.setattr(instagram_web, "leer_publicacion", leer_falso)
    with SessionLocal() as db:
        db.add(Profesor(email="com@centro.es", nombre="Rosa", password_hash=hash_secreto("contraseña-segura")))
        db.commit()
    tp = c.post("/api/profe/login", json={"email": "com@centro.es", "password": "contraseña-segura"}).json()["token"]
    g = c.post("/api/grupos", json={"nombre": "Comunidad"}, headers=auth(tp)).json()
    h = auth(c.post("/api/alumno/entrar", json={"codigo": g["codigo"], "alias": "Iker", "pin": "2468"}).json()["token"])
    s = c.post("/api/sesiones", json={"caso_id": "instagram-7-comunidad"}, headers=h).json()
    assert s["tipo"] == "comunidad" and [x["apartado"] for x in s["campos"]] == ["Enlace de tu publicación de Instagram"]
    assert s["hilo"] is None and len(s["rubrica"]) == 8 and sum(r["puntos"] for r in s["rubrica"]) == 10

    assert c.post(f"/api/sesiones/{s['id']}/responder", json={"comentario": 0, "texto": "hola"}, headers=h).status_code == 409
    c.put(f"/api/sesiones/{s['id']}/entrega", json={"textos": ["https://www.instagram.com/farmacia_iker/"]}, headers=h)
    mal = c.post(f"/api/sesiones/{s['id']}/publicar", headers=h)  # es un perfil, no una publicación
    assert mal.status_code == 400 and "publicación" in mal.json()["detail"]
    c.put(f"/api/sesiones/{s['id']}/entrega", json={"textos": ["https://www.instagram.com/reel/ABC123/?igsh=xyz"]}, headers=h)
    r = c.post(f"/api/sesiones/{s['id']}/publicar", headers=h).json()
    pub, coms = r["hilo"]["publicacion"], r["hilo"]["comentarios"]
    assert pub["texto"].startswith("Protege") and "Descripción simulada" in pub["imagen"] and "imagen_b64" not in pub
    assert len(coms) == 1 and coms[0]["tipo"] == "dudas"
    # Ya leída: no se puede cambiar el enlace ni volver a leer, ni entregar sin responder
    assert c.put(f"/api/sesiones/{s['id']}/entrega", json={"textos": ["otra"]}, headers=h).status_code == 409
    assert c.post(f"/api/sesiones/{s['id']}/publicar", headers=h).status_code == 409
    fallo = c.post(f"/api/sesiones/{s['id']}/terminar", headers=h)
    assert fallo.status_code == 409 and "@" + coms[0]["usuario"] in fallo.json()["detail"]

    # Si la respuesta no le convence, el seguidor insiste; si le invitan a pasar por la farmacia, queda satisfecho
    r = c.post(f"/api/sesiones/{s['id']}/responder", json={"comentario": 0, "texto": "Sí, lo tenemos"}, headers=h).json()
    assert not r["hilo"]["comentarios"][0]["cerrado"]
    r = c.post(f"/api/sesiones/{s['id']}/responder", json={"comentario": 0, "texto": "Para tu caso, mejor pasa por la farmacia"}, headers=h).json()
    com = r["hilo"]["comentarios"][0]
    assert [x["de"] for x in com["respuestas"]] == ["farmacia", "seguidor", "farmacia", "seguidor"] and com["cerrado"] and com["resuelto"]
    assert c.post(f"/api/sesiones/{s['id']}/responder", json={"comentario": 0, "texto": "otra"}, headers=h).status_code == 409
    assert c.post(f"/api/sesiones/{s['id']}/responder", json={"comentario": 9, "texto": "x"}, headers=h).status_code == 404

    fin = c.post(f"/api/sesiones/{s['id']}/terminar", headers=h).json()
    assert fin["estado"] == "entregada" and len(fin["propuesta_ia"]["criterios"]) == 8 and fin["nota"]["maximo"] == 10
    assert leidas[-1] == "https://www.instagram.com/reel/ABC123/?igsh=xyz" and len(leidas) == 2
    # La profesora ve la conversación completa
    v = c.get(f"/api/sesiones/{s['id']}", headers=auth(tp)).json()
    assert v["hilo"]["comentarios"][0]["respuestas"][2]["t"].startswith("Para tu caso")
