from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # ---------- IA propia ----------
    # "local": la IA de Galena, ejecutándose en este equipo.
    # "fake":  respuestas simuladas, solo para pruebas.
    llm_provider: str = "local"

    # Nombre con el que se crea la IA propia en este equipo.
    ia_nombre: str = "galena"
    # Modelo abierto sobre el que se construye. Puede ser uno descargable
    # (gemma4:e4b, gemma4:12b, gemma4:26b...) o uno entrenado por el centro
    # y cargado en el equipo (ver ENTRENAR_IA.md).
    ia_modelo_base: str = "gemma4:12b"
    ia_centro: str = "CIPFP Ausiàs March (València)"

    ollama_url: str = "http://localhost:11434"
    # Segundos máximos SIN recibir nada de la IA (el modelo puede tardar en cargarse o en empezar a escribir).
    ollama_timeout: int = 240
    # Segundos máximos de una misma petición a la IA, aunque vaya escribiendo sin parar.
    ollama_plazo: int = 600
    # Cuántas peticiones a la IA se hacen a la vez al valorar (Ollama debe tener OLLAMA_NUM_PARALLEL igual o mayor).
    ia_paralelo: int = 4
    # Cuántos criterios de la rúbrica se valoran en cada petición a la IA.
    ia_lote_eval: int = 8
    # Lectura de Instagram con navegador: cuántas publicaciones recientes mira Galena en imagen (0 = ninguna).
    instagram_imagenes: int = 4

    # ---------- Servidor ----------
    puerto: int = 8000
    database_url: str = "sqlite:///./galena.db"
    secret_key: str = "cambia-esto"
    token_horas: int = 12
    limite_diario_alumno: int = 150

    # Copias de seguridad automáticas (solo SQLite). COPIAS_HORAS=0 las desactiva.
    copias_carpeta: str = "copias"
    copias_horas: int = 24
    copias_conservar: int = 30

    max_caracteres_mensaje: int = 1200
    max_mensajes_sesion: int = 60


@lru_cache
def get_settings() -> Settings:
    return Settings()
