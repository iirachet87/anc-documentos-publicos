"""Clasificación semiautomática de conductas por tipo.

Agrega a datos/indice.csv estas columnas para los documentos de conductas y
diligencias preliminares:

- conducta_denunciada: etiquetas de la carátula y del comienzo del documento,
  donde se describe la denuncia.
- conducta_resuelta: etiquetas de la parte final (conclusión, "por ello",
  parte resolutiva), donde se dice qué se imputa, se sanciona o se descarta.
- incisos_citados: artículos e incisos de fondo citados, con su ley
  (ej. "25.156 art.2 a; 25.156 art.2 d"), que se traducen a etiquetas con la
  tabla INCISOS, verificada contra el texto de cada ley.
- resultado: sancion, compromiso, archivo, imputacion, cautelar (incluye órdenes
  de cese), prescripcion o procesal (planteos, recursos, nulidades, remisión de
  actuaciones), según la parte final; si el documento no tiene conclusión ni
  articulado reconocibles, según sus últimos 3.000 caracteres.
- multa_montos, multa_total (pesos), multa_montos_um, multa_total_um (unidades
  móviles, Ley 27.442) y multa_notas: montos de multa de la parte decisoria,
  en pesos nominales de la fecha del documento (sin actualizar), con notas
  cuando la multa es "a cada uno", "por día", está en unidades móviles o es de
  antes de 1992 (otra moneda). multa_ley: ley con que se aplicó, la que cita
  el artículo de la sanción o, si no cita ninguna, la del expediente.
- tipo_conducta: unión de denunciada y resuelta (compatibilidad con la búsqueda).
- ambito_conducta: "horizontal", "unilateral" o ambos.

Es una clasificación por reglas de texto, no una calificación jurídica. En la
parte final, una etiqueta o un inciso citado no dice por sí solo si la conducta
se probó: hay que leerlo junto con el resultado.

Uso: python scripts/clasificar_conductas.py [--muestra N]
"""
import csv
import os
import random
import re
import sys
import unicodedata

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDICE = os.path.join(RAIZ, "datos", "indice.csv")
TEXTO = os.path.join(RAIZ, "texto")
TIPOS_DOC = {"conductas", "diligencias_preliminares"}
INICIO = 6000          # caracteres del comienzo con peso alto
MIN_RESTO = 3          # apariciones mínimas fuera del comienzo

