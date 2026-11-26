"""Acceso a la IA de Galena.

Toda la IA se ejecuta en el equipo del centro (ver ia_propia.py). Para las
pruebas automáticas hay una versión simulada (LLM_PROVIDER=fake).
"""
import json
import re
from functools import lru_cache

from . import ia_propia
from .config import get_settings
from .prompts import ESQUEMA_VALORACION


class ErrorIA(Exception):
    """El modelo no ha podido responder."""


class IALocal:
    """Galena, servida por el motor local Ollama.

    Todo se ejecuta en el ordenador del centro: los trabajos del alumnado no salen
    de la red local, no hace falta internet y no tiene coste por uso.
    """

    def __init__(self):
        import httpx

        s = get_settings()
        self._httpx = httpx
        self.url = s.ollama_url.rstrip("/")
        self.modelo_chat = s.ia_nombre
        self.modelo_eval = s.ia_nombre
        self.c = httpx.Client(timeout=httpx.Timeout(s.ollama_timeout, connect=5))

    def _chat(self, modelo: str, mensajes: list[dict], formato: dict | None = None, max_tokens: int = 400,
              temperatura: float | None = None) -> str:
        cuerpo = {
            "model": modelo,
            "messages": mensajes,
            "stream": False,
            "keep_alive": "30m",  # mantiene el modelo cargado entre mensajes
            "options": {"temperature": temperatura if temperatura is not None else (0.2 if formato else 0.7), "num_predict": max_tokens, "num_ctx": 8192},
        }
        if formato:
            cuerpo["format"] = formato
        try:
            r = self.c.post(self.url + "/api/chat", json=cuerpo)
        except self._httpx.ConnectError as e:
            raise ErrorIA("Galena no está en marcha. Pide a quien administra el equipo que vuelva a abrir Galena.") from e
        except self._httpx.TimeoutException as e:
            raise ErrorIA("Galena está tardando demasiado. Puede que haya mucha gente a la vez: espera un momento y vuelve a intentarlo.") from e
        if r.status_code == 404:
            raise ErrorIA(f"La IA «{modelo}» no está preparada en este equipo. Cierra Galena y vuelve a abrirlo con el lanzador.")
        if r.status_code >= 400:
            raise ErrorIA("Galena ha dado un error. Inténtalo de nuevo.")
        texto = (r.json().get("message") or {}).get("content", "")
        # Algunos modelos "razonan" antes de responder; esa parte no se muestra.
        texto = re.sub(r"<think>.*?</think>", "", texto, flags=re.S).strip()
        return texto

    def pista(self, prompt: str) -> str:
        texto = self._chat(self.modelo_chat, [{"role": "user", "content": prompt}], max_tokens=400)
        return texto or "Repasa los criterios de la rúbrica y comprueba que cada apartado responde a alguno."

    def evaluar(self, prompt: str) -> dict:
        esquema = ESQUEMA_VALORACION
        prompt += "\n\nResponde solo con un objeto JSON con los campos: criterios (lista con id, mirado, encontrado, razonamiento, puntos y mejora, en ese orden), fortalezas y mejorar."
        for _ in range(2):  # los modelos pequeños a veces fallan el formato: se reintenta una vez
            texto = self._chat(self.modelo_eval, [{"role": "user", "content": prompt}], formato=esquema, max_tokens=4500)
            try:
                datos = json.loads(texto[texto.find("{"): texto.rfind("}") + 1])
                if isinstance(datos.get("criterios"), list):
                    return datos
            except ValueError:
                pass
        raise ErrorIA("La valoración no ha llegado completa. Pulsa otra vez en Entregar.")

    def describir_imagenes(self, imagenes: list[str], prompt: str) -> list[str]:
        """Galena mira las imágenes (en base64) y devuelve una descripción de cada una.
        El modelo base (gemma3) entiende imágenes; si el elegido no, se devuelve una lista vacía."""
        from .prompts import ESQUEMA_IMAGENES
        mensaje = {"role": "user", "content": prompt, "images": imagenes}
        try:
            texto = self._chat(self.modelo_chat, [mensaje], formato=ESQUEMA_IMAGENES, max_tokens=220 * len(imagenes),
                               temperatura=0.2)
            datos = json.loads(texto[texto.find("{"): texto.rfind("}") + 1])
        except (ErrorIA, ValueError):
            return []
        salida = [str(d.get("descripcion", "")).strip() for d in datos.get("imagenes", []) if isinstance(d, dict)]
        return salida[:len(imagenes)]

    def json(self, prompt: str, esquema: dict, max_tokens: int = 800, temperatura: float = 0.8) -> dict:
        """Respuesta con forma fija (por ejemplo, los comentarios de los seguidores)."""
        for _ in range(2):
            texto = self._chat(self.modelo_chat, [{"role": "user", "content": prompt}], formato=esquema,
                               max_tokens=max_tokens, temperatura=temperatura)
            try:
                return json.loads(texto[texto.find("{"): texto.rfind("}") + 1])
            except ValueError:
                pass
        raise ErrorIA("Galena no ha podido escribir la respuesta. Inténtalo otra vez.")

    def estado(self) -> dict:
        return ia_propia.estado()


class FakeIA:
    """Respuestas simuladas: para pruebas y para enseñar la app sin gastar."""

    def pista(self, prompt: str) -> str:
        return "(Consejo simulado) Añade el teléfono de la farmacia a la biografía."

    def evaluar(self, prompt: str) -> dict:
        ids = [l.split(" | ")[0] for l in prompt.splitlines() if " | " in l and not l.startswith("Rúbrica")]
        return {
            "criterios": [{"id": i, "mirado": "La biografía.", "encontrado": "Valoración simulada.",
                           "razonamiento": "Cumple el criterio a medias.", "puntos": 0.5,
                           "mejora": "Añade el teléfono: «Tel. 960 000 000»."} for i in ids],
            "fortalezas": "Has completado todos los apartados.",
            "mejorar": "Explica mejor qué servicios ofrece la farmacia.",
        }


    def describir_imagenes(self, imagenes: list[str], prompt: str) -> list[str]:
        return [f"(Descripción simulada) Producto de dermocosmética sobre un mostrador, imagen {i + 1}." for i in range(len(imagenes))]

    def json(self, prompt: str, esquema: dict, max_tokens: int = 800, temperatura: float = 0.8) -> dict:
        if "comentarios" in esquema["properties"]:
            nombres = {"pregunta": "marta_runner", "salud": "lola.vecina", "queja": "pepe_63", "bulo": "jaume.fit", "elogio": "anaib"}
            tipos = re.findall(r"^\d+\. (\w+):", prompt, flags=re.M)
            return {"comentarios": [{"usuario": nombres.get(x, "seguidor"), "quien": "Vecina de 40 años, curiosa.", "tipo": x,
                                     "texto": f"(Comentario simulado: {x}) ¿Y esto cómo se usa?"} for x in tipos]}
        conversacion = prompt.split("Conversación hasta ahora:")[-1].split("Cómo reaccionar:")[0].lower()
        if "pasa por la farmacia" in conversacion:
            return {"texto": "¡Gracias! Me paso mañana.", "resuelto": True}
        return {"texto": "Vale, pero ¿y en mi caso?", "resuelto": False}


@lru_cache
def get_ia():
    return FakeIA() if get_settings().llm_provider == "fake" else IALocal()


def estado_ia() -> dict:
    ia = get_ia()
    return ia.estado() if hasattr(ia, "estado") else {"ok": True}
