"""Crea datos de prueba para probar Galena en local (solo para pruebas, no en el centro).

Uso (con la base de datos de pruebas, por ejemplo con LLM_PROVIDER=fake):
  python -m scripts.datos_demo

Crea, si no existen:
  - Profesora:  demo@galena.test  /  contraseña: galena-demo-2026
  - Grupo:      «Grupo de prueba», código DEMO26
  - Alumno:     alias alumno-demo, PIN 1234
y carga las actividades de Instagram. Se puede ejecutar varias veces.
"""
from sqlalchemy import select

from app.db import Base, SessionLocal, engine, migrar_esquema
from app.models import Alumno, Grupo, Profesor
from app.routers.inicio import cargar_actividades
from app.security import hash_secreto

EMAIL, PASSWORD = "demo@galena.test", "galena-demo-2026"
CODIGO, ALIAS, PIN = "DEMO26", "alumno-demo", "1234"


def main() -> None:
    Base.metadata.create_all(engine)
    migrar_esquema()
    with SessionLocal() as db:
        cargar_actividades(db)
        profe = db.scalar(select(Profesor).where(Profesor.email == EMAIL))
        if not profe:
            profe = Profesor(email=EMAIL, nombre="Profesora de prueba", password_hash=hash_secreto(PASSWORD))
            db.add(profe)
            db.flush()
        grupo = db.scalar(select(Grupo).where(Grupo.codigo == CODIGO))
        if not grupo:
            grupo = Grupo(nombre="Grupo de prueba", codigo=CODIGO, profesor_id=profe.id)
            db.add(grupo)
            db.flush()
        if not db.scalar(select(Alumno).where(Alumno.grupo_id == grupo.id, Alumno.alias == ALIAS)):
            db.add(Alumno(alias=ALIAS, pin_hash=hash_secreto(PIN), grupo_id=grupo.id))
        db.commit()
    print("Datos de prueba listos:")
    print(f"  Profesorado: {EMAIL}  /  {PASSWORD}")
    print(f"  Alumnado:    código {CODIGO}, alias {ALIAS}, PIN {PIN}")


if __name__ == "__main__":
    main()