# etiqueta -> (ámbito, patrones). Los patrones se aplican sobre texto en
# minúsculas y sin tildes.
REGLAS = {
    "precios_concertados": ("horizontal", [
        r"(concert|acord|acuerd|fij|uniform|homogene|coordin|pact)\w*\s+(de\s+|los\s+|las\s+|en\s+los\s+){0,2}(precios|tarifas|valores de venta)",
        r"\bcartel(izacion)?\b", r"cartelizad",
        r"aumentos? (de precios )?(simultaneo|coordinado|concertado|uniforme)",
        r"precios? (concertad|uniforme|identico)",
    ]),
    "reparto_mercado": ("horizontal", [
        r"repart\w*\s+(de\s+)?(los\s+|las\s+|el\s+)?(zonas|mercados?|clientes|cuotas|territorio)",
        r"asignacion\w*\s+de\s+(zonas|clientes|cuotas|mercados)",
        r"distribu\w+ (de )?(zonas|clientes) entre (si|competidores)",
    ]),
    "licitaciones": ("horizontal", [
        r"concert\w*\s+(de\s+|las\s+|sus\s+){0,2}(posturas|ofertas|cotizaciones)",
        r"colusi\w*\s+(en|de)\s+(las\s+|la\s+)?(licitacion|compras? publica|contratacion)",
        r"(licitacion|compulsa|concurso de precios)\w*\s+(\w+\s+){0,6}(concert|colusi|acuerd|cartel)",
        r"ofertas? (de )?(resguardo|cobertura|complacencia)",
        r"posturas? (concertad|coordinad)",
        r"licitacion\w*.{0,80}(concert|colusi|acuerd|cartel|conjunta|coordin)",
        r"(concert|colusi|acuerd|cartel|conjunta|coordin)\w*.{0,80}licitacion",
    ]),
    "intercambio_informacion": ("horizontal", [
        r"intercambi\w*\s+(\w+\s+){0,2}informacion",
    ]),
    "limitacion_oferta": ("horizontal", [
        r"limit\w*\s+(la\s+)?(produccion|oferta|abastecimiento|distribucion|capacidad)",
        r"\bboicot", r"restring\w*\s+(la\s+)?(produccion|oferta)",
    ]),
    "entidad_profesional": ("horizontal", [
        r"(aranceles?|honorarios?) (minimos?|eticos?|obligatorios?)",
        r"nomenclador",
        r"exclusividad\w*\s+(\w+\s+){0,3}(prestador|profesional|matriculad|afiliad|asociad)",
        r"(colegio|circulo|consejo|asociacion|federacion)\w*\s+(\w+\s+){0,4}(medic|odontolog|bioquim|farmac|kinesi|veterinar|psicolog|anestesi|profesional|escriban|abogad|martiller)",
    ]),
    "negativa_venta": ("unilateral", [
        r"negativ\w*\s+(\w+\s+){0,2}(a\s+|de\s+)?(vender|venta|contratar|proveer|provision|suministr|abastec|acceso|prestar|atender|satisfacer)",
        r"neg(o|ar|aron|arse|aba|ado)\w*\s+(\w+\s+){0,2}a\s+(vender|proveer|contratar|suministrar|abastecer|prestar|satisfacer)",
        r"(corte|cese|suspension|interrupcion)\s+(\w+\s+){0,2}(suministro|provision|abastecimiento|servicio)",
        r"facilidad(es)? esencial", r"essential facilit",
    ]),
    "discriminacion": ("unilateral", [
        r"(precios?|condiciones|tarifas|trato)\s+(\w+\s+)?discriminatori",
        r"discriminacion\s+(de|en)\s+(los\s+)?(precios|tarifas|condiciones)",
    ]),
    "exclusividad": ("unilateral", [
        r"(clausulas?|contratos?|acuerdos?|pactos?|sistema)\s+(\w+\s+){0,2}exclusividad",
        r"distribuidor\w*\s+exclusiv", r"venta\w*\s+exclusiv", r"exclusividad\w* (de|en la) (venta|compra|comercializacion|distribucion)",
        r"no (utilizar|adquirir|comercializar|vender) (productos|bienes|servicios) de (terceros|la competencia|competidores)",
    ]),
    "ventas_atadas": ("unilateral", [
        r"ventas? (atada|condicionada|vinculada)", r"\batadura\b", r"\btying\b",
        r"subordin\w*\s+(la\s+|el\s+)?(venta|provision|prestacion|contratacion)\w*\s+(\w+\s+){0,6}(adquisicion|compra|contratacion)",
    ]),
    "precios_predatorios": ("unilateral", [
        r"predat", r"\bdumping\b", r"(debajo|por debajo) (de|del) (su )?costo", r"venta\w* (a perdida|bajo costo)",
    ]),
    "precios_excesivos": ("unilateral", [
        r"precios? (excesiv|abusiv|inequitativ|exorbitant)",
        r"(aumentos?|incrementos?) (abusiv|injustificad|desmedid)",
        r"tarifas? (excesiv|abusiv)",
    ]),
    "precio_reventa": ("unilateral", [
        r"precios?\s+(minimos?\s+)?de\s+reventa", r"precios? sugeridos?",
        r"(fij|impon)\w*\s+(\w+\s+){0,2}precios?\s+(de venta\s+)?al publico",
    ]),
    "condiciones_comerciales": ("unilateral", [
        r"(fij|impon)\w*\s+(\w+\s+){0,3}condiciones\s+de\s+(compra|venta|comercializacion)",
    ]),
    "obstaculizar_acceso": ("unilateral", [
        r"(impedir|dificultar|obstaculizar|obstruir)\w*\s+(\w+\s+){0,4}(entrada|ingreso|acceso|permanencia)",
        r"exclu\w+\s+(a\s+)?(los\s+|sus\s+)?competidores", r"barreras? artificial",
        r"estrechamiento de margen", r"margin squeeze",
    ]),
}
COMPILADAS = {k: (amb, [re.compile(p) for p in pats]) for k, (amb, pats) in REGLAS.items()}
# condiciones adicionales que deben aparecer en la carátula o el comienzo para
# aceptar la etiqueta (evita marcar, por ejemplo, a un colegio denunciante)
REQUIERE = {
    "entidad_profesional": re.compile(r"arancel|honorario|prestador|nomenclador|matricul|convenio|exclusividad|cartilla|obra social|aranceles"),
}
ABUSO = re.compile(r"abus\w*\s+(\w+\s+){0,2}posicion\s+dominante")
# etiquetas residuales: se usan sólo si no hubo una etiqueta específica del
# mismo ámbito, para que la conducta no quede sin clasificar
ACUERDO = re.compile(r"(acuerdos?|practicas?|conductas?)\s+(\w+\s+)?(colusori|concertad)|colusi|concertacion|accion(es)? concertada|acuerdos? entre competidores")


