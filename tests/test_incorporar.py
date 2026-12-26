"""Pruebas de la carga desde entrada/, con un PDF inventado."""
import csv
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import actualizar  # noqa: E402
import incorporar  # noqa: E402


def pdf_inventado() -> bytes:
    texto = " ".join(["prueba"] * 80)
    lineas = [texto[i:i + 70] for i in range(0, len(texto), 70)]
    flujo = "BT /F1 10 Tf 40 750 Td 12 TL " + " ".join(f"({l}) Tj T*" for l in lineas) + " ET"
    objetos = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
               "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
               "/Resources << /Font << /F1 5 0 R >> >> >>",
               f"<< /Length {len(flujo)} >>\nstream\n{flujo}\nendstream",
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    salida, desplazamientos = "%PDF-1.4\n", []
    for n, o in enumerate(objetos, 1):
        desplazamientos.append(len(salida))
        salida += f"{n} 0 obj\n{o}\nendobj\n"
    inicio = len(salida)
    salida += f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n"
    salida += "".join(f"{d:010d} 00000 n \n" for d in desplazamientos)
    salida += f"trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R >>\nstartxref\n{inicio}\n%%EOF\n"
    return salida.encode("latin-1")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    (tmp_path / "entrada").mkdir()
    monkeypatch.setattr(actualizar, "INDICE", tmp_path / "datos" / "indice.csv")
    monkeypatch.setattr(actualizar, "TEXTO", tmp_path / "texto")
    return tmp_path


def cargar(repo, fila, nombre="node999999.pdf"):
    with (repo / "entrada" / "nuevos.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=incorporar.COLUMNAS)
        w.writeheader()
        w.writerow(fila)
    with zipfile.ZipFile(repo / "entrada" / "pdfs.zip", "w") as z:
        z.writestr(nombre, pdf_inventado())


FILA = {"id": "node999999", "tipo": "concentraciones", "caratula": "PRUEBA S.A. (CONC. 9999)",
        "dictamen": "1", "resolucion": "2", "fecha": "2026-01-05",
        "pdf_url": "https://cndc.produccion.gob.ar/prueba.pdf"}


@pytest.mark.skipif(not shutil.which("pdftotext"), reason="falta poppler-utils")
def test_carga_completa(repo):
    cargar(repo, FILA)
    assert incorporar.main(repo) == 0
    fila = actualizar.leer_indice()["node999999"]
    assert fila["metodo_texto"] == "pdftotext" and fila["expediente"] == "CONC 9999"
    assert (repo / "texto" / "concentraciones" / "node999999.txt").exists()
    assert not list((repo / "entrada").iterdir())


@pytest.mark.parametrize("cambio,nombre", [({"tipo": "../x"}, "node999999.pdf"), ({"id": "../x"}, "x.pdf"),
                                           ({"pdf_url": "https://ejemplo.com/a.pdf"}, "node999999.pdf"),
                                           ({}, "otro.pdf")])
def test_no_cambia_nada_si_algo_no_cierra(repo, cambio, nombre):
    cargar(repo, {**FILA, **cambio}, nombre)
    assert incorporar.main(repo) == 1
    assert not actualizar.INDICE.exists() and (repo / "entrada" / "nuevos.csv").exists()


def test_sin_nada_en_entrada(repo):
    assert incorporar.main(repo) == 0
