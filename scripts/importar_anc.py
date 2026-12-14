#!/usr/bin/env python3
"""Incorpora al índice los buscadores temáticos de argentina.gob.ar/defensadelacompetencia.

Entrada: anc_buscadores_tematicos.json, armado desde un navegador leyendo cada tabla página por página:
  tablas    nombre -> {cols, filas: [{celdas, enlaces}]}
  detalle   página de argentina.gob.ar -> {titulo, pdfs, texto}  (para las filas que enlazan una página y no un PDF)
  boletines [{titulo, pdf}]

Regla para no duplicar: cada PDF se busca en el índice por URL normalizada y, si no aparece, por nombre de
archivo. Si ya está, NO se crea un registro: se agregan la fuente y los datos de la tabla (etiqueta, mercado
relevante, sancionados, etc.) al registro existente. Solo se crea un registro cuando el PDF no está en el índice.
Los PDF idénticos publicados con otro nombre se detectan después, al extraer el texto, por sha1.

Uso: python3 scripts/importar_anc.py anc_buscadores_tematicos.json
"""
import json
import re
import sys
import time
import unicodedata
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).parent))
from actualizar import leer_indice, escribir_indice  # noqa: E402
from importar_navegador import expediente  # noqa: E402

TIPO_POR_TABLA = {
    "jurisprudencia": "fallos", "multas_tardia": "concentraciones", "multas_conductas": "conductas",
    "remedios": "concentraciones", "destacados_concentraciones": "concentraciones",
    "destacados_conductas": "conductas", "investigaciones_mercado": "investigaciones_de_mercado",
    "boletines": "boletines_jurisprudencia",
}


def norm_url(u: str) -> str:
    u = unquote(u.strip()).replace("http://", "https://").lower()
    return re.sub(r"\s+", " ", u)


def norm_archivo(u: str) -> str:
    n = unicodedata.normalize("NFKD", unquote(u.rsplit("/", 1)[-1]).lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", n)


def slug(u: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", norm_archivo(u.rsplit(".", 1)[0]) or "doc").strip("-")[:70]


def titulo_detalle(det: dict) -> str:
    if det.get("titulo"):
        return det["titulo"]
    m = re.search(r"Autoridad Nacional de la Competencia (.+?) (?:Jurisprudencia de la CNDC|Compartir en redes)", det.get("texto", ""))
    return m.group(1).strip() if m else ""


def datos_fila(tabla: str, cols: list[str], celdas: list[str]) -> str:
    pares = [f"{c}: {v}" for c, v in zip(cols, celdas) if c and v and not c.lower().startswith("acci")]
    return f"{tabla} ({'; '.join(pares)})"


def main(ruta: str) -> None:
    d = json.load(open(ruta, encoding="utf-8"))
    indice = leer_indice()
    por_url = {norm_url(r["pdf_url"]): r for r in indice.values() if r.get("pdf_url")}
    por_archivo = {}
    for r in indice.values():
        if r.get("pdf_url"):
            por_archivo.setdefault(norm_archivo(r["pdf_url"]), r)
    hoy = time.strftime("%Y-%m-%d")
    stats = {"filas": 0, "pdfs": 0, "existentes": 0, "nuevos": 0, "sin_pdf": 0}

    def incorporar(tabla, pdf, caratula, fecha, datos):
        stats["pdfs"] += 1
        fila = por_url.get(norm_url(pdf)) or por_archivo.get(norm_archivo(pdf))
        fuente = f"anc_{tabla}"
        if fila:
            stats["existentes"] += 1
        else:
            fid = f"anc-{slug(pdf)}"
            fila = indice.get(fid)
            if fila is not None and fila.get("caratula", "").startswith("ver más"):
                fila["caratula"] = caratula
            if fila is None:
                fila = {"id": fid, "tipo": TIPO_POR_TABLA[tabla], "caratula": caratula, "dictamen": "", "resolucion": "",
                        "fecha": fecha, "pdf_url": pdf, "pdf_bytes": "", "actualizado": hoy, "fuentes": ""}
                indice[fid] = fila
                por_url[norm_url(pdf)] = fila
                por_archivo[norm_archivo(pdf)] = fila
                stats["nuevos"] += 1
            else:
                stats["existentes"] += 1
        if (fila.get("caratula") or "").startswith("ver más") and not caratula.startswith("ver más"):
            fila["caratula"] = caratula
        fuentes = [x for x in (fila.get("fuentes") or "").split("; ") if x]
        if fuente not in fuentes:
            fuentes.append(fuente)
        fila["fuentes"] = "; ".join(fuentes)
        if datos and datos not in (fila.get("datos_anc") or ""):
            fila["datos_anc"] = "; ".join(x for x in [fila.get("datos_anc"), datos] if x)
        if not fila.get("expediente"):
            fila["expediente"] = expediente(caratula) or expediente(datos)

    for tabla, t in d["tablas"].items():
        for f in t["filas"]:
            stats["filas"] += 1
            celdas = f["celdas"]
            texto = " ".join(celdas)
            fecha = ""
            m = re.search(r"(\d{2})/(\d{2})/(\d{4})", texto)
            if m:
                fecha = f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
            pdfs = []
            for e in f["enlaces"]:
                if e.lower().endswith(".pdf"):
                    pdfs.append(e)
                else:
                    pdfs += d["detalle"].get(e, {}).get("pdfs", [])
            caratula = max(celdas, key=len) if celdas else ""
            if tabla == "investigaciones_mercado" and len(celdas) >= 3:
                caratula = f"({celdas[2]}) Investigación de mercado: {celdas[1]}"
            if tabla == "jurisprudencia":
                titulos = [titulo_detalle(d["detalle"].get(e, {})) for e in f["enlaces"]]
                base = next((x for x in titulos if x), "Sentencia")
                caratula = f"{base} ({celdas[0]}; {celdas[4]}; {celdas[5]})" if len(celdas) >= 6 else base
            if not pdfs:
                stats["sin_pdf"] += 1
                continue
            for pdf in dict.fromkeys(pdfs):
                incorporar(tabla, pdf, caratula, fecha, datos_fila(tabla, t["cols"], celdas))

    for b in d.get("boletines", []):
        incorporar("boletines", b["pdf"], b["titulo"], "", "")

    escribir_indice(indice)
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1])