def normalizar(s):
    s = unicodedata.normalize("NFKD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", s)


def leer_texto(fila):
    ruta = os.path.join(TEXTO, fila["tipo"], fila["id"] + ".txt")
    if not os.path.exists(ruta):
        return ""
    with open(ruta, encoding="utf-8", errors="replace") as f:
        txt = f.read()
    # saltear la cabecera agregada por el repositorio (líneas con "#")
    lineas = txt.split("\n")
    i = 0
    while i < len(lineas) and lineas[i].startswith("#"):
        i += 1
    return "\n".join(lineas[i:])


# Incisos de fondo de cada ley -> etiqueta. Verificados el 11/12/2026 contra:
# Ley 27.442 y Ley 25.156 en InfoLeg (normas 310241 y 60016); Ley 22.262, art. 41,
# en la reproducción de la Revista del IBRAC (fuente secundaria).
INCISOS = {
    ("27.442", "2"): {"a": "precios_concertados", "b": "limitacion_oferta",
                      "c": "reparto_mercado", "d": "licitaciones"},
    ("27.442", "3"): {"a": "precios_concertados", "b": "condiciones_comerciales",
                      "c": "limitacion_oferta", "d": "obstaculizar_acceso",
                      "e": "limitacion_oferta", "f": "ventas_atadas", "g": "exclusividad",
                      "h": "discriminacion", "i": "negativa_venta", "j": "negativa_venta",
                      "k": "precios_predatorios", "l": "cargos_simultaneos"},
    ("25.156", "2"): {"a": "precios_concertados", "b": "limitacion_oferta",
                      "c": "reparto_mercado", "d": "licitaciones", "e": "limitacion_oferta",
                      "f": "obstaculizar_acceso", "g": "condiciones_comerciales",
                      "h": "limitacion_oferta", "i": "ventas_atadas", "j": "exclusividad",
                      "k": "discriminacion", "l": "negativa_venta", "ll": "negativa_venta",
                      "m": "precios_predatorios"},
    ("22.262", "41"): {"a": "precios_concertados", "b": "limitacion_oferta",
                       "c": "condiciones_comerciales", "d": "ventas_atadas",
                       "e": "reparto_mercado", "f": "obstaculizar_acceso",
                       "g": "negativa_venta", "h": "discriminacion", "i": "limitacion_oferta",
                       "j": "limitacion_oferta", "k": "intercambio_informacion"},
}
AMBITO_ETIQUETA = {k: amb for k, (amb, _) in REGLAS.items()}
AMBITO_ETIQUETA.update({"acuerdo_otro": "horizontal", "abuso_otro": "unilateral",
                        "cargos_simultaneos": "horizontal"})
# en la Ley 27.442 el art. 2 sólo abarca acuerdos entre competidores
AMBITO_ARTICULO = {("27.442", "2"): "horizontal"}

CITA = re.compile(
    r"art\w*\.?\s*(\d+)\s*[°ºo\*]?((?:\s*(?:,|y|e)\s*\d+\s*[°ºo\*]?)*)\s*,?\s*"
    r"inc\w*\.?\s*((?:(?:[a-m]|ll)\s*\)\s*(?:,|y|e|-|\s)*){1,14})(.{0,160})")
