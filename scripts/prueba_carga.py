"""Prueba de carga: simula a una clase practicando a la vez y mide si el
servidor responde a tiempo.

Uso (con Galena abierta, en el propio servidor o desde otro equipo de la red):

  .venv/bin/python -m scripts.prueba_carga --email profe@centro.es              (Linux / Mac)
  .venv\\Scripts\\python -m scripts.prueba_carga --email profe@centro.es         (Windows)

Opciones:
  --servidor URL     dirección de Galena (por defecto http://localhost:8000)
  --alumnos N        alumnado simulado a la vez (por defecto 25)
  --consejos N       veces que cada uno pide consejo a Galena antes de entregar (por defecto 2)
  --pausa S          segundos de media entre una acción y otra, lo que tarda en escribir (por defecto 30)
  --sin-valoracion   no pedir la valoración final (la parte que más carga la IA)
  --conservar        no borrar el grupo de prueba al terminar
  --enlace URL       para la actividad de evaluar la cuenta: enlace de una cuenta profesional que
                     usarán todos los alumnos simulados (necesita la conexión con Instagram)

Crea un grupo temporal «Prueba de carga», lo usa con alumnado ficticio y al
terminar lo borra con todas sus prácticas. Pide la contraseña del profesor
(o la lee de la variable GALENA_PASSWORD). Guarda el informe en un archivo.
"""
import argparse
import asyncio
import getpass
import os
import random
import statistics
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import httpx

TEXTOS = [
    "@farmacia_ejemplo",
    "Farmacia Ejemplo | Dermocosmética y salud",
    "Tu farmacia de barrio. Dermocosmética, nutrición y consejo farmacéutico. Calle Mayor 1, València. Tel. 960 000 000",
    "Calle Mayor 1, València",
    "960 000 000",
]

# Umbrales en segundos (percentil 90): (bien, aceptable)
UMBRAL_CONSEJO = (15, 30)
UMBRAL_VALORACION = (45, 90)


class Fallo(Exception):
    pass


async def peticion(cliente, metodo, ruta, token=None, **kw):
    cab = {"Authorization": f"Bearer {token}"} if token else {}
    r = await cliente.request(metodo, "/api" + ruta, headers=cab, **kw)
    if r.status_code >= 400:
        try:
            detalle = r.json().get("detail")
        except ValueError:
            detalle = None
        raise Fallo(f"{r.status_code}: {detalle or r.text[:120]}")
    return r.json()


async def alumno(n, cliente, args, codigo, casos, medidas, errores, avance):
    await asyncio.sleep(random.uniform(0, 10))  # no llegan todos en el mismo segundo
    try:
        tok = (await peticion(cliente, "POST", "/alumno/entrar",
                              json={"codigo": codigo, "alias": f"prueba-{n:02d}", "pin": "0000"}))["token"]
        caso = casos[n % len(casos)]
        sesion = await peticion(cliente, "POST", "/sesiones", tok, json={"caso_id": caso, "idioma": "es"})
    except Exception as e:
        errores["entrar"].append(str(e))
        return
    if sesion.get("tipo") == "cuenta":
        textos = [args.enlace]
    elif sesion.get("tipo") == "comunidad":
        textos = ["¿Vas a la nieve? El sol de montaña quema más. Te enseñamos a aplicar el protector solar. "
                  "[Reel: la farmacéutica lo aplica en la cara de una clienta]"]
    else:
        textos = [TEXTOS[i % len(TEXTOS)] for i in range(len(sesion["campos"]))]
    for i in range(args.consejos):
        await asyncio.sleep(args.pausa * random.uniform(0.5, 1.5))
        try:
            await peticion(cliente, "PUT", f"/sesiones/{sesion['id']}/entrega", tok, json={"textos": textos})
            t = time.perf_counter()
            await peticion(cliente, "POST", f"/sesiones/{sesion['id']}/pista", tok)
            medidas["consejo"].append(time.perf_counter() - t)
        except Exception as e:
            errores["consejo"].append(str(e))
        avance["hechas"] += 1
    if sesion.get("tipo") == "comunidad":
        # Publica y responde una vez a cada seguidor: cada paso es una respuesta de Galena.
        try:
            await peticion(cliente, "PUT", f"/sesiones/{sesion['id']}/entrega", tok, json={"textos": textos})
            t = time.perf_counter()
            hilo = (await peticion(cliente, "POST", f"/sesiones/{sesion['id']}/publicar", tok))["hilo"]
            medidas["consejo"].append(time.perf_counter() - t)
            for i, _ in enumerate(hilo["comentarios"]):
                await asyncio.sleep(args.pausa * random.uniform(0.5, 1.5))
                t = time.perf_counter()
                await peticion(cliente, "POST", f"/sesiones/{sesion['id']}/responder", tok,
                               json={"comentario": i, "texto": "¡Gracias por comentar! Pásate por la farmacia y te lo explicamos."})
                medidas["consejo"].append(time.perf_counter() - t)
        except Exception as e:
            errores["consejo"].append(str(e))
    elif not args.sin_valoracion:
        await asyncio.sleep(args.pausa * random.uniform(0.5, 1.5))
        try:
            await peticion(cliente, "PUT", f"/sesiones/{sesion['id']}/entrega", tok, json={"textos": textos})
        except Exception as e:
            errores["valoracion"].append(str(e))
    if not args.sin_valoracion:
        t = time.perf_counter()
        try:
            await peticion(cliente, "POST", f"/sesiones/{sesion['id']}/terminar", tok)
            medidas["valoracion"].append(time.perf_counter() - t)
        except Exception as e:
            errores["valoracion"].append(str(e))
        avance["hechas"] += 1


