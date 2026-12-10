#!/usr/bin/env python3
"""Incorpora al índice lo que se relevó desde un navegador en el sitio de la CNDC.

Entrada: el JSON que arma el recorrido del buscador avanzado (cndc_indice_completo.json):
  todos      documentos del buscador avanzado sin filtro, por id de nodo
  industria  id de nodo -> sectores (filtro "Industria" del buscador avanzado)
  tipoconc   id de nodo -> horizontal / vertical / conglomerado
  fallos     filas de cndc.produccion.gob.ar/fallos

Reglas para no duplicar:
  - un registro por documento; el id de nodo del sitio oficial es la clave;
  - los fallos que también figuran como nodo sin tipo en el buscador se fusionan con
    la fila de /fallos (misma carátula) y no generan un registro aparte;
  - los documentos de distintos registros que comparten expediente se vinculan por la
    columna 'expediente';
  - los PDF idénticos (mismo sha1) se detectan al extraer el texto (actualizar.py).

Uso: python3 scripts/importar_navegador.py cndc_indice_completo.json
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from actualizar import leer_indice, escribir_indice  # noqa: E402

DESCARTAR = {"Sektor Pertanian Indonesia"}  # entradas ajenas al sitio (spam cargado en el buscador)


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return re.sub(r"[^a-z0-9]", "", s)[:60]


def expediente(texto: str) -> str:
    t = texto.upper()
    reglas = [
        (r"\bINC\.?\s*\d+\s*C\.?\s*(\d+)", "COND {}"),
        (r"\bCONC(?:ENTRACI[OÓ]N)?\.?\s*N?[º°]?\s*(\d+)", "CONC {}"),
        (r"\b(?:COND(?:UCTA)?|C)\.?\s*N?[º°]?\s*(\d{2,4})\b", "COND {}"),
        (r"\bOPI\.?\s*(\d+)", "OPI {}"),
        (r"\bIM\.?\s*(\d+)", "IM {}"),
        (r"\b(?:DP|DILIGENCIA PRELIMINAR)\.?\s*N?[º°]?\s*(\d+)", "DP {}"),
        (r"\bR\.?\s?P\.?\s*N?[º°]?\s*(\d+)", "RP {}"),
    ]
    for patron, fmt in reglas:
        m = re.search(patron, t)
        if m:
            return fmt.format(int(m.group(1)))
    return ""


def tipo_sin_clasificar(caratula: str) -> str:
    exp = expediente(caratula)
    pref = exp.split(" ")[0] if exp else ""
    return {
        "CONC": "concentraciones", "COND": "conductas", "OPI": "opi",
        "IM": "investigaciones_de_mercado", "DP": "diligencias_preliminares", "RP": "opiniones_art28",
    }.get(pref, "concentraciones" if "NOTIFICACI" in caratula.upper() else "otros")


TIPOS = {"Concentraciones": "concentraciones", "Conductas": "conductas", "OPI": "opi",
         "Investigaciones de Mercado": "investigaciones_de_mercado"}


def main(ruta: str) -> None:
    d = json.load(open(ruta, encoding="utf-8"))
    indice = leer_indice()
    for nid in [k for k, f in indice.items() if any(f["caratula"].strip().startswith(x) for x in DESCARTAR)]:
        del indice[nid]
    antes = len(indice)
    hoy = __import__("time").strftime("%Y-%m-%d")

    fallos_por_caratula = {_norm(f["celdas"][0]): f for f in d["fallos"]}
    fusionados = 0
    nodos_de_fallos = {}
    nuevos = 0
    for nid, r in d["todos"].items():
        if any(r["caratula"].strip().startswith(x) for x in DESCARTAR):
            continue
        if not r["tipo_txt"] and not r["pdf_url"] and _norm(r["caratula"]) in fallos_por_caratula:
            nodos_de_fallos[_norm(r["caratula"])] = (nid, r)
            fusionados += 1
            continue
        fila = indice.get(nid)
        if fila is None:
            tipo = TIPOS.get(r["tipo_txt"]) or tipo_sin_clasificar(r["caratula"])
            fila = {"id": nid, "tipo": tipo, "caratula": r["caratula"], "dictamen": r["dictamen"],
                    "resolucion": r["resolucion"], "fecha": r["fecha"], "pdf_url": r["pdf_url"],
                    "pdf_bytes": r["pdf_bytes"] or "", "actualizado": hoy}
            indice[nid] = fila
            nuevos += 1
        fila["industria"] = "; ".join(d["industria"].get(nid, []))
        fila["tipo_concentracion"] = "; ".join(d["tipoconc"].get(nid, []))
        fila["expediente"] = fila.get("expediente") or expediente(fila["caratula"])
        fila["fuentes"] = fila.get("fuentes") or "cndc_buscador"

    fallos_nuevos = 0
    for f in d["fallos"]:
        nombre = Path(f["pdf_url"]).name
        fid = "fallo-" + re.sub(r"[^a-z0-9]+", "-", _norm_nombre(nombre)).strip("-")[:70]
        caratula = re.sub(r"\s+", " ", f["celdas"][0]).strip()
        nodo = nodos_de_fallos.get(_norm(caratula))
        fila = indice.get(fid) or {"id": fid, "tipo": "fallos", "caratula": caratula, "dictamen": "", "resolucion": "",
                                    "fecha": nodo[1]["fecha"] if nodo else "", "pdf_url": f["pdf_url"],
                                    "pdf_bytes": f["pdf_bytes"] or "", "actualizado": hoy}
        if fid not in indice:
            fallos_nuevos += 1
        fila["expediente"] = expediente(caratula)
        fila["fuentes"] = "cndc_fallos" + (f"; cndc_buscador ({nodo[0]})" if nodo else "")
        indice[fid] = fila

    escribir_indice(indice)
    print(f"Registros antes: {antes} | documentos nuevos del buscador: {nuevos} | fallos nuevos: {fallos_nuevos} | "
          f"nodos del buscador fusionados con /fallos: {fusionados} | total: {len(indice)}")


def _norm_nombre(nombre: str) -> str:
    from urllib.parse import unquote
    return unicodedata.normalize("NFKD", unquote(nombre).lower()).encode("ascii", "ignore").decode()


if __name__ == "__main__":
    main(sys.argv[1])