LETRA = re.compile(r"(ll|[a-m])\s*\)")
LEY = re.compile(r"(22\.?262|25\.?156|27\.?442)")
CONCLUSION = re.compile(r"\b(?:[ivx]+\s*[\.\-]\s*)?conclusi(?:on|ones)\b")
ARTICULADO = re.compile(r"art(?:iculo|\.)\s*\d+\s*[°ºo\*]?\s*[\.\-:]+\s*-?\s*[a-z].{0,1500}")
RESUELVE = re.compile(r"\b(resuelve|dispone|decide)\s*:")
RESULTADOS = [
    ("sancion", re.compile(r"(impon|aplic)\w*\s+(\w+\s+){0,5}mul\s?ta|sancion\w*\s+(con|de)\s+multa|mul\s?ta\s+de\s+(pesos|\$)|(impon|aplic)\w*\s+(\S+\s+){0,30}la\s+(sancion|pena)\s+de\s+(\S+\s+){0,12}multa")),
    ("compromiso", re.compile(r"(acept|aprob|homolog|subordin)\w*\s+(\w+\s+){0,5}compromiso|compromiso\s+(\w+\s+){0,4}(aceptad|aprobad|ofrecid)")),
    ("prescripcion", re.compile(r"(declar|hac)\w*\s+(\w+\s+){0,4}prescrip|extincion de la accion|prescripcion de la accion|archivo\s+(\S+\s+){0,10}(articulos|arts?\.?)\s*54\s*y\s*55\s+de\s+la\s+ley\s+(n\S{0,2}\s*)?25\.?156")),
    ("archivo", re.compile(r"(orden|dispon|dispong|correspond|proced|aconsej|recomend)\w*\s+(\w+\s+){0,3}archivo|archivo\s+de\s+(las|la|el|los|estas|estos)\b|archivar(se)?\s+(las|la|el|los|estas|estos|ias)\b|acept\w*\s+(\w+\s+){0,3}explicaciones|desestim\w*|cierre de la (presente )?instruccion|no hacer lugar a la denuncia")),
    ("imputacion", re.compile(r"\bimput(ar|ese|ase|acion)\w*|correr\s+(el\s+)?traslado|instru\w+\s+sumario|apertura\s+(del\s+)?sumario")),
    ("cautelar", re.compile(r"medida\s+(cautelar|preventiva)|(orden|dispon)\w*\s+(\w+\s+){0,4}(cese|abstenerse|abstencion)")),
    ("procesal", re.compile(r"(rechaz|desestim|hac\w*\s+lugar|no\s+hac\w*\s+lugar|conced|deneg)\w*\s+(\w+\s+){0,6}(planteo|nulidad|recusacion|incompetencia|reposicion|recurso|revision|excepcion|apelacion|suspension|vista|queja)|vuelva[n]?\s+a\s+la\s+comision|remit\w*\s+(las\s+)?(presentes\s+)?actuaciones|elev\w*\s+(las\s+)?actuaciones")),
]


MULTA_VERBO = re.compile(r"(impon|aplic|fij|sancion|graduar)\w*")
MONTO = re.compile(r"(?:\$|\(\s*[3s5]\s)\s?\(?\s*(\d{1,3}(?:[\.,\s]\d{3})+|\d{4,})(?:,\d{1,2})?")
UM_MONTO = re.compile(r"(\d{1,3}(?:[\.,]\d{3})+|\d+)\s*(?:unidades\s+moviles|u\.?\s?m\.?\b)")


UNIDADES = {"cero": 0, "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5,
            "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12,
            "trece": 13, "catorce": 14, "quince": 15, "dieciseis": 16, "diecisiete": 17,
            "dieciocho": 18, "diecinueve": 19, "veinte": 20, "veintiun": 21, "veintiuno": 21,
            "veintidos": 22, "veintitres": 23, "veinticuatro": 24, "veinticinco": 25,
            "veintiseis": 26, "veintisiete": 27, "veintiocho": 28, "veintinueve": 29,
            "treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70,
            "ochenta": 80, "noventa": 90, "cien": 100, "ciento": 100, "doscientos": 200,
            "trescientos": 300, "cuatrocientos": 400, "quinientos": 500, "seiscientos": 600,
            "setecientos": 700, "ochocientos": 800, "novecientos": 900}
