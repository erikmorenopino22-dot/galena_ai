import sqlite3

from fastapi.testclient import TestClient

from app import copias
from app.config import get_settings
from app.main import app


def test_copia_valida_y_rotacion():
    TestClient(app)  # asegura que la base de datos existe
    primera = copias.hacer_copia()
    assert primera.exists() and primera.parent == copias.carpeta()
    with sqlite3.connect(primera) as c:
        tablas = {f[0] for f in c.execute("select name from sqlite_master where type='table'")}
    assert {"casos", "profesores", "sesiones"} <= tablas
    assert copias.ultima() is not None

    cfg = get_settings()
    antes, cfg.copias_conservar = cfg.copias_conservar, 2
    try:
        for i in range(3):
            # nombres distintos aunque se hagan en el mismo segundo
            ruta = copias.hacer_copia()
            ruta.rename(ruta.with_name(f"galena-2000-01-0{i + 1}_000000.db"))
        nueva = copias.hacer_copia()
        quedan = copias.listar()
        assert len(quedan) == 2 and quedan[0] == nueva  # se conservan las más recientes
    finally:
        cfg.copias_conservar = antes


def test_estado_informa_de_copias():
    e = TestClient(app).get("/api/estado").json()
    assert e["copias"]["activas"] is True


def test_renombra_la_base_de_datos_antigua(tmp_path):
    from app.db import _renombrar_bd_antigua
    (tmp_path / "mostrador.db").write_bytes(b"datos")
    _renombrar_bd_antigua(f"sqlite:///{tmp_path}/galena.db")
    assert (tmp_path / "galena.db").read_bytes() == b"datos" and not (tmp_path / "mostrador.db").exists()
    # Si ya existe galena.db, no se toca nada
    (tmp_path / "mostrador.db").write_bytes(b"otra")
    _renombrar_bd_antigua(f"sqlite:///{tmp_path}/galena.db")
    assert (tmp_path / "galena.db").read_bytes() == b"datos" and (tmp_path / "mostrador.db").exists()


def test_copias_antiguas_siguen_contando(tmp_path):
    import os
    import time
    cfg = get_settings()
    antes = cfg.copias_carpeta
    cfg.copias_carpeta = str(tmp_path)
    try:
        vieja = tmp_path / "mostrador-2026-10-29_162200.db"
        vieja.write_bytes(b"x")
        os.utime(vieja, (time.time() - 3600, time.time() - 3600))
        assert copias.listar() == [vieja] and copias.ultima() is not None
    finally:
        cfg.copias_carpeta = antes


def test_la_pagina_no_se_queda_en_cache():
    c = TestClient(app)
    for ruta in ("/", "/app.js"):
        r = c.get(ruta)
        assert r.status_code == 200 and r.headers["cache-control"] == "no-cache"
    assert "Galena" in c.get("/").text


def test_retirar_actividades_antiguas_conserva_entregas():
    from app.db import SessionLocal
    from app.models import Ajuste, Alumno, Caso, Grupo, Profesor, Sesion
    from app.routers.inicio import retirar_actividades
    with SessionLocal() as db:
        db.query(Ajuste).filter(Ajuste.clave == "actividades_retiradas").delete()
        p = Profesor(email="retiro@centro.es", nombre="R", password_hash="x"); db.add(p); db.flush()
        g = Grupo(nombre="g", codigo="RETIRO", profesor_id=p.id); db.add(g); db.flush()
        a = Alumno(alias="a", pin_hash="x", grupo_id=g.id); db.add(a); db.flush()
        for cid in ("instagram-1-perfil", "instagram-2-post-dermocosmetica"):
            if not db.get(Caso, cid):
                db.add(Caso(id=cid, titulo=cid, rubrica=[]))
        db.flush()
        db.add(Sesion(alumno_id=a.id, caso_id="instagram-1-perfil", estado="en_curso", mensajes=[]))
        db.add(Sesion(alumno_id=a.id, caso_id="instagram-2-post-dermocosmetica", estado="revisada", mensajes=[]))
        db.commit()
        retirar_actividades(db)
        assert db.get(Caso, "instagram-1-perfil") is None  # solo tenía un borrador: se borra
        assert db.get(Caso, "instagram-2-post-dermocosmetica").publicado is False  # tenía nota: se oculta
        assert db.query(Sesion).filter(Sesion.caso_id == "instagram-2-post-dermocosmetica").count() == 1
