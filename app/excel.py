"""Resultados en Excel, al estilo de la grilla de evaluación del profesorado.

Una hoja «Resumen» con todas las entregas y una hoja por entrega con la rúbrica:
cada criterio con «Sí»/«No», sus puntos y la nota por bloques. Los puntos y la nota
son fórmulas: si la profesora cambia un «Sí» por un «No» en el Excel, se recalculan.
"""
import io
import re
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

VERDE, VERDE_CLARO, AMBAR_CLARO, GRIS = "0B4D3E", "DCF0E7", "FBEBD2", "EEF3F1"
FINO = Side(style="thin", color="CCDBD5")
BORDE = Border(left=FINO, right=FINO, top=FINO, bottom=FINO)
ESTADOS = {"en_curso": "Sin entregar", "entregada": "Entregada", "revisada": "Revisada"}


def _fecha(d: datetime | None) -> str:
    return d.strftime("%d/%m/%Y %H:%M") if d else ""


def _decision(sesion, r: dict) -> str:
    """«Sí», «No» o «» (pendiente): la de la profesora si ya la ha puesto; si no, la de Galena."""
    if sesion.evaluacion_profe:
        return "Sí" if float(sesion.evaluacion_profe["puntos"].get(r["id"], 0)) > 0 else "No"
    c = next((c for c in (sesion.propuesta_ia or {}).get("criterios", []) if c["id"] == r["id"]), None)
    if not c or c.get("nivel") == "pendiente":
        return ""
    return "Sí" if float(c.get("puntos", 0)) > 0 else "No"


def _galena(sesion, r: dict) -> tuple[str, str]:
    c = next((c for c in (sesion.propuesta_ia or {}).get("criterios", []) if c["id"] == r["id"]), None)
    if not c:
        return "", ""
    if c.get("nivel") == "pendiente":
        return "La valora la profesora", ""
    si = float(c.get("puntos", 0)) > 0
    return ("Sí" if si else "No"), ("" if si else c.get("mejora", ""))


def _bloques(rubrica: list[dict]) -> list[tuple[str, list[dict]]]:
    orden: dict[str, list[dict]] = {}
    for r in rubrica:
        orden.setdefault(r.get("seccion") or "Criterios", []).append(r)
    return list(orden.items())


def _nombre_hoja(texto: str, usados: set) -> str:
    base = re.sub(r"[\[\]:*?/\\]", "", texto)[:28] or "Entrega"
    nombre, n = base, 2
    while nombre.lower() in usados:
        nombre = f"{base[:25]} ({n})"
        n += 1
    usados.add(nombre.lower())
    return nombre


def _imprimir_a_lo_ancho(ws, horizontal: bool) -> None:
    """Al imprimir, cada hoja cabe a lo ancho de un A4."""
    ws.page_setup.orientation = "landscape" if horizontal else "portrait"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0


