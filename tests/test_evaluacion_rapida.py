"""La valoración se reparte en lotes que se piden a la vez, y una respuesta cortada no se tira entera."""
import json
import threading
import time

import httpx
import pytest

from app import valoracion
from app.llm import ErrorIA, IALocal, leer_valoracion


def criterio(i, **extra):
    return {"id": i, "mirado": "m", "encontrado": "e", "razonamiento": "r", "cumple": True, "mejora": "x", **extra}


def test_rescata_los_criterios_completos_de_una_respuesta_cortada():
    completa = json.dumps({"criterios": [criterio("c1"), criterio("c2"), criterio("c3")], "fortalezas": "f", "mejorar": "m"})
    cortada = completa[: completa.index('"c3"') + 25]  # se corta a mitad del tercer criterio
    assert [c["id"] for c in leer_valoracion(cortada)["criterios"]] == ["c1", "c2"]
    assert len(leer_valoracion(completa)["criterios"]) == 3
    assert leer_valoracion("no es json")["criterios"] == []


def test_la_respuesta_llega_en_streaming_y_se_sabe_si_se_corto():
    def h(req):
        assert json.loads(req.content)["stream"] is True
        lineas = [{"message": {"content": '{"texto": "Hol'}, "done": False},
                  {"message": {"content": 'a"}'}, "done": True, "done_reason": "length"}]
        return httpx.Response(200, content="\n".join(json.dumps(x) for x in lineas).encode())
    ia = IALocal()
    ia.c = httpx.Client(transport=httpx.MockTransport(h))
    assert ia._chat_completo("galena", [{"role": "user", "content": "x"}]) == ('{"texto": "Hola"}', True)


def rubrica(n_ia=22, n_manual=3):
    return ([{"id": f"c{i}", "texto": f"Criterio {i}", "puntos": 1, "seccion": "B"} for i in range(1, n_ia + 1)] +
            [{"id": f"m{i}", "texto": f"Manual {i}", "puntos": 1, "seccion": "B", "manual": True} for i in range(1, n_manual + 1)])


def prompt_de(lote):  # lo mismo que hace prompts.evaluacion con las filas de la rúbrica
    return "\n".join(f'{r["id"]} | {r["texto"]}' for r in lote)


class IAContada:
    """Cuenta las peticiones y cuántas van a la vez; puede olvidar algún criterio."""
    def __init__(self, olvida=()):
        self.peticiones, self.activas, self.maximo, self.olvida = [], 0, 0, set(olvida)
        self.cerrojo = threading.Lock()

    def evaluar(self, prompt):
        ids = [l.split(" | ")[0] for l in prompt.splitlines()]
        with self.cerrojo:
            self.peticiones.append(ids)
            self.activas += 1
            self.maximo = max(self.maximo, self.activas)
        time.sleep(0.15)
        with self.cerrojo:
            self.activas -= 1
        return {"criterios": [criterio(i) for i in ids if i not in self.olvida], "fortalezas": "Bien.", "mejorar": "Más."}


def test_reparte_en_lotes_que_se_piden_a_la_vez_y_no_pide_los_manuales():
    ia = IAContada()
    r = valoracion.evaluar(ia, rubrica(), prompt_de)
    assert sorted(len(p) for p in ia.peticiones) == [6, 8, 8]      # 22 criterios en 3 lotes
    assert ia.maximo == 3                                            # a la vez, no uno detrás de otro
    assert len(r["criterios"]) == 22 and not any(c["id"].startswith("m") for c in r["criterios"])
    assert r["fortalezas"].startswith("Bien.")


def test_si_falta_un_criterio_se_pide_solo_ese():
    ia = IAContada(olvida={"c5"})
    original = ia.evaluar
    llamadas = {"n": 0}

    def evaluar(prompt):
        llamadas["n"] += 1
        if llamadas["n"] > 3:   # en la segunda ronda ya responde todo
            ia.olvida = set()
        return original(prompt)
    ia.evaluar = evaluar
    r = valoracion.evaluar(ia, rubrica(), prompt_de)
    assert len(r["criterios"]) == 22
    assert ia.peticiones[-1] == ["c5"]                               # la repetición es solo del que faltaba


def test_si_sigue_faltando_se_avisa_y_no_se_pone_un_no_injusto():
    with pytest.raises(ErrorIA, match="no ha llegado completa"):
        valoracion.evaluar(IAContada(olvida={"c5"}), rubrica(), prompt_de)


def test_si_la_ia_falla_en_un_lote_se_repite_y_se_recupera():
    ia = IAContada()
    original, estado = ia.evaluar, {"fallo": True}

    def evaluar(prompt):
        if estado["fallo"] and prompt.startswith("c9 "):
            estado["fallo"] = False
            raise ErrorIA("Galena está tardando demasiado.")
        return original(prompt)
    ia.evaluar = evaluar
    assert len(valoracion.evaluar(ia, rubrica(), prompt_de)["criterios"]) == 22
