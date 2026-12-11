"""Clasificación semiautomática de conductas por tipo.

Agrega a datos/indice.csv dos columnas para los documentos de conductas y
diligencias preliminares:

- tipo_conducta: etiquetas separadas por ";" (puede haber más de una).
- ambito_conducta: "horizontal", "unilateral" o "horizontal;unilateral".

Es una clasificación por reglas de texto, no una calificación jurídica: marca
la conducta denunciada o investigada (no si se probó). Se basa en la carátula
y en el comienzo del documento, donde se describe la denuncia, con un umbral
más alto para el resto del texto, porque los dictámenes suelen transcribir la
lista completa de incisos de la ley.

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


def clasificar(caratula, texto):
    car = normalizar(caratula)
    t = normalizar(texto)
    inicio, resto = t[:INICIO], t[INICIO:]
    etiquetas, ambitos = [], set()
    for etiqueta, (amb, pats) in COMPILADAS.items():
        fuerte = any(p.search(car) or p.search(inicio) for p in pats)
        n_resto = sum(len(p.findall(resto)) for p in pats)
        req = REQUIERE.get(etiqueta)
        if req and not (req.search(car) or req.search(inicio)):
            continue
        if fuerte or n_resto >= MIN_RESTO:
            etiquetas.append(etiqueta)
            ambitos.add(amb)
    if "horizontal" not in ambitos and (ACUERDO.search(car) or ACUERDO.search(inicio)):
        etiquetas.append("acuerdo_otro")
        ambitos.add("horizontal")
    if "unilateral" not in ambitos and (ABUSO.search(car) or ABUSO.search(inicio)):
        etiquetas.append("abuso_otro")
        ambitos.add("unilateral")
    orden = [a for a in ("horizontal", "unilateral") if a in ambitos]
    return ";".join(etiquetas), ";".join(orden)


def main():
    muestra = 0
    if "--muestra" in sys.argv:
        muestra = int(sys.argv[sys.argv.index("--muestra") + 1])
    with open(INDICE, encoding="utf-8", newline="") as f:
        lector = csv.DictReader(f)
        campos = list(lector.fieldnames)
        filas = list(lector)
    pos = campos.index("tipo_concentracion") + 1
    for c in ("tipo_conducta", "ambito_conducta"):
        if c not in campos:
            campos.insert(pos, c)
        pos = campos.index(c) + 1
    n = 0
    for fila in filas:
        if fila["tipo"] in TIPOS_DOC and not fila.get("metodo_texto", "").startswith("duplicado_de"):
            fila["tipo_conducta"], fila["ambito_conducta"] = clasificar(fila["caratula"], leer_texto(fila))
            n += 1
        else:
            fila.setdefault("tipo_conducta", "")
            fila.setdefault("ambito_conducta", "")
    # los duplicados heredan la clasificación del original
    por_id = {f["id"]: f for f in filas}
    for fila in filas:
        m = fila.get("metodo_texto", "")
        if fila["tipo"] in TIPOS_DOC and m.startswith("duplicado_de:"):
            orig = por_id.get(m.split(":", 1)[1])
            if orig:
                fila["tipo_conducta"], fila["ambito_conducta"] = orig["tipo_conducta"], orig["ambito_conducta"]
    with open(INDICE, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(filas)
    print(f"clasificados: {n}")
    if muestra:
        random.seed(27442)
        cand = [f for f in filas if f["tipo"] in TIPOS_DOC]
        for f in random.sample(cand, muestra):
            print(f["id"], "|", f["tipo_conducta"] or "-", "|", f["caratula"][:120])


if __name__ == "__main__":
    main()
