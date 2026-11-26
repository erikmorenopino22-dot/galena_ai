from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import get_settings

_url = get_settings().database_url


def _renombrar_bd_antigua(url: str) -> None:
    """La aplicación se llamaba Mostrador y su base de datos, mostrador.db."""
    if url.startswith("sqlite:///"):
        nueva = Path(url[len("sqlite:///"):])
        antigua = nueva.with_name("mostrador.db")
        if nueva.name == "galena.db" and not nueva.exists() and antigua.exists():
            antigua.rename(nueva)


_renombrar_bd_antigua(_url)
engine = create_engine(
    _url,
    connect_args={"check_same_thread": False} if _url.startswith("sqlite") else {},
    pool_pre_ping=True,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def migrar_esquema() -> None:
    """Añade a una base de datos de una versión anterior las columnas nuevas.
    (Las tablas nuevas las crea create_all.)"""
    from sqlalchemy import inspect, text
    columnas = {c["name"] for c in inspect(engine).get_columns("casos")}
    if "tipo" not in columnas:
        with engine.begin() as con:
            con.execute(text("ALTER TABLE casos ADD COLUMN tipo VARCHAR(20) NOT NULL DEFAULT 'entrega'"))
    if "mejora_de" not in columnas:
        with engine.begin() as con:
            con.execute(text("ALTER TABLE casos ADD COLUMN mejora_de JSON"))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
