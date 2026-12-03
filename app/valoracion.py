"""Piezas de la valoración que comparten la entrega del alumno y el evaluador de la profesora."""
from datetime import datetime, timezone

from . import prompts
from .config import get_settings
from .llm import get_ia

LOTE_IMAGENES = 2  # imágenes por llamada a la IA: con poca memoria, mejor de pocas en pocas


def mirar_imagenes(datos: dict, imagenes: list[dict]) -> None:
    """Galena describe las imágenes por lotes y lo añade a cada publicación (y a «foto_perfil»).
    La descripción se guarda; las imágenes no. «publicacion» = -1 es la foto de perfil."""
    pubs = datos["publicaciones"]
    validas = [x for x in imagenes if x["publicacion"] < len(pubs)]
    for i in range(0, len(validas), LOTE_IMAGENES):
        lote = validas[i:i + LOTE_IMAGENES]
        que = [{"tipo": "foto de perfil de la cuenta", "texto": "(es la foto de perfil)"} if x["publicacion"] < 0
               else pubs[x["publicacion"]] for x in lote]
        descripciones = get_ia().describir_imagenes([x["b64"] for x in lote], prompts.describir_imagenes(que))
        for x, d in zip(lote, descripciones):
            if not d:
                continue
            if x["publicacion"] < 0:
                datos["foto_perfil"] = d[:600]
            else:
                pubs[x["publicacion"]]["imagen"] = d[:600]


def _cumple(c: dict, maximo: float) -> bool:
    """Sí o No. Admite también respuestas antiguas con «puntos» (cuenta como Sí si llega a la mitad)."""
    if isinstance(c.get("cumple"), bool):
        return c["cumple"]
    try:
        return float(c.get("puntos", 0)) >= maximo / 2 > 0
    except (TypeError, ValueError):
        return False


def valorar(rubrica: list[dict], bruto: dict) -> dict:
    """Convierte la respuesta de la IA en la propuesta de valoración, criterio por criterio.
    Cada criterio es Sí (todos sus puntos) o No (0). Los marcados como «manual» los valora
    solo la profesora: quedan pendientes."""
    recibidos = {c.get("id"): c for c in bruto.get("criterios", []) if isinstance(c, dict)}
    criterios = []
    for r in rubrica:
        maximo = float(r["puntos"])
        if r.get("manual"):
            criterios.append({"id": r["id"], "nivel": "pendiente", "puntos": 0.0, "cumple": None, "mirado": "",
                              "encontrado": "", "razonamiento": "", "mejora": "",
                              "evidencia": "Este criterio lo valora tu profesora."})
            continue
        c = recibidos.get(r["id"], {})
        si = _cumple(c, maximo)
        texto = {k: str(c.get(k, "") or "")[:700] for k in ("mirado", "encontrado", "razonamiento", "mejora")}
        # "evidencia" se mantiene para las valoraciones y herramientas de versiones anteriores.
        criterios.append({"id": r["id"], "nivel": "logrado" if si else "no_logrado", "puntos": maximo if si else 0.0,
                          "cumple": si, **texto,
                          "evidencia": (texto["encontrado"] or str(c.get("evidencia", "") or ""))[:500]})
    return {
        "criterios": criterios,
        "fortalezas": str(bruto.get("fortalezas", ""))[:800],
        "mejorar": str(bruto.get("mejorar", ""))[:800],
        "modelo": f"{get_settings().ia_nombre} sobre {get_settings().ia_modelo_base}",
        "fecha": datetime.now(timezone.utc).isoformat(),
    }


def resumen(rubrica: list[dict], criterios: list[dict]) -> dict:
    """Puntuación simplificada: total, máximo y subtotales por bloque (para la pantalla y el Excel)."""
    por_id = {c["id"]: c for c in criterios}
    bloques: dict[str, dict] = {}
    total = maximo = pendiente = 0.0
    for r in rubrica:
        b = bloques.setdefault(r.get("seccion") or "", {"seccion": r.get("seccion") or "", "puntos": 0.0, "maximo": 0.0,
                                                          "cumplidos": 0, "criterios": 0, "pendientes": 0})
        c = por_id.get(r["id"], {})
        b["maximo"] += float(r["puntos"])
        b["criterios"] += 1
        maximo += float(r["puntos"])
        if c.get("nivel") == "pendiente" or not c:
            b["pendientes"] += 1
            pendiente += float(r["puntos"])
            continue
        p = float(c.get("puntos", 0))
        b["puntos"] += p
        total += p
        b["cumplidos"] += 1 if p > 0 else 0
    redondea = lambda x: round(x, 2)
    return {"total": redondea(total), "maximo": redondea(maximo), "pendiente": redondea(pendiente),
            "bloques": [{**b, "puntos": redondea(b["puntos"]), "maximo": redondea(b["maximo"])} for b in bloques.values()]}