PALABRAS_MONTO = re.compile(r"pesos\s+((?:(?:" + "|".join(sorted(UNIDADES, key=len, reverse=True))
                            + r"|millones|millon|mil|y|,)\b,?\s*){1,25})")


def numero_en_palabras(texto):
    """'ciento cincuenta millones' -> 150000000. None si no hay número."""
    total, actual, hallado = 0, 0, False
    for w in re.findall(r"[a-z]+", texto):
        if w in UNIDADES:
            actual += UNIDADES[w]; hallado = True
        elif w == "mil":
            actual = (actual or 1) * 1000; hallado = True
        elif w in ("millon", "millones"):
            total += (actual or 1) * 1_000_000; actual = 0; hallado = True
    if not hallado:
        return None
    # "mil" después de un grupo ya multiplicado: reagrupar
    return total + actual


SIGUIENTE_ART = re.compile(r"art(?:iculo|\.)\s*\d+\s*[°ºo\*]?\s*[\.\-:]")


def _fmt(v):
    return f"{v:,}".replace(",", ".")


def multas(final, fecha="", ley_doc=""):
    """Multas citadas en un fragmento: (montos en pesos, total en pesos, montos en UM,
    total en UM, notas, ley aplicada). Toma todos los montos que siguen a cada
    mención de "multa" hasta la mención siguiente o el artículo siguiente."""
    vistos, pesos, ums, notas, leyes = set(), [], [], set(), []
    pos = [m.start() for m in re.finditer(r"multa", final)]
    ultima_ok = None
    for k, ini in enumerate(pos):
        fin = min(ini + 1500, pos[k + 1] if k + 1 < len(pos) else len(final))
        sig = SIGUIENTE_ART.search(final, ini + 5, fin)
        if sig:
            fin = sig.start()
        antes = final[max(0, ini - 250):ini]
        ventana = final[ini:fin]
        # una enumeración ("a la firma x una multa de...; a la firma y una multa de...")
        # hereda el verbo de la primera mención
        encadenada = k > 0 and ultima_ok is not None and ini - ultima_ok < 400
        if not (MULTA_VERBO.search(antes) or encadenada):
            continue
        ultima_ok = ini
        hallados = list(MONTO.finditer(ventana))
        palabras = [numero_en_palabras(m.group(1)) for m in PALABRAS_MONTO.finditer(ventana)]
        palabras = [p for p in palabras if p]
        for n_h, h in enumerate(hallados):
            valor = int(re.sub(r"\D", "", h.group(1)))
            # si las cifras están truncadas (el monto en letras empieza con los mismos dígitos
            # y es mayor, como "$10.000.00" por diez millones), vale el monto en letras
            if n_h < len(palabras) and palabras[n_h] > valor and valor not in palabras \
                    and str(palabras[n_h]).startswith(str(valor)):
                valor = palabras[n_h]
                notas.add("monto tomado de las letras")
            clave = ("$", valor, re.sub(r"\W", "", (antes + ventana[:h.start()])[-60:]))
            if clave not in vistos:
                vistos.add(clave)
                pesos.append(valor)
        for h in UM_MONTO.finditer(ventana):
            valor = int(re.sub(r"\D", "", h.group(1)))
            clave = ("um", valor, re.sub(r"\W", "", (antes + ventana[:h.start()])[-60:]))
            if clave not in vistos:
                vistos.add(clave)
                ums.append(valor)
        if hallados or UM_MONTO.search(ventana):
            if re.search(r"a cada un|cada una de", ventana):
                notas.add("a cada uno")
            if re.search(r"por (cada )?dia", ventana):
                notas.add("por día")
            mley = LEY.search(final[ini:ini + 400])
            ley = _norm_ley(mley.group(1)) if mley else ley_doc
            if ley and ley not in leyes:
                leyes.append(ley)
    if pesos and fecha and fecha < "1992-01-01":
        notas.add("moneda anterior al peso de 1992")
    return ("; ".join("$ " + _fmt(v) for v in pesos), sum(pesos) if pesos else "",
            "; ".join(_fmt(v) + " UM" for v in ums), sum(ums) if ums else "",
            "; ".join(sorted(notas)), "; ".join(leyes))


