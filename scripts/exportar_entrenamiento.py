"""Exporta las prácticas revisadas por el profesorado como datos de entrenamiento
para ajustar la IA propia del centro (ver ENTRENAR_IA.md).

Uso:  python -m scripts.exportar_entrenamiento [carpeta_destino]

Genera, en formato de conversación JSONL (compatible con las herramientas
habituales de ajuste fino):
  valoracion.jsonl  La entrega y la rúbrica como entrada; la NOTA DEL PROFESORADO
                    como respuesta esperada. Enseña a Galena a valorar como lo
                    hace el equipo docente del centro.
  resumen.txt       Cuántos ejemplos hay y cuánto coincide hoy la IA con el profesorado.

Anonimización: no se exporta ningún alias, grupo ni identificador, y el alias
del alumno se sustituye por [alumno] si aparece dentro de la entrega. Aun así,
revisa los archivos antes de usarlos: un alumno pudo escribir datos personales.
"""
import json
import re
import sys
from pathlib import Path

from sqlalchemy import select

from app import prompts
from app.db import Base, SessionLocal, engine
from app.models import Sesion
from app.routers.sesiones import campos as campos_de
from app.routers.sesiones import material as material_de
from app.routers.sesiones import propuesta as propuesta_de

UMBRAL_RECOMENDADO = 300


def anonimizar(texto: str, alias: str) -> str:
    if alias and len(alias) >= 2:
        texto = re.sub(re.escape(alias), "[alumno]", texto, flags=re.I)
        for parte in alias.split():
            if len(parte) >= 3:
                texto = re.sub(rf"\b{re.escape(parte)}\b", "[alumno]", texto, flags=re.I)
    return texto


def nivel(puntos: float, maximo: float) -> str:
    return "logrado" if puntos >= maximo else "parcial" if puntos > 0 else "no_logrado"


def main():
    destino = Path(sys.argv[1] if len(sys.argv) > 1 else "datos_entrenamiento")
    destino.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(engine)

    n_val = criterios_total = criterios_iguales = 0
    with SessionLocal() as db, \
            open(destino / "valoracion.jsonl", "w", encoding="utf-8") as f_val:
        for s in db.scalars(select(Sesion).where(Sesion.estado == "revisada").order_by(Sesion.id)):
            alias = s.alumno.alias
            if not campos_de(s):
                continue  # prácticas antiguas del simulador de mostrador
            campos = [{"apartado": c["apartado"], "texto": anonimizar(c["texto"], alias)} for c in material_de(s)]
            nota = s.evaluacion_profe or {}
            ia = {c["id"]: c for c in (s.propuesta_ia or {}).get("criterios", [])}

            # --- valoración: entrada = práctica + rúbrica; salida = criterio del profesorado ---
            criterios = []
            for r in s.rubrica:
                maximo = float(r["puntos"])
                p = float(nota.get("puntos", {}).get(r["id"], 0))
                propuesta = ia.get(r["id"])
                coincide = propuesta is not None and abs(float(propuesta["puntos"]) - p) < 1e-9
                criterios_total += 1
                criterios_iguales += coincide
                # El razonamiento de la IA solo se conserva si el profesorado le dio la razón.
                def campo(k):
                    v = propuesta.get(k) or (propuesta.get("evidencia", "") if k == "encontrado" else "")
                    return anonimizar(v, alias) if coincide else ""
                criterios.append({"id": r["id"], "mirado": campo("mirado"), "encontrado": campo("encontrado"),
                                  "razonamiento": campo("razonamiento"), "puntos": p, "mejora": campo("mejora")})
            comentario = anonimizar(nota.get("comentario", ""), alias)
            indicaciones, motivo = s.caso.personaje or "", propuesta_de(s)
            if motivo:  # igual que al valorar una actividad de mejora
                indicaciones = (indicaciones + "\n\n" + prompts.prompt_mejora(motivo["origen_titulo"], motivo["criterios"])).strip()
            propuesta_ia = s.propuesta_ia or {}
            respuesta = {"criterios": criterios,
                         "fortalezas": anonimizar(propuesta_ia.get("fortalezas", ""), alias),
                         "mejorar": comentario or anonimizar(propuesta_ia.get("mejorar", ""), alias)}
            f_val.write(json.dumps({"messages": [
                {"role": "user", "content": prompts.evaluacion(s.caso_titulo, s.rubrica, campos, indicaciones, s.idioma,
                                                               tipo=s.caso.tipo or "entrega")},
                {"role": "assistant", "content": json.dumps(respuesta, ensure_ascii=False)},
            ]}, ensure_ascii=False) + "\n")
            n_val += 1


    acuerdo = f"{100 * criterios_iguales / criterios_total:.0f} %" if criterios_total else "sin datos"
    resumen = f"""Datos de entrenamiento de Galena

Entregas revisadas exportadas:  {n_val}
Ejemplos de valoración:          {n_val}  (recomendado para empezar: {UMBRAL_RECOMENDADO} o más)

Coincidencia actual entre Galena y el profesorado: {acuerdo} de los criterios.
Cuanto más baja sea, más puede mejorar la IA si se entrena con estos datos.

Antes de usarlos, revisa que no haya datos personales en las entregas del alumnado.
"""
    (destino / "resumen.txt").write_text(resumen, encoding="utf-8")
    print(resumen)
    print(f"Archivos guardados en: {destino.resolve()}")


if __name__ == "__main__":
    main()
