#!/usr/bin/env python3
"""Lee en el texto del documento la fecha del acto que decide y la compara con la del buscador oficial.

El buscador a veces trae otra: la de publicación, la del dictamen o un año o mes mal cargado. La columna `fecha`
conserva lo que dice el buscador; `fecha_acto` es la del encabezado digital de la resolución o disposición, y
`fecha_control` dice qué dio la comparación:
  coincide       las dos son iguales
  distinta       no coinciden: vale fecha_acto
  agregada       el buscador no trae fecha y se tomó la del acto
  revisar        no coinciden ni la fecha ni el número de resolución: hay que abrir el PDF y anotar la fecha en datos/fechas_revisadas.csv
  sin_comprobar  no se reconoció un acto con fecha en el texto (documentos en papel, anteriores a 2017, fallos)

Uso: python3 scripts/fecha_acto.py            completa las dos columnas en todo el índice e informa
     python3 scripts/fecha_acto.py --control  no cambia nada; falla si alguna fila no está al día
"""
from __future__ import annotations

import csv
import datetime
import re
import sys
from pathlib import Path

MESES = {m: i for i, m in enumerate(
    "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split(), 1)}
FECHA = re.compile(r"(?:Lunes|Martes|Mi.rcoles|Jueves|Viernes|S.bado|Domingo) (\d{1,2}) de ([A-Za-z]+) de (20\d\d)")
# resoluciones y disposiciones; los dictámenes son IF o RE y no deciden
ACTO = re.compile(r"\b(?:RESOL|RESFC|DISFC|DISPO|DI)-(20\d\d)-(\d+)-APN-[A-Z]+#[A-Z_]+")


def actos(texto: str) -> list[tuple[str, str, str]]:
    """(número del acto, sólo la cifra, fecha) de cada resolución o disposición con encabezado digital."""
    out = []
    for m in FECHA.finditer(texto):
        antes = texto[max(0, m.start() - 300):m.start()]
        hallados = list(ACTO.finditer(antes))
        if not hallados or not re.search(r"N[úu]mero", antes) or m[2].lower() not in MESES:
            continue
        a = hallados[-1]
        if a[1] != m[3]:   # el año del número y el de la fecha tienen que ser el mismo
            continue
        try:
            dato = (a[0], a[2], datetime.date(int(m[3]), MESES[m[2].lower()], int(m[1])).isoformat())
        except ValueError:
            continue
        if dato not in out:
            out.append(dato)
    return out


def estado(fila: dict, acto: str) -> str:
    return "sin_comprobar" if not acto else "agregada" if not fila.get("fecha") else \
        "coincide" if acto == fila["fecha"] else "distinta"


def comparar(fila: dict, texto: str) -> tuple[str, str]:
    """(fecha_acto, fecha_control). Con varios actos: el del número del índice; si no, el de la misma fecha; si no, el primero."""
    hallados = actos(texto)
    if not hallados:
        return "", "sin_comprobar"
    num = (fila.get("resolucion") or "").strip().lstrip("0")
    elegido = (next((a for a in hallados if num and a[1].lstrip("0") == num), None)
               or next((a for a in hallados if a[2] == fila.get("fecha")), None) or hallados[0])
    # los números de 5 cifras o más son del sistema de expedientes, no de la resolución: no sirven para comparar
    otro_numero = num.isdigit() and len(num) < 5 and num not in [a[1].lstrip("0") for a in hallados]
    if otro_numero and elegido[2] != fila.get("fecha"):
        return "", "revisar"
    return elegido[2], estado(fila, elegido[2])


def revisadas(ruta: Path) -> dict[str, str]:
    """Fechas miradas a mano en el PDF (datos/fechas_revisadas.csv): valen sobre lo que lee el programa."""
    if not ruta.exists():
        return {}
    with ruta.open(encoding="utf-8", newline="") as f:
        return {r["id"]: r["fecha_acto"] for r in csv.DictReader(f)}


def completar(indice: dict[str, dict], carpeta: Path) -> dict[str, tuple[str, str]]:
    res = {}
    for i, f in indice.items():
        ruta = carpeta / f["tipo"] / f"{i}.txt"
        res[i] = comparar(f, ruta.read_text(encoding="utf-8", errors="ignore")) if ruta.exists() else ("", "sin_comprobar")
    for i, acto in revisadas(carpeta.parent / "datos" / "fechas_revisadas.csv").items():
        if i in indice:
            res[i] = (acto, estado(indice[i], acto))
    for i, f in indice.items():   # la copia de un PDF idéntico usa el texto del original
        m = re.fullmatch(r"duplicado_de:(.+)", f.get("metodo_texto") or "")
        orig = indice.get(m[1]) if m else None
        # si es de otro expediente, el enlace está mal y la fecha es de otro caso (CONC 1985 enlaza el PDF de la 1983)
        if orig and res[m[1]][0] and f.get("expediente") == orig.get("expediente"):
            res[i] = (res[m[1]][0], estado(f, res[m[1]][0]))
    return res


def main() -> int:
    sys.path.insert(0, str(Path(__file__).parent))
    import actualizar
    indice = actualizar.leer_indice()
    res = completar(indice, actualizar.TEXTO)
    if "--control" in sys.argv:
        mal = [i for i, r in res.items() if (indice[i].get("fecha_acto", ""), indice[i].get("fecha_control", "")) != r]
        print(f"Fechas sin controlar o desactualizadas: {len(mal)}", *mal[:20], sep="\n- " if mal else " ")
        return 1 if mal else 0
    for i, (f, c) in res.items():
        indice[i].update({"fecha_acto": f, "fecha_control": c})
    actualizar.escribir_indice(indice)
    for c in ("coincide", "distinta", "agregada", "revisar", "sin_comprobar"):
        print(f"{c}: {sum(r[1] == c for r in res.values())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
