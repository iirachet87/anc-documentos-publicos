"""La fecha del buscador se compara con la del acto."""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import actualizar  # noqa: E402
from fecha_acto import comparar, completar  # noqa: E402

ACTO = "Número: RESFC-2026-42-APN-TDC#ANC\n\nCIUDAD DE BUENOS AIRES\nJueves 2 de Julio de 2026\n"
DICTAMEN = "Número: IF-2026-100-APN-SCE#ANC\n\nCIUDAD DE BUENOS AIRES\nLunes 1 de Junio de 2026\n"


def test_comparar():
    f = {"resolucion": "42", "fecha": "2026-07-07"}
    assert comparar(f, ACTO) == ("2026-07-02", "distinta")
    assert comparar({**f, "fecha": "2026-07-02"}, ACTO) == ("2026-07-02", "coincide")
    # el dictamen no decide, aunque esté primero
    assert comparar({**f, "fecha": "2026-06-01"}, DICTAMEN + "x" * 400 + ACTO) == ("2026-07-02", "distinta")
    assert comparar(f, DICTAMEN) == ("", "sin_comprobar")
    assert comparar(f, "Buenos Aires, 12 de abril de 1998") == ("", "sin_comprobar")


def test_sin_fecha_oficial_y_otro_numero():
    assert comparar({"resolucion": "", "fecha": ""}, ACTO) == ("2026-07-02", "agregada")
    assert comparar({"resolucion": "116", "fecha": "2013-10-29"}, ACTO) == ("", "revisar")
    assert comparar({"resolucion": "109069839", "fecha": "2026-06-20"}, ACTO) == ("2026-07-02", "distinta")


def test_copia_con_enlace_a_otro_caso(tmp_path):
    (tmp_path / "opi").mkdir()
    (tmp_path / "opi" / "a.txt").write_text(ACTO, encoding="utf-8")
    base = {"tipo": "opi", "resolucion": "42", "fecha": "2026-07-02", "metodo_texto": "pdftotext", "expediente": "OPI 1"}
    copia = {**base, "metodo_texto": "duplicado_de:a", "fecha": "2026-07-07"}
    r = completar({"a": base, "b": copia, "c": {**copia, "expediente": "OPI 2"}}, tmp_path)
    assert r["b"] == ("2026-07-02", "distinta") and r["c"] == ("", "sin_comprobar")


def test_varios_actos_vale_el_del_indice():
    otro = ACTO.replace("-42-", "-50-").replace("2 de Julio", "9 de Julio")
    assert comparar({"resolucion": "050", "fecha": "2026-07-02"}, ACTO + "x" * 400 + otro)[0] == "2026-07-09"


def test_cita_de_otra_resolucion_no_cuenta():
    # el número citado es de otro año que la fecha: no es el encabezado de ese acto
    assert comparar({"resolucion": "1", "fecha": "2026-07-02"},
                    "Número: ver RESOL-2019-1-APN-SCI#MPYT\nJueves 2 de Julio de 2026")[1] == "sin_comprobar"


def test_el_indice_publicado_esta_controlado():
    indice = actualizar.leer_indice()
    assert completar(indice, actualizar.TEXTO) == {i: (f["fecha_acto"], f["fecha_control"]) for i, f in indice.items()}
