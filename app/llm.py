"""Acceso a la IA de Galena.

Toda la IA se ejecuta en el equipo del centro (ver ia_propia.py). Para las
pruebas automáticas hay una versión simulada (LLM_PROVIDER=fake).
"""
import json
import re
import time
from functools import lru_cache

from . import ia_propia
from .config import get_settings
from .prompts import ESQUEMA_VALORACION


class ErrorIA(Exception):
    """El modelo no ha podido responder."""


def leer_valoracion(texto: str) -> dict:
    """Saca la valoración del texto de la IA. Si la respuesta se cortó a mitad (el modelo se quedó sin
    espacio), rescata los criterios que sí llegaron completos en lugar de tirarlo todo."""
    try:
        datos = json.loads(texto[texto.find("{"): texto.rfind("}") + 1])
        if isinstance(datos.get("criterios"), list):
            return datos
    except ValueError:
        pass
    criterios: list[dict] = []
    i = texto.find('"criterios"')
    pos = texto.find("[", i) + 1 if i >= 0 else 0
    decodificador = json.JSONDecoder()
    while pos:
        k = texto.find("{", pos)
        if k < 0:
            break
        try:
            obj, pos = decodificador.raw_decode(texto, k)
        except ValueError:
            break
        if isinstance(obj, dict) and "id" in obj:
            criterios.append(obj)
    return {"criterios": criterios}


def ids_del_prompt(prompt: str) -> list[str]:
    """Los ids de criterio que aparecen en las filas «id | criterio | bloque» de la rúbrica del prompt."""
    return [x for x in (l.split(" | ")[0] for l in prompt.splitlines() if " | " in l) if re.fullmatch(r"[\w-]{1,40}", x)]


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
        self.plazo = s.ollama_plazo
        # El tiempo de espera es por trozo recibido: mientras la IA va escribiendo no se corta.
        self.c = httpx.Client(timeout=httpx.Timeout(s.ollama_timeout, connect=5))

    def calentar(self) -> None:
        """Carga el modelo en memoria al arrancar, para que la primera valoración no pague la carga."""
        try:
            self.c.post(self.url + "/api/generate", json={"model": self.modelo_chat, "prompt": "", "keep_alive": "30m"})
        except Exception:
            pass

    def _chat_completo(self, modelo: str, mensajes: list[dict], formato: dict | None = None, max_tokens: int = 400,
                       temperatura: float | None = None) -> tuple[str, bool]:
        """Devuelve el texto y si la respuesta se cortó por llegar al límite de longitud."""
        cuerpo = {
            "model": modelo,
            "messages": mensajes,
            "stream": True,
            "think": False,  # los modelos que razonan (Gemma 4) gastarían el límite de la respuesta pensando en voz alta
            "keep_alive": "30m",  # mantiene el modelo cargado entre mensajes
            "options": {"temperature": temperatura if temperatura is not None else (0.2 if formato else 0.7), "num_predict": max_tokens, "num_ctx": 8192},
        }
        if formato:
            cuerpo["format"] = formato
        demasiado = ErrorIA("Galena está tardando demasiado. Puede que haya mucha gente a la vez: espera un momento y vuelve a intentarlo.")
        partes: list[str] = []
        cortada = False
        inicio = time.monotonic()
        try:
            with self.c.stream("POST", self.url + "/api/chat", json=cuerpo) as r:
                if r.status_code == 404:
                    raise ErrorIA(f"La IA «{modelo}» no está preparada en este equipo. Cierra Galena y vuelve a abrirlo con el lanzador.")
                if r.status_code >= 400:
                    raise ErrorIA("Galena ha dado un error. Inténtalo de nuevo.")
                for linea in r.iter_lines():
                    if not linea.strip():
                        continue
                    try:
                        trozo = json.loads(linea)
                    except ValueError:
                        continue
                    if trozo.get("error"):
                        raise ErrorIA("Galena ha dado un error. Inténtalo de nuevo.")
                    partes.append((trozo.get("message") or {}).get("content", ""))
                    if time.monotonic() - inicio > self.plazo:
                        raise demasiado
                    if trozo.get("done"):
                        cortada = trozo.get("done_reason") == "length"
                        break
        except self._httpx.ConnectError as e:
            raise ErrorIA("Galena no está en marcha. Pide a quien administra el equipo que vuelva a abrir Galena.") from e
        except self._httpx.TimeoutException as e:
            raise demasiado from e
        # Algunos modelos "razonan" antes de responder; esa parte no se muestra.
        texto = re.sub(r"<think>.*?</think>", "", "".join(partes), flags=re.S).strip()
        return texto, cortada

    def _chat(self, *args, **kwargs) -> str:
        return self._chat_completo(*args, **kwargs)[0]

    def evaluar(self, prompt: str) -> dict:
        """Valora los criterios que trae el prompt. Devuelve lo que ha llegado completo (puede faltar alguno
        si la respuesta se cortó: quien llama pide solo los que falten)."""
        esquema = ESQUEMA_VALORACION
        prompt += "\n\nResponde solo con un objeto JSON con los campos: criterios (lista con id, mirado, encontrado, razonamiento, cumple y mejora, en ese orden), fortalezas y mejorar."
        # Espacio para escribir: unos 330 tokens por criterio. El prompt ocupa unos 4000 de los 8192 del contexto.
        n = len(ids_del_prompt(prompt))
        limite = min(3500, 400 + 330 * n) if n else 3000
        for _ in range(2):  # los modelos pequeños a veces fallan el formato: se reintenta una vez
            texto, _cortada = self._chat_completo(self.modelo_eval, [{"role": "user", "content": prompt}],
                                                  formato=esquema, max_tokens=limite)
            datos = leer_valoracion(texto)
            if datos["criterios"]:
                if len(datos["criterios"]) < n:
                    print(f"[Galena] La IA «{self.modelo_eval}» devolvió {len(datos['criterios'])} de {n} criterios "
                          f"(cortada: {_cortada}). Final de la respuesta: {texto[-200:]!r}", flush=True)
                return datos
            print(f"[Galena] La IA «{self.modelo_eval}» no devolvió ningún criterio válido (cortada: {_cortada}, "
                  f"{len(texto)} caracteres). Principio de la respuesta: {texto[:400]!r}", flush=True)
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

    def evaluar(self, prompt: str) -> dict:
        ids = ids_del_prompt(prompt)
        return {
            "criterios": [{"id": i, "mirado": "La biografía.", "encontrado": "Valoración simulada.",
                           "razonamiento": "Se cumple." if n % 2 == 0 else "No se cumple.", "cumple": n % 2 == 0,
                           "mejora": "Añade el teléfono: «Tel. 960 000 000»."} for n, i in enumerate(ids)],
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