def _hoja_entrega(wb: Workbook, sesion, nombre: str) -> dict:
    """Una hoja por entrega. Devuelve las celdas de los subtotales y del total para el resumen."""
    ws = wb.create_sheet(nombre)
    for col, ancho in zip("ABCDEFG", (3, 12, 70, 10, 13, 13, 60)):
        ws.column_dimensions[col].width = ancho
    ws["B2"] = sesion.caso_titulo.upper()
    ws["B2"].font = Font(bold=True, size=16, color=VERDE)
    ws["B4"], ws["C4"] = "Alumno/a:", sesion.alumno.alias
    ws["B5"], ws["C5"] = "Grupo:", sesion.alumno.grupo.nombre
    ws["B6"], ws["C6"] = "Entregada:", _fecha(sesion.fin)
    ws["B7"] = "Puntuación:"
    for c in ("B4", "B5", "B6", "B7"):
        ws[c].font = Font(bold=True)
    ws["E4"] = "Sí/No: la nota de la profesora si ya la ha revisado; si no, la propuesta de Galena."
    ws["E4"].font = Font(italic=True, size=9, color="4A625B")

    valida = DataValidation(type="list", formula1='"Sí,No"', allow_blank=True)
    ws.add_data_validation(valida)
    fila, subtotales, maximos = 9, {}, {}
    for seccion, criterios in _bloques(sesion.rubrica):
        cabecera = fila
        ws.cell(fila, 2, "Sí/No"); ws.cell(fila, 3, seccion); ws.cell(fila, 4, "Puntos")
        ws.cell(fila, 5, "Galena"); ws.cell(fila, 6, "Profesora"); ws.cell(fila, 7, "Cómo mejorarlo (Galena)")
        for col in range(2, 8):
            celda = ws.cell(fila, col)
            celda.font = Font(bold=True, color="FFFFFF")
            celda.fill = PatternFill("solid", fgColor=VERDE)
            celda.alignment = Alignment(vertical="center", wrap_text=True)
            celda.border = BORDE
        fila += 1
        primera = fila
        for r in criterios:
            maximo = float(r["puntos"])
            galena, mejora = _galena(sesion, r)
            profe = ""
            if sesion.evaluacion_profe:
                profe = "Sí" if float(sesion.evaluacion_profe["puntos"].get(r["id"], 0)) > 0 else "No"
            ws.cell(fila, 2, _decision(sesion, r))
            ws.cell(fila, 3, r["texto"] + ("  (la valora la profesora)" if r.get("manual") else ""))
            ws.cell(fila, 4, f'=IF(B{fila}="Sí",{maximo},0)')
            ws.cell(fila, 5, galena)
            ws.cell(fila, 6, profe)
            ws.cell(fila, 7, mejora)
            valida.add(f"B{fila}")
            for col in range(2, 8):
                celda = ws.cell(fila, col)
                celda.border = BORDE
                celda.alignment = Alignment(vertical="top", wrap_text=True, horizontal="center" if col in (2, 4, 5, 6) else None)
            ws.cell(fila, 2).fill = PatternFill("solid", fgColor=AMBAR_CLARO)
            ws.cell(fila, 4).number_format = "0.00"
            fila += 1
        ultima = fila - 1
        ws.cell(fila, 3, "Subtotal del bloque").font = Font(bold=True)
        ws.cell(fila, 3).alignment = Alignment(horizontal="right")
        ws.cell(fila, 4, f"=SUM(D{primera}:D{ultima})").font = Font(bold=True)
        ws.cell(fila, 4).number_format = "0.00"
        ws.cell(fila, 5, f"de {sum(float(r['puntos']) for r in criterios):.2f}".replace(".", ","))
        for col in range(3, 6):
            ws.cell(fila, col).fill = PatternFill("solid", fgColor=VERDE_CLARO)
        subtotales[seccion] = f"'{nombre}'!D{fila}"
        maximos[seccion] = sum(float(r["puntos"]) for r in criterios)
        fila += 2
        ws.row_dimensions[cabecera].height = 30
    total_max = sum(float(r["puntos"]) for r in sesion.rubrica)
    celdas = ",".join(s.split("!")[1] for s in subtotales.values())
    ws["C7"] = f"=SUM({celdas})"
    ws["C7"].number_format = "0.00"
    ws["C7"].font = Font(bold=True, size=14, color=VERDE)
    ws["C7"].alignment = Alignment(horizontal="left")
    ws["D7"] = f"de {total_max:.2f}".replace(".", ",")
    if sesion.evaluacion_profe and sesion.evaluacion_profe.get("comentario"):
        ws.cell(fila, 2, "Comentario de la profesora:").font = Font(bold=True)
        ws.cell(fila + 1, 2, sesion.evaluacion_profe["comentario"])
        ws.merge_cells(start_row=fila + 1, start_column=2, end_row=fila + 1, end_column=7)
        ws.cell(fila + 1, 2).alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[fila + 1].height = 45
    ws.freeze_panes = "A9"
    ws.sheet_view.showGridLines = False
    _imprimir_a_lo_ancho(ws, horizontal=True)
    return {"subtotales": subtotales, "maximos": maximos, "total": f"'{nombre}'!C7", "maximo": total_max}


def libro(sesiones: list) -> bytes:
    """El Excel con el resumen y una hoja por entrega."""
    wb = Workbook()
    res = wb.active
    res.title = "Resumen"
    usados = {"resumen"}
    hojas = [(s, _hoja_entrega(wb, s, _nombre_hoja(f"{s.alumno.alias} - {s.caso_titulo}", usados))) for s in sesiones]

    bloques: list[str] = []
    for _, h in hojas:
        for b in h["subtotales"]:
            if b not in bloques:
                bloques.append(b)
    cabecera = ["Alumno/a", "Grupo", "Actividad", "Estado", "Entregada", "Nota de"] + bloques + ["Total", "Sobre", "Nota sobre 10"]
    res["A1"] = "Galena · Resultados"
    res["A1"].font = Font(bold=True, size=16, color=VERDE)
    res["A2"] = f"Descargado el {datetime.now():%d/%m/%Y %H:%M}. Cada nota enlaza con la hoja de su entrega."
    res["A2"].font = Font(italic=True, size=9, color="4A625B")
    for col, texto in enumerate(cabecera, 1):
        c = res.cell(4, col, texto)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor=VERDE)
        c.alignment = Alignment(wrap_text=True, vertical="center")
        c.border = BORDE
    res.row_dimensions[4].height = 45
    for fila, (s, h) in enumerate(hojas, 5):
        valores = [s.alumno.alias, s.alumno.grupo.nombre, s.caso_titulo, ESTADOS.get(s.estado, s.estado), _fecha(s.fin),
                   "Profesora" if s.evaluacion_profe else "Galena (propuesta)"]
        valores += [f"={h['subtotales'][b]}" if b in h["subtotales"] else "" for b in bloques]
        valores += [f"={h['total']}", h["maximo"], f"=IF({get_column_letter(len(cabecera) - 1)}{fila}>0,"
                                                   f"{get_column_letter(len(cabecera) - 2)}{fila}*10/"
                                                   f"{get_column_letter(len(cabecera) - 1)}{fila},0)"]
        for col, v in enumerate(valores, 1):
            c = res.cell(fila, col, v)
            c.border = BORDE
            if col > 6:
                c.number_format = "0.00"
        res.cell(fila, 1).hyperlink = f"#'{h['total'].split('!')[0].strip(chr(39))}'!A1"
        res.cell(fila, 1).font = Font(color=VERDE, underline="single")
    for col, ancho in enumerate([18, 16, 34, 12, 16, 18] + [14] * len(bloques) + [9, 8, 10], 1):
        res.column_dimensions[get_column_letter(col)].width = ancho
    res.freeze_panes = "B5"
    _imprimir_a_lo_ancho(res, horizontal=True)
    if not hojas:
        res["A5"] = "No hay entregas con esos filtros."
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
