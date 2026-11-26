"""Piezas de la valoración que comparten la entrega del alumno y el evaluador de la profesora."""
from datetime import datetime, timezone

from . import prompts
from .config import get_settings
from .llm import get_ia

LOTE_IMAGENES = 2  # imágenes por llamada a la IA: con poca memoria, mejor de pocas en pocas


def mirar_imagenes(datos: dict, imagenes: list[dict]) -> None:
    """Galena describe las imágenes por lotes y lo añade a cada publicación
    (la descripción se guarda; las imágenes no)."""
    pubs = datos["publicaciones"]
    for i in range(0, len(imagenes), LOTE_IMAGENES):
        lote = [x for x in imagenes[i:i + LOTE_IMAGENES] if x["publicacion"] < len(pubs)]
        if not lote:
            continue
        descripciones = get_ia().describir_imagenes(
            [x["b64"] for x in lote], prompts.describir_imagenes([pubs[x["publicacion"]] for x in lote]))
        for x, d in zip(lote, descripciones):
            if d:
                pubs[x["publicacion"]]["imagen"] = d[:600]


def valorar(rubrica: list[dict], bruto: dict) -> dict:
    """Convierte la respuesta de la IA en la propuesta de valoración, criterio por criterio."""
    recibidos = {c.get("id"): c for c in bruto.get("criterios", []) if isinstance(c, dict)}
    criterios = []
    for r in rubrica:
        c = recibidos.get(r["id"], {})
        maximo = float(r["puntos"])
        try:
            p = max(0.0, min(maximo, float(c.get("puntos", 0))))
        except (TypeError, ValueError):
            p = 0.0
        # El nivel se deduce siempre de los puntos, para que nunca se contradigan.
        nivel = "logrado" if p >= maximo else "parcial" if p > 0 else "no_logrado"
        texto = {k: str(c.get(k, "") or "")[:700] for k in ("mirado", "encontrado", "razonamiento", "mejora")}
        # "evidencia" se mantiene para las valoraciones y herramientas de versiones anteriores.
        criterios.append({"id": r["id"], "nivel": nivel, "puntos": p, **texto,
                          "evidencia": (texto["encontrado"] or str(c.get("evidencia", "") or ""))[:500]})
    return {
        "criterios": criterios,
        "fortalezas": str(bruto.get("fortalezas", ""))[:800],
        "mejorar": str(bruto.get("mejorar", ""))[:800],
        "modelo": f"{get_settings().ia_nombre} sobre {get_settings().ia_modelo_base}",
        "fecha": datetime.now(timezone.utc).isoformat(),
    }
