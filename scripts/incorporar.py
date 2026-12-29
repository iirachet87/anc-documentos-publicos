#!/usr/bin/env python3
"""Suma al índice los documentos nuevos que se suben a la carpeta entrada/.

entrada/ lleva:
  nuevos.csv   una fila por documento: id,tipo,caratula,dictamen,resolucion,fecha,pdf_url
  *.zip o *.pdf   los PDF, cada uno con el nombre <id>.pdf (en el zip, en cualquier carpeta)

Sólo documentos ya publicados por la autoridad: este repositorio es público.
Si algo no cierra (falta un PDF, sobra uno, una fila mal armada) no se cambia nada y la corrida falla.
Uso: python3 scripts/incorporar.py
"""
from __future__ import annotations

import csv
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).parent))
import actualizar  # noqa: E402
from importar_navegador import expediente  # noqa: E402

TIPOS = {"concentraciones", "conductas", "opi", "investigaciones_de_mercado", "diligencias_preliminares",
         "opiniones_art28", "fallos", "boletines_jurisprudencia", "otros"}
COLUMNAS = ["id", "tipo", "caratula", "dictamen", "resolucion", "fecha", "pdf_url"]


def leer_pdfs(entrada: Path) -> dict[str, bytes]:
    pdfs: dict[str, bytes] = {}

    def sumar(nombre: str, datos: bytes) -> None:
        ident = PurePosixPath(nombre).stem
        if ident in pdfs:
            raise ValueError(f"PDF repetido: {ident}")
        if not datos.startswith(b"%PDF"):
            raise ValueError(f"{nombre} no es un PDF (¿se bajó una página de error?)")
        pdfs[ident] = datos

    for f in sorted(entrada.iterdir()):
        if f.suffix.lower() == ".pdf":
            sumar(f.name, f.read_bytes())
        elif f.suffix.lower() == ".zip":
            with zipfile.ZipFile(f) as z:
                for n in z.namelist():
                    if n.lower().endswith(".pdf") and not n.startswith("__MACOSX"):
                        sumar(n, z.read(n))
    return pdfs


def validar(filas: list[dict], pdfs: dict[str, bytes], indice: dict[str, dict]) -> list[str]:
    errores, vistos = [], set()
    for i, f in enumerate(filas, 2):
        falta = [c for c in ("id", "tipo", "caratula", "fecha", "pdf_url") if not f.get(c)]
        if falta:
            errores.append(f"fila {i}: faltan {', '.join(falta)}")
            continue
        if not re.fullmatch(r"[\w\-]+", f["id"]):
            errores.append(f"fila {i}: id inválido {f['id']!r}")
        if f["tipo"] not in TIPOS:
            errores.append(f"fila {i}: tipo desconocido {f['tipo']!r}")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", f["fecha"]):
            errores.append(f"fila {i}: la fecha va como AAAA-MM-DD")
        if not re.match(r"https://([\w\-]+\.)*(gob|gov)\.ar/", f["pdf_url"]):
            errores.append(f"fila {i}: pdf_url tiene que ser de un sitio oficial .gob.ar")
        if f["id"] in vistos:
            errores.append(f"fila {i}: id repetido {f['id']}")
        vistos.add(f["id"])
        previa = indice.get(f["id"])
        if previa and previa.get("pdf_url") == f["pdf_url"]:
            errores.append(f"fila {i}: {f['id']} ya está en el índice con ese mismo PDF")
    ids = {f.get("id") for f in filas}
    errores += [f"falta el PDF de {i}" for i in sorted(ids - set(pdfs)) if i]
    errores += [f"PDF sin fila en nuevos.csv: {i}" for i in sorted(set(pdfs) - ids)]
    return errores


def main(raiz: Path = actualizar.RAIZ) -> int:
    entrada = raiz / "entrada"
    hay = [f for f in entrada.iterdir() if f.suffix.lower() in (".pdf", ".zip", ".csv")] if entrada.exists() else []
    if not hay:
        print("No hay nada en entrada/.")
        return 0
    if not (entrada / "nuevos.csv").exists():
        print("Falta entrada/nuevos.csv: no se cambió nada.")
        return 1
    with (entrada / "nuevos.csv").open(encoding="utf-8-sig", newline="") as f:
        filas = [{k.strip(): (v or "").strip() for k, v in r.items() if k} for r in csv.DictReader(f)]
    indice = actualizar.leer_indice()
    pdfs = leer_pdfs(entrada)
    errores = validar(filas, pdfs, indice)
    if errores or not filas:
        print("No se cambió nada:\n- " + "\n- ".join(errores or ["nuevos.csv está vacío"]))
        return 1
    for f in filas:
        fila = indice.get(f["id"], {})
        fila.update({c: f.get(c, "") for c in COLUMNAS})
        fila.update({"pdf_bytes": len(pdfs[f["id"]]), "metodo_texto": "", "palabras": "",
                     "expediente": fila.get("expediente") or expediente(f["caratula"]),
                     "fuentes": fila.get("fuentes") or "cndc_buscador"})
        indice[f["id"]] = fila
    with tempfile.TemporaryDirectory() as d:
        for f in filas:
            destino = Path(d) / f["tipo"] / f"{f['id']}.pdf"
            destino.parent.mkdir(exist_ok=True)
            destino.write_bytes(pdfs[f["id"]])
        hechos = actualizar.textos_locales(indice, Path(d))
    if hechos != len(filas):
        print(f"Sólo se extrajo el texto de {hechos} de {len(filas)}: no se borra entrada/.")
        return 1
    for f in hay:
        f.unlink()
    print(f"Incorporados {hechos} documentos: " + ", ".join(f["id"] for f in filas))
    for f in filas:
        r = indice[f["id"]]
        print({"coincide": f"Fecha comprobada en {f['id']}: {r['fecha']}",
               "distinta": f"FECHA DISTINTA en {f['id']}: el buscador dice {r['fecha']} y el acto es del {r['fecha_acto']}",
               }.get(r.get("fecha_control"), f"FECHA SIN COMPROBAR en {f['id']}: abrir el PDF y mirarla"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