def ley_del_documento(caratula, fecha):
    m = LEY.search(caratula)
    if m:
        return _norm_ley(m.group(1))
    if fecha:
        if fecha >= "2018-05-24":
            return "27.442"
        if fecha >= "1999-09-23":
            return "25.156"
        return "22.262"
    return ""


def _norm_ley(x):
    x = x.replace(".", "")
    return x[:2] + "." + x[2:]


def citas(texto, ley_doc):
    """Devuelve [(ley, art, letra)] de los incisos de fondo citados en el texto."""
    out = []
    for m in CITA.finditer(texto):
        arts = [m.group(1)] + re.findall(r"\d+", m.group(2) or "")
        art = arts[-1]          # "arts. 1 y 2 inc. a)" -> los incisos son del art. 2
        mley = LEY.search(m.group(4))
        ley = _norm_ley(mley.group(1)) if mley else ley_doc
        if (ley, art) not in INCISOS:
            continue
        for letra in LETRA.findall(m.group(3)):
            if letra in INCISOS[(ley, art)]:
                out.append((ley, art, letra))
    return out


def zonas(texto):
    """Comienzo (denuncia) y parte final (conclusión + articulado + resuelve)."""
    inicio = texto[:INICIO]
    partes = []
    concl = [m.start() for m in CONCLUSION.finditer(texto)]
    concl = [c for c in concl if c > len(texto) * 0.4]
    if concl:
        partes.append(texto[concl[-1]:concl[-1] + 12000])
    decisoria = [m.group(0) for m in ARTICULADO.finditer(texto)]
    decisoria += [texto[m.start():m.start() + 3000] for m in RESUELVE.finditer(texto)]
    return inicio, "\n".join(partes + decisoria), "\n".join(partes), "\n".join(decisoria)


def etiquetas_regex(texto):
    return [k for k, (_, pats) in COMPILADAS.items()
            if (not REQUIERE.get(k) or REQUIERE[k].search(texto)) and any(p.search(texto) for p in pats)]


def clasificar_doc(caratula, texto, fecha=""):
    car = normalizar(caratula)
    t = normalizar(texto)
    ley_doc = ley_del_documento(car, fecha)
    inicio, final, conclusion, decisoria = zonas(t)
    ci, cf = citas(car + " " + inicio, ley_doc), citas(final, ley_doc)

    def armar(fragmento, cit):
        et = etiquetas_regex(fragmento)
        for ley, art, letra in cit:
            e = INCISOS[(ley, art)][letra]
            if e not in et:
                et.append(e)
        amb = {AMBITO_ETIQUETA[e] for e in et}
        amb |= {AMBITO_ARTICULO[(l, a)] for l, a, _ in cit if (l, a) in AMBITO_ARTICULO}
        if "horizontal" not in amb and ACUERDO.search(fragmento):
            et.append("acuerdo_otro"); amb.add("horizontal")
        if "unilateral" not in amb and ABUSO.search(fragmento):
            et.append("abuso_otro"); amb.add("unilateral")
        return et, amb

    den, amb_d = armar(car + " " + inicio, ci)
    res, amb_r = armar(final, cf)
    resultado = next((n for n, p in RESULTADOS if p.search(final)), "")
    if not resultado:
        resultado = next((n for n, p in RESULTADOS if p.search(t[-3000:])), "")
    # la multa se toma de la parte decisoria (articulado o "resuelve") o de la conclusión,
    # la que tenga más montos, nunca de las dos: así no se suman dictamen y resolución.
    md, mc = multas(decisoria, fecha, ley_doc), multas(conclusion, fecha, ley_doc)
    cuenta = lambda x: len([v for v in (x[0] + "; " + x[2]).split("; ") if v.strip()])
    m = md if cuenta(md) >= cuenta(mc) else mc
    if not resultado and (m[0] or m[2]):
        resultado = "sancion"
    union = den + [e for e in res if e not in den]
    amb = [a for a in ("horizontal", "unilateral") if a in (amb_d | amb_r)]
    todas = []
    for c in ci + cf:
        txt = f"{c[0]} art.{c[1]} {c[2]}"
        if txt not in todas:
            todas.append(txt)
    return {"conducta_denunciada": ";".join(den), "conducta_resuelta": ";".join(res),
            "incisos_citados": "; ".join(todas), "resultado": resultado,
            "tipo_conducta": ";".join(union), "ambito_conducta": ";".join(amb),
            "multa_montos": m[0], "multa_total": m[1], "multa_montos_um": m[2],
            "multa_total_um": m[3], "multa_notas": m[4], "multa_ley": m[5]}


