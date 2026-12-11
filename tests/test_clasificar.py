import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("cla", Path(__file__).parents[1] / "scripts" / "clasificar_conductas.py")
cla = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cla)


def test_cartel_licitacion():
    t = "la denuncia refiere a la concertacion de posturas en las licitaciones de hospitales publicos"
    etiq, amb = cla.clasificar("OFICINA ANTICORRUPCION S/ SOLICITUD", t)
    assert "licitaciones" in etiq and amb == "horizontal"


def test_abuso_negativa():
    t = "denuncio abuso de posicion dominante por la negativa injustificada de venta del insumo"
    etiq, amb = cla.clasificar("X S/ INFRACCION", t)
    assert "negativa_venta" in etiq and "unilateral" in amb


def test_colegio_denunciante_sin_aranceles_no_es_entidad():
    t = "denuncia del colegio de farmaceuticos de la provincia contra la firma farmacity"
    etiq, _ = cla.clasificar("COLEGIO DE FARMACEUTICOS C/ FARMACITY", t)
    assert "entidad_profesional" not in etiq


def test_abuso_generico_residual():
    etiq, amb = cla.clasificar("X", "presunto abuso de su posicion dominante en el mercado de electricidad")
    assert etiq == "abuso_otro" and amb == "unilateral"


def test_lista_de_incisos_lejos_del_comienzo_no_alcanza():
    relleno = "x " * 4000
    t = relleno + "fijar, concertar o manipular precios; repartir zonas, mercados o clientes"
    etiq, _ = cla.clasificar("Y", t)
    assert etiq == ""
