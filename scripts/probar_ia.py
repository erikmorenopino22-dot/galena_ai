"""Prueba la IA de Galena con un grupo de criterios y enseña qué contesta, sin tocar la base de datos.
    python -m scripts.probar_ia            (o doble clic en «Probar IA.bat»)
Sirve para ver por qué sale «La valoración no ha llegado completa»: si el modelo no existe, si contesta
vacío, si piensa en voz alta, si se corta o si tarda demasiado."""
import json
import time
from pathlib import Path

import httpx

from app import prompts
from app.config import get_settings
from app.llm import IALocal, ids_del_prompt, leer_valoracion

s = get_settings()
url = s.ollama_url.rstrip("/")
print(f"Ollama: {url}\nIA de Galena: «{s.ia_nombre}» sobre «{s.ia_modelo_base}»\n")

try:
    v = httpx.get(url + "/api/version", timeout=8).json()
    print("Versión de Ollama:", v.get("version"))
    modelos = [m["name"] for m in httpx.get(url + "/api/tags", timeout=8).json().get("models", [])]
    print("Modelos instalados:", ", ".join(modelos) or "(ninguno)")
except Exception as e:
    print(f"NO LLEGO A OLLAMA ({e}). Revisa OLLAMA_URL en .env, que la Spark esté encendida y el puerto abierto.")
    raise SystemExit(1)
if not any(m == s.ia_nombre or m.startswith(s.ia_nombre + ":") for m in modelos):
    print(f"\nFALTA la IA «{s.ia_nombre}» en ese Ollama. Cierra Galena y ábrela con el lanzador para que la cree"
          f" (hace falta antes tener «{s.ia_modelo_base}» descargado allí).")
    raise SystemExit(1)

caso = next(c for c in json.loads((Path(__file__).parent.parent / "seed" / "casos.json").read_text(encoding="utf-8"))
            if c["tipo"] == "cuenta")
lote = [r for r in caso["rubrica"] if not r.get("manual")][:s.ia_lote_eval]
ficha = ("Usuario: @farmacia_demo. Nombre: Farmacia Demo. Biografía: Tu farmacia de barrio en València. Tel. 960 000 000. "
         "Seguidores: 850. Publicaciones: 40. Últimas publicaciones: 1) Consejos de protección solar (carrusel). "
         "2) Horario de verano (imagen).")
prompt = prompts.evaluacion(caso["titulo"], lote, [{"apartado": "Datos leídos de Instagram", "texto": ficha}], "", "es", tipo="cuenta")
prompt += "\n\nResponde solo con un objeto JSON con los campos: criterios (lista con id, mirado, encontrado, razonamiento, cumple y mejora, en ese orden), fortalezas y mejorar."
n = len(ids_del_prompt(prompt))
print(f"\nPidiendo {n} criterios (prompt de {len(prompt)} caracteres)…")
ia = IALocal()
t0 = time.time()
try:
    texto, cortada = ia._chat_completo(ia.modelo_eval, [{"role": "user", "content": prompt}], formato=prompts.ESQUEMA_VALORACION,
                                       max_tokens=min(3500, 400 + 330 * n))
except Exception as e:
    print(f"ERROR tras {time.time() - t0:.0f} s: {e}")
    raise SystemExit(1)
dt = time.time() - t0
datos = leer_valoracion(texto)
print(f"Tiempo: {dt:.1f} s · caracteres: {len(texto)} · cortada por longitud: {cortada} · criterios válidos: {len(datos['criterios'])} de {n}")
print("\n--- Principio de la respuesta ---\n" + texto[:700])
print("\n--- Final de la respuesta ---\n" + texto[-300:])
print("\nRESULTADO del grupo suelto:", "BIEN" if len(datos["criterios"]) == n else "INCOMPLETA: copia todo lo de arriba y envíamelo")

# ---- Prueba completa: como al entregar de verdad (ficha larga, todos los criterios, grupos a la vez) ----
from app import valoracion
from app.llm import ErrorIA

posts = " ".join(f"{i}) Publicación del día {i}: «Hoy en la farmacia te recomendamos revisar tu botiquín antes del invierno. "
                 f"Pregunta a tu farmacéutico, consulta sin compromiso. #farmacia #salud #valencia #consejos». "
                 f"Imagen: mostrador de farmacia con productos de dermocosmética ordenados por gamas, luz cálida, texto superpuesto. "
                 f"Likes: {20 + i}, comentarios: {i % 4}." for i in range(1, 13))
ficha_larga = ficha + " " + posts
para = [{"apartado": "Enlace de la cuenta", "texto": "https://www.instagram.com/farmacia_demo/"},
        {"apartado": "Datos leídos de Instagram", "texto": ficha_larga}]
todos = [r for r in caso["rubrica"]]
print(f"\nPrueba completa: {len([r for r in todos if not r.get('manual')])} criterios, ficha de {len(ficha_larga)} caracteres, "
      f"{s.ia_paralelo} peticiones a la vez en grupos de {s.ia_lote_eval}…")
t0 = time.time()
try:
    res = valoracion.evaluar(ia, todos, lambda l: prompts.evaluacion(caso["titulo"], l, para, "", "es", tipo="cuenta"),
                             lambda h, tot: print(f"  grupo {h} de {tot} listo a los {time.time() - t0:.0f} s"))
    print(f"RESULTADO de la prueba completa: BIEN, {len(res['criterios'])} criterios en {time.time() - t0:.0f} s")
except ErrorIA as e:
    print(f"RESULTADO de la prueba completa: FALLA tras {time.time() - t0:.0f} s: {e}")
    print("Copia también las líneas «[Galena]» de arriba, si hay.")