def clasificar(caratula, texto):
    """Compatibilidad con la versión anterior: (tipo_conducta, ambito_conducta)."""
    d = clasificar_doc(caratula, texto)
    return d["tipo_conducta"], d["ambito_conducta"]


def marcar_ocr_dudoso(filas):
    """Marca montos que otro documento del mismo expediente da multiplicados por 10,
    100 o 1.000 (típico de un punto o un cero que el OCR no leyó)."""
    por_exp = {}
    for f in filas:
        if f.get("multa_montos") and f.get("expediente"):
            por_exp.setdefault(f["expediente"], []).append(f)
    for docs in por_exp.values():
        if len(docs) < 2:
            continue
        valores = {f["id"]: [int(re.sub(r"\D", "", v)) for v in f["multa_montos"].split("; ")] for f in docs}
        for f in docs:
            otros = {v for i, vs in valores.items() if i != f["id"] for v in vs}
            if any(v * k in otros for v in valores[f["id"]] for k in (10, 100, 1000)):
                notas = [n for n in f["multa_notas"].split("; ") if n]
                if "posible error de OCR en un monto" not in notas:
                    notas.append("posible error de OCR en un monto")
                f["multa_notas"] = "; ".join(sorted(notas))


COLUMNAS = ["tipo_conducta", "ambito_conducta", "conducta_denunciada", "conducta_resuelta",
            "incisos_citados", "resultado", "multa_montos", "multa_total", "multa_montos_um", "multa_total_um", "multa_notas", "multa_ley"]


def main():
    muestra = 0
    if "--muestra" in sys.argv:
        muestra = int(sys.argv[sys.argv.index("--muestra") + 1])
    with open(INDICE, encoding="utf-8", newline="") as f:
        lector = csv.DictReader(f)
        campos = list(lector.fieldnames)
        filas = list(lector)
    pos = campos.index("tipo_concentracion") + 1
    for c in COLUMNAS:
        if c not in campos:
            campos.insert(pos, c)
        pos = campos.index(c) + 1
    n = 0
    for fila in filas:
        for c in COLUMNAS:
            fila[c] = ""
        if fila["tipo"] in TIPOS_DOC and not fila.get("metodo_texto", "").startswith("duplicado_de"):
            fila.update(clasificar_doc(fila["caratula"], leer_texto(fila), fila.get("fecha", "")))
            n += 1
    marcar_ocr_dudoso(filas)
    # los duplicados heredan la clasificación del original
    por_id = {f["id"]: f for f in filas}
    for fila in filas:
        m = fila.get("metodo_texto", "")
        if fila["tipo"] in TIPOS_DOC and m.startswith("duplicado_de:"):
            orig = por_id.get(m.split(":", 1)[1])
            if orig:
                for c in COLUMNAS:
                    fila[c] = orig[c]
    with open(INDICE, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(filas)
    print(f"clasificados: {n}")
    if muestra:
        random.seed(27442)
        cand = [f for f in filas if f["tipo"] in TIPOS_DOC]
        for f in random.sample(cand, muestra):
            print(f["id"], "|", f["conducta_denunciada"] or "-", "|", f["conducta_resuelta"] or "-",
                  "|", f["resultado"] or "-", "|", f["caratula"][:90])


if __name__ == "__main__":
    main()
