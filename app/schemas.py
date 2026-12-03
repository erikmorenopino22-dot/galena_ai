from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class LoginProfe(BaseModel):
    email: str
    password: str


class EntrarAlumno(BaseModel):
    codigo: str = Field(min_length=4, max_length=12)
    alias: str = Field(min_length=2, max_length=40)
    pin: str = Field(pattern=r"^\d{4,8}$")

    @field_validator("alias")
    @classmethod
    def limpiar_alias(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 2:
            raise ValueError("El alias es demasiado corto.")
        return v


class Token(BaseModel):
    token: str
    rol: str
    nombre: str
    grupo: str | None = None


class CriterioRubrica(BaseModel):
    id: str = Field(min_length=1, max_length=40)
    texto: str = Field(min_length=1, max_length=400)
    puntos: float = Field(ge=0, le=100)
    seccion: str = Field(default="", max_length=160)   # bloque de la rúbrica (p. ej. «1. Pasos esenciales…»)
    manual: bool = False                                # lo valora solo la profesora (Galena no puede comprobarlo)


class MejoraDe(BaseModel):
    """Una actividad de mejora: de qué actividad y qué criterios trabaja."""
    actividad: str = Field(min_length=1, max_length=80)
    criterios: list[str] = Field(min_length=1, max_length=40)


class ActividadEntrada(BaseModel):
    id: str | None = Field(default=None, pattern=r"^[a-z0-9\-]{2,80}$")
    titulo: str = Field(min_length=1, max_length=200)
    modulo: str = ""
    instrucciones: str = ""
    apartados: list[str] = Field(default_factory=list, max_length=30)
    indicaciones: str = ""
    rubrica: list[CriterioRubrica] = Field(min_length=1)
    rubricaVisible: bool = True
    publicado: bool = True
    tipo: str = Field(default="entrega", pattern=r"^(entrega|cuenta|comunidad)$")
    mejoraDe: MejoraDe | None = None


class ActividadAlumno(BaseModel):
    """Lo que ve el alumnado: sin las indicaciones para Galena."""
    id: str
    titulo: str
    modulo: str
    instrucciones: str
    apartados: list[str]
    rubrica: list[CriterioRubrica]
    tipo: str
    mejoraDe: MejoraDe | None = None


class ActividadCompleta(ActividadAlumno):
    indicaciones: str
    rubricaVisible: bool
    publicado: bool


class NuevaSesion(BaseModel):
    caso_id: str
    idioma: str = Field(default="es", pattern=r"^(es|va)$")


class Entrega(BaseModel):
    """Los textos del alumno, uno por apartado y en el mismo orden."""
    textos: list[str] = Field(max_length=30)


class Respuesta(BaseModel):
    """Respuesta de la farmacia (el alumno) a un comentario de un seguidor."""
    comentario: int = Field(ge=0, le=20)
    texto: str = Field(min_length=1, max_length=1000)


class NotaProfe(BaseModel):
    puntos: dict[str, float]
    comentario: str = Field(default="", max_length=3000)


class SesionOut(BaseModel):
    id: int
    caso_id: str
    caso_titulo: str
    modulo: str
    instrucciones: str
    rubrica: list[CriterioRubrica]
    estado: str
    idioma: str
    pistas: int
    tipo: str                   # "entrega", "cuenta" o "comunidad"
    campos: list[dict]          # [{"apartado", "texto"}] de la entrega
    cuenta: dict | None         # actividades de cuenta: lo último que Galena leyó de Instagram
    nota: dict | None = None             # puntuación simplificada: total y por bloques
    mensajes: list[dict]        # solo prácticas antiguas del simulador de mostrador
    hilo: dict | None = None               # comunidad: la publicación y los comentarios de los seguidores
    propuesta: dict | None = None          # actividad de mejora: por qué la propuso Galena
    mejoras_propuestas: list[dict] = []    # actividades de mejora que Galena propuso tras esta valoración
    propuesta_ia: dict | None
    evaluacion_profe: dict | None
    inicio: datetime
    fin: datetime | None
    alias: str | None = None
    grupo: str | None = None


class SesionResumen(BaseModel):
    id: int
    caso_id: str
    caso_titulo: str
    estado: str
    inicio: datetime
    fin: datetime | None
    puntos_ia: float | None
    puntos_profe: float | None
    puntos_max: float
    nota: dict | None = None
    es_mejora: bool = False
    origen_titulo: str | None = None
    alias: str | None = None
    grupo: str | None = None


class GrupoEntrada(BaseModel):
    nombre: str = Field(min_length=1, max_length=120)


class GrupoOut(BaseModel):
    id: int
    nombre: str
    codigo: str
    activo: bool
    alumnos: int


class ResetPin(BaseModel):
    pin: str = Field(pattern=r"^\d{4,8}$")
