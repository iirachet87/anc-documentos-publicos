import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("act", Path(__file__).parents[1] / "scripts" / "actualizar.py")
act = importlib.util.module_from_spec(spec)
spec.loader.exec_module(act)
spec2 = importlib.util.spec_from_file_location("imp", Path(__file__).parents[1] / "scripts" / "importar_navegador.py")


def test_duplicado_por_sha1(tmp_path, monkeypatch):
    monkeypatch.setattr(act, "TEXTO", tmp_path)
    a = {"id": "n1", "tipo": "conductas", "caratula": "A", "dictamen": "", "resolucion": "", "fecha": "", "pdf_url": "u1"}
    b = dict(a, id="n2", pdf_url="u2")
    idx = {"n1": a, "n2": b}
    act._guardar_texto(idx, a, "abc", "texto uno", 1, "pdftotext", 10)
    act._guardar_texto(idx, b, "abc", "texto uno", 1, "pdftotext", 10)
    assert a["metodo_texto"] == "pdftotext"
    assert b["metodo_texto"] == "duplicado_de:n1"
    assert not (tmp_path / "conductas" / "n2.txt").exists()


def test_expediente():
    import sys
    sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
    imp = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(imp)
    assert imp.expediente("(C. 1732) COOPERATIVA MINERA") == "COND 1732"
    assert imp.expediente("(CONC 1692) THE WALT DISNEY") == "CONC 1692"
    assert imp.expediente("INC. 5 C. 1698 - INCIDENTE") == "COND 1698"
    assert imp.expediente("(DP 153) FIPLASTO") == "DP 153"
    assert imp.expediente("R.P. Nº 4 – ORSNA") == "RP 4"
    assert imp.expediente("ETEX GROUP ... (OPI 213)") == "OPI 213"
