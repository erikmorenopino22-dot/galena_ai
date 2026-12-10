"""La barra de progreso: solo avanza, se reparte en tramos y las evaluaciones avisan de cada lote."""
import threading

from app import progreso, valoracion


def test_la_barra_solo_avanza_y_termina_en_100():
    progreso.iniciar(901, "Empezando")
    progreso.poner(901, 40, "Mirando")
    progreso.poner(901, 10, "Un trabajo lento que acaba tarde")  # no retrocede
    assert progreso.leer(901) == {"activo": True, "porcentaje": 40, "texto": "Un trabajo lento que acaba tarde"}
    progreso.poner(901, 150)  # nunca llega a 100 sin terminar
    assert progreso.leer(901)["porcentaje"] == 99
    progreso.terminar(901)
    assert progreso.leer(901) == {"activo": False, "porcentaje": 100, "texto": "Listo"}
    progreso.poner(901, 5, "tarde")  # ya terminada: no cambia
    assert progreso.leer(901)["porcentaje"] == 100
    assert progreso.leer(902) == {"activo": False, "porcentaje": 0, "texto": ""}


def test_un_tramo_reparte_su_trozo_entre_los_trabajos():
    progreso.iniciar(903)
    av = progreso.tramo(903, 45, 95, "Grupo {hechos} de {total}")
    av(1, 4)
    assert progreso.leer(903)["porcentaje"] == 58  # 45 + 50/4 = 57,5, redondeado
    assert progreso.leer(903)["texto"] == "Grupo 1 de 4"
    av(4, 4)
    assert progreso.leer(903)["porcentaje"] == 95


class IA:
    def __init__(self, olvida=()):
        self.olvida = set(olvida)

    def evaluar(self, prompt):
        ids = [l.split(" | ")[0] for l in prompt.splitlines()]
        saltar, self.olvida = self.olvida, set()  # olvida esos criterios solo la primera vez
        return {"criterios": [{"id": i, "cumple": True} for i in ids if i not in saltar]}


def rubrica(n):
    return [{"id": f"c{i}", "texto": f"T{i}", "puntos": 1} for i in range(n)]


def test_evaluar_avisa_de_cada_lote_y_suma_la_segunda_ronda():
    visto, cerrojo = [], threading.Lock()

    def avance(h, t):
        with cerrojo:
            visto.append((h, t))

    valoracion.evaluar(IA(), rubrica(20), lambda lote: "\n".join(f'{r["id"]} | {r["texto"]}' for r in lote), avance)
    assert sorted(h for h, _ in visto) == [1, 2, 3] and {t for _, t in visto} == {3}  # 20 criterios = 3 lotes de 8

    visto.clear()
    valoracion.evaluar(IA(olvida=["c0"]), rubrica(8), lambda lote: "\n".join(f'{r["id"]} | {r["texto"]}' for r in lote), avance)
    # un lote, y como falta c0 se pide otra vez: el total pasa de 1 a 2
    assert [h for h, _ in visto] == [1, 2] and visto[-1][1] == 2
