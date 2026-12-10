"""Progreso de una evaluación en curso, para la barra que ve el alumno.

La evaluación (leer la cuenta, mirar las imágenes, puntuar) es una sola petición que tarda de
medio minuto a unos minutos. Mientras tanto, la pantalla pregunta cada segundo «¿cómo va?» y
pinta la barra con lo que aquí se haya apuntado. Es memoria del propio programa: si se reinicia,
la evaluación en curso se pierde igualmente, así que no hace falta guardarlo en la base de datos."""
import threading
import time

_VIDA = 3600  # segundos: lo que no se ha tocado en una hora se olvida
_lock = threading.Lock()
_estado: dict[int, dict] = {}


def _limpiar(ahora: float) -> None:
    for k in [k for k, v in _estado.items() if ahora - v["t"] > _VIDA]:
        del _estado[k]


def iniciar(sesion_id: int, texto: str = "Empezando…") -> None:
    with _lock:
        ahora = time.monotonic()
        _limpiar(ahora)
        _estado[sesion_id] = {"porcentaje": 1, "texto": texto, "t": ahora, "fin": False}


def poner(sesion_id: int, porcentaje: float, texto: str | None = None) -> None:
    """Apunta cómo va. La barra solo avanza: un trabajo lento que termina tarde nunca la hace retroceder."""
    with _lock:
        e = _estado.get(sesion_id)
        if e is None or e["fin"]:
            return
        e["porcentaje"] = max(e["porcentaje"], min(99, int(round(porcentaje))))
        if texto:
            e["texto"] = texto
        e["t"] = time.monotonic()


def terminar(sesion_id: int) -> None:
    with _lock:
        e = _estado.get(sesion_id)
        if e is not None:
            e.update(porcentaje=100, texto="Listo", fin=True, t=time.monotonic())


def olvidar(sesion_id: int) -> None:
    with _lock:
        _estado.pop(sesion_id, None)


def leer(sesion_id: int) -> dict:
    with _lock:
        e = _estado.get(sesion_id)
        if e is None:
            return {"activo": False, "porcentaje": 0, "texto": ""}
        return {"activo": not e["fin"], "porcentaje": e["porcentaje"], "texto": e["texto"]}


def tramo(sesion_id: int, desde: float, hasta: float, texto: str):
    """Devuelve una función avance(hechos, total) que reparte ese tramo de la barra entre los trabajos.
    «texto» admite {hechos} y {total}."""
    def avance(hechos: int, total: int) -> None:
        total = max(total, 1)
        poner(sesion_id, desde + (hasta - desde) * min(hechos, total) / total, texto.format(hechos=hechos, total=total))
    return avance
