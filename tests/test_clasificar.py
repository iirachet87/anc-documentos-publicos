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


def test_lista_de_incisos_en_el_medio_no_alcanza():
    relleno = "x " * 4000
    t = relleno + "fijar, concertar o manipular precios; repartir zonas, mercados o clientes " + relleno
    etiq, _ = cla.clasificar("Y", t)
    assert etiq == ""


def test_conclusion_y_articulado():
    t = ("denuncia por presunta concertacion de posturas. " + "x " * 5000 +
         " iv. conclusiones: se aconseja imponer una multa por infraccion a los arts. 1 y 2 inc. a) y d)"
         " de la ley 25.156. articulo 1.- imponese una multa de pesos diez millones.")
    d = cla.clasificar_doc("X S/ INFRACCION LEY 25.156", t, "2015-01-01")
    assert d["incisos_citados"] == "25.156 art.2 a; 25.156 art.2 d"
    assert "licitaciones" in d["conducta_resuelta"] and "precios_concertados" in d["conducta_resuelta"]
    assert d["resultado"] == "sancion"


def test_inciso_segun_ley_del_documento():
    t = "se denuncio la infraccion a los articulos 1 y 3 inc. d) de la ldc."
    d = cla.clasificar_doc("Z", t, "2023-05-01")
    assert d["incisos_citados"] == "27.442 art.3 d"
    assert "obstaculizar_acceso" in d["conducta_denunciada"]


def test_archivo():
    t = "denuncia. " + "x " * 4000 + " v. conclusion: corresponde ordenar el archivo de las actuaciones."
    assert cla.clasificar_doc("W", t, "2010-01-01")["resultado"] == "archivo"


def test_multa():
    f = ("conclusion: imponer a la firma molino x una multa de $ 150.000.000 (pesos ciento cincuenta millones);"
         " a la camara y una multa de $ 93.974.602 (pesos noventa y tres millones)")
    txt, total, _, _, notas, ley = cla.multas(f + " conforme el articulo 55 de la ley 27.442", "2022-01-01", "25.156")
    assert txt == "$ 150.000.000; $ 93.974.602" and total == 243974602 and notas == "" and ley == "27.442"


def test_multa_a_cada_uno_y_mencion_sin_verbo():
    f = ("antecedentes internacionales con multas por acuerdo. imponer a a, b y c una multa de pesos diez"
         " millones ($ 10.000.000.-) a cada uno")
    txt, total, _, _, notas, ley = cla.multas(f, "2016-01-01", "25.156")
    assert txt == "$ 10.000.000" and notas == "a cada uno" and ley == "25.156"


def test_multa_en_unidades_moviles_con_lista():
    f = ("articulo 7: imponer una sancion de multa de setenta y ocho mil (78.862 um) a la cooperativa;"
         " de ochenta y seis mil (86.215 um) a elvi s.r.l. articulo 8: hacer saber")
    _, _, um, total_um, _, ley = cla.multas(f, "2026-01-20", "27.442")
    assert um == "78.862 UM; 86.215 UM" and total_um == 165077 and ley == "27.442"


def test_numero_en_palabras_y_cifras_truncadas():
    assert cla.numero_en_palabras("noventa y tres millones, novecientos setenta y cuatro mil, seiscientos dos") == 93974602
    f = "imponer a los laboratorios una multa de pesos diez millones ($10.000.00 ) a cada uno"
    txt, _, _, _, notas, _ = cla.multas(f, "2016-01-01", "25.156")
    assert txt == "$ 10.000.000" and "monto tomado de las letras" in notas


def test_resultado_aceptar_explicaciones_es_archivo():
    t = "resuelve: articulo 1.- aceptar las explicaciones brindadas por la firma x. articulo 2.- vuelva a la comision para la prosecucion del tramite."
    assert cla.clasificar_doc("X", t, "1999-01-01")["resultado"] == "archivo"


def test_resultado_archivo_por_arts_54_y_55_es_prescripcion():
    t = "resuelve: articulo 1.- ordenase el archivo de las presentes actuaciones, conforme lo dispuesto en los articulos 54 y 55 de la ley n 25.156."
    assert cla.clasificar_doc("X", t, "2017-01-01")["resultado"] == "prescripcion"


def test_resultado_sancion_con_nombre_largo_entre_verbo_y_multa():
    t = ("resuelve: articulo 1.- imponer a la sociedad propietarios de panaderias de la provincia de santa fe "
         "la sancion de treinta millones de pesos ($ 30.000.000.-) de multa por haber restringido la competencia.")
    assert cla.clasificar_doc("X", t, "1983-01-01")["resultado"] == "sancion"


def test_resultado_multa_partida_por_ocr():
    t = "aconseja: 1) imponer ai circulo medico la mul ta de pesos treinta y ocho mil quinientos ($ 38.500)"
    assert cla.clasificar_doc("X", t, "1992-01-01")["resultado"] == "sancion"