def percentil(valores, p):
    if not valores:
        return None
    v = sorted(valores)
    return v[min(len(v) - 1, int(round(p / 100 * (len(v) - 1))))]


def veredicto(p90, total, fallos, umbral):
    if total == 0:
        return "SIN DATOS", "No se ha completado ninguna petición."
    if fallos / (total + fallos) > 0.05:
        return "INSUFICIENTE", f"Han fallado {fallos} de {total + fallos} peticiones."
    if p90 <= umbral[0]:
        return "BIEN", "El alumnado apenas notará la espera."
    if p90 <= umbral[1]:
        return "ACEPTABLE", "Se nota la espera, pero se puede trabajar."
    return "INSUFICIENTE", "Las esperas son demasiado largas para una clase."


async def principal(args, password):
    limites = httpx.Limits(max_connections=args.alumnos + 10)
    async with httpx.AsyncClient(base_url=args.servidor.rstrip("/"), timeout=300, limits=limites) as cliente:
        try:
            estado = await peticion(cliente, "GET", "/estado")
        except (httpx.HTTPError, Fallo) as e:
            sys.exit(f"No se puede conectar con Galena en {args.servidor}: {e}")
        if not estado["ia"].get("ok", False):
            sys.exit("La IA no está lista: " + estado["ia"].get("motivo", "") + "\nArréglalo antes de lanzar la prueba.")
        try:
            tp = (await peticion(cliente, "POST", "/profe/login", json={"email": args.email, "password": password}))["token"]
        except Fallo as e:
            sys.exit(f"No se ha podido entrar como profesor: {e}")

        publicadas = [c for c in await peticion(cliente, "GET", "/casos", tp)
                      if c.get("publicado", True) and not c.get("mejoraDe")]  # las de mejora las propone Galena
        escritas = [c["id"] for c in publicadas if c.get("tipo", "entrega") in ("entrega", "comunidad")]
        if escritas:
            casos = escritas
        elif args.enlace:
            casos = [c["id"] for c in publicadas]
        else:
            sys.exit("La única actividad es la de evaluar la cuenta de Instagram. Añade --enlace con el enlace de una "
                     "cuenta profesional, por ejemplo: --enlace https://www.instagram.com/una_farmacia/")
        if not casos:
            sys.exit("No hay casos publicados para practicar.")
        grupo = await peticion(cliente, "POST", "/grupos", tp,
                               json={"nombre": f"Prueba de carga {datetime.now():%d/%m %H:%M}"})

        medidas, errores, avance = defaultdict(list), defaultdict(list), {"hechas": 0}
        total = args.alumnos * (args.consejos + (0 if args.sin_valoracion else 1))
        print(f"\nSimulando {args.alumnos} alumnos que piden {args.consejos} consejos a Galena cada uno"
              f"{'' if args.sin_valoracion else ' y la valoración final'}.")
        print(f"Durará unos {int((args.consejos + 1) * args.pausa / 60) + 1} a {int((args.consejos + 1) * args.pausa * 1.5 / 60) + 3} minutos. No cierres esta ventana.\n")
        inicio = time.perf_counter()
        tareas = [asyncio.create_task(alumno(n, cliente, args, grupo["codigo"], casos, medidas, errores, avance))
                  for n in range(1, args.alumnos + 1)]
        try:
            while not all(t.done() for t in tareas):
                await asyncio.sleep(5)
                print(f"  {avance['hechas']} de {total} peticiones completadas…", end="\r", flush=True)
            await asyncio.gather(*tareas)
        finally:
            if not args.conservar:
                try:
                    await peticion(cliente, "POST", f"/grupos/{grupo['id']}/activo?activo=false", tp)
                    await peticion(cliente, "DELETE", f"/grupos/{grupo['id']}", tp)
                except Exception as e:
                    print(f"\nNo se ha podido borrar el grupo de prueba ({e}). Bórralo a mano desde la pestaña Grupos.")
        duracion = time.perf_counter() - inicio

    lineas = [f"Prueba de carga de Galena, {datetime.now():%d/%m/%Y %H:%M}",
              f"Servidor: {args.servidor}   IA: {estado['ia'].get('nombre', '?')} sobre {estado['ia'].get('base', '?')}",
              f"Alumnado simulado: {args.alumnos}   Consejos por alumno: {args.consejos}   Pausa media: {args.pausa} s",
              f"Duración total: {duracion / 60:.1f} min", ""]
    peor = "BIEN"
    orden = ["BIEN", "ACEPTABLE", "SIN DATOS", "INSUFICIENTE"]
    apartados = [("consejo", "Respuestas de Galena (consejos y seguidores)", UMBRAL_CONSEJO)]
    if not args.sin_valoracion:
        apartados.append(("valoracion", "Valoración final", UMBRAL_VALORACION))
    for clave, nombre, umbral in apartados:
        v = medidas[clave]
        fallos = len(errores[clave])
        p50, p90 = percentil(v, 50), percentil(v, 90)
        nota, explicacion = veredicto(p90 or 0, len(v), fallos, umbral)
        if orden.index(nota) > orden.index(peor):
            peor = nota
        lineas.append(f"{nombre}: {nota}. {explicacion}")
        if v:
            lineas.append(f"  Normalmente {p50:.1f} s; 9 de cada 10 en menos de {p90:.1f} s; la más lenta {max(v):.1f} s"
                          f" (objetivo: menos de {umbral[0]} s; aceptable hasta {umbral[1]} s).")
        lineas.append(f"  Correctas: {len(v)}   Fallidas: {fallos}")
    if errores["entrar"]:
        lineas.append(f"Alumnos que no pudieron entrar: {len(errores['entrar'])}")
        peor = "INSUFICIENTE"
    todos = Counter(e for lista in errores.values() for e in lista)
    if todos:
        lineas += ["", "Errores más frecuentes:"] + [f"  {n} × {e}" for e, n in todos.most_common(5)]

    lineas += ["", "CONCLUSIÓN: " + {
        "BIEN": "el servidor aguanta esta carga. Se puede usar con un grupo de este tamaño.",
        "ACEPTABLE": "se puede usar, pero el alumnado notará esperas. Valora usar un modelo más pequeño o un equipo con tarjeta gráfica.",
        "INSUFICIENTE": "el servidor no aguanta esta carga. Prueba con menos alumnos a la vez (--alumnos), con el modelo gemma3:4b "
                        "(IA_MODELO_BASE en el archivo .env) o con un equipo con tarjeta gráfica.",
        "SIN DATOS": "la prueba no ha llegado a medir nada. Revisa los errores.",
    }[peor]]
    informe = "\n".join(lineas)
    print("\n\n" + informe)
    archivo = Path(f"prueba_carga_{datetime.now():%Y%m%d_%H%M}.txt")
    archivo.write_text(informe + "\n", encoding="utf-8")
    print(f"\nInforme guardado en {archivo.resolve()}")
    return peor


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    p = argparse.ArgumentParser(description="Simula a una clase usando Galena a la vez.")
    p.add_argument("--servidor", default="http://localhost:8000")
    p.add_argument("--email", required=True, help="correo de una cuenta de profesor")
    p.add_argument("--alumnos", type=int, default=25)
    p.add_argument("--consejos", type=int, default=2)
    p.add_argument("--pausa", type=float, default=30)
    p.add_argument("--sin-valoracion", action="store_true")
    p.add_argument("--conservar", action="store_true")
    p.add_argument("--enlace", default=None)
    args = p.parse_args()
    password = os.environ.get("GALENA_PASSWORD") or getpass.getpass("Contraseña del profesor: ")
    resultado = asyncio.run(principal(args, password))
    sys.exit(0 if resultado in ("BIEN", "ACEPTABLE") else 1)


if __name__ == "__main__":
    main()
