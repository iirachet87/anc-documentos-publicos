"""Pruebas del lector del listado del buscador con páginas guardadas del sitio oficial."""
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "scripts"))

import actualizar as a  # noqa: E402


def test_listado_conductas():
    filas = a.parsear_listado((AQUI / "fixture_cond_last.html").read_text(encoding="utf-8"), "conductas")
    assert len(filas) == 10
    assert filas[0]["id"] == "node17"
    assert filas[0]["fecha"] == "1981-12-18"
    assert filas[0]["pdf_url"].endswith("/cndcfiles/10.pdf")
    assert filas[0]["dictamen"] == "10" and filas[0]["resolucion"] == "703"


def test_paginacion():
    assert a.ultima_pagina((AQUI / "fixture_im_p0.html").read_text(encoding="utf-8")) == 1
    assert a.ultima_pagina((AQUI / "fixture_cond_last.html").read_text(encoding="utf-8")) == 154
