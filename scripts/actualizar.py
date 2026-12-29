#!/usr/bin/env python3
"""Actualiza el índice y el texto de los dictámenes y resoluciones públicos de la CNDC/ANC.

Fuente: buscador público https://cndc.produccion.gob.ar/buscador
(concentraciones, conductas, investigaciones de mercado y opiniones consultivas).

Qué guarda (no guarda los PDF):
  datos/indice.csv    una fila por documento: id, tipo, carátula, dictamen, resolución,
                      fecha, URL del PDF oficial, tamaño, páginas, método de extracción
  texto/<tipo>/<id>.txt  texto completo extraído del PDF (con OCR si el PDF es escaneado)

Reglas de carga sobre el sitio oficial: un pedido por vez y una pausa entre pedidos.

Uso:
  python scripts/actualizar.py --listar            # recorre el buscador y actualiza el índice
  python scripts/actualizar.py --textos --max 300  # descarga y extrae hasta 300 textos pendientes
"""
from __future__ import annotations

import argparse
import csv
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import requests
import fecha_acto
from bs4 import BeautifulSoup

BASE = "https://cndc.produccion.gob.ar"
TIPOS = {1: "concentraciones", 3: "conductas", 5: "investigaciones_de_mercado", 2: "opi"}
RAIZ = Path(__file__).resolve().parent.parent
INDICE = RAIZ / "datos" / "indice.csv"
TEXTO = RAIZ / "texto"
CAMPOS = [
    "id", "tipo", "caratula", "dictamen", "resolucion", "fecha", "fecha_acto", "fecha_control", "pdf_url",
    "pdf_bytes", "paginas", "metodo_texto", "palabras", "actualizado",
    "expediente", "industria", "tipo_concentracion", "fuentes", "datos_anc", "sha1", "nota",
]
PAUSA = float(os.environ.get("PAUSA_SEGUNDOS", "3"))
UA = "anc-documentos-publicos (indice de documentos publicos; contacto: github.com/iirachet87)"

sesion = requests.Session()
sesion.headers["User-Agent"] = UA


def pedir(url: str, **kw) -> requests.Response:
    """Un pedido por vez, con pausa y hasta 3 reintentos espaciados."""
    for intento in range(3):
        time.sleep(PAUSA)
        try:
            r = sesion.get(url, timeout=90, **kw)
            if r.status_code == 200:
                return r
            print(f"  HTTP {r.status_code} en {url}", file=sys.stderr)
        except requests.RequestException as e:
            print(f"  error {e!r} en {url}", file=sys.stderr)
        time.sleep(PAUSA * 10 * (intento + 1))
    raise RuntimeError(f"No se pudo obtener {url}")


def parsear_listado(html: str, tipo: str) -> list[dict]:
    sopa = BeautifulSoup(html, "html.parser")
    filas = []
    for tr in sopa.select("table tbody tr"):
        a = tr.select_one("td.views-field-title a")
        if not a:
            continue
        node = a.get("href", "")
        m = re.search(r"/node/(\d+)", node)
        pdfs = tr.select("td.views-field-field-archivo a[href]")
        fecha_el = tr.select_one("td.views-field-field-fecha span[content]")
        texto_celda = lambda c: (tr.select_one(f"td.views-field-{c}") or BeautifulSoup("", "html.parser")).get_text(" ", strip=True)
        for k, pdf in enumerate(pdfs or [None]):
            ident = f"node{m.group(1)}" if m else re.sub(r"\W+", "_", a.get_text())[:40]
            if k:
                ident += f"_{k}"
            largo = re.search(r"length=(\d+)", pdf.get("type", "")) if pdf else None
            filas.append({
                "id": ident,
                "tipo": tipo,
                "caratula": re.sub(r"\s+", " ", a.get_text(" ", strip=True)),
                "dictamen": texto_celda("field-dictamen"),
                "resolucion": texto_celda("field-resoluci-n"),
                "fecha": (fecha_el["content"][:10] if fecha_el else ""),
                "pdf_url": pdf["href"] if pdf else "",
                "pdf_bytes": largo.group(1) if largo else "",
            })
    return filas


def ultima_pagina(html: str) -> int:
    import html as _h
    nums = [int(x) for x in re.findall(r"[?&]page=(\d+)", _h.unescape(html))]
    return max(nums) if nums else 0


def leer_indice() -> dict[str, dict]:
    if not INDICE.exists():
        return {}
    with INDICE.open(encoding="utf-8", newline="") as f:
        return {fila["id"]: fila for fila in csv.DictReader(f)}


def escribir_indice(indice: dict[str, dict]) -> None:
    INDICE.parent.mkdir(parents=True, exist_ok=True)
    filas = sorted(indice.values(), key=lambda r: (r["tipo"], r["fecha"], r["id"]), reverse=True)
    tmp = INDICE.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS, extrasaction="ignore")
        w.writeheader()
        for fila in filas:
            w.writerow({c: fila.get(c, "") for c in CAMPOS})
    tmp.replace(INDICE)


def listar(indice: dict[str, dict], solo_primeras: int | None) -> int:
    nuevos = 0
    for tid, tipo in TIPOS.items():
        url = f"{BASE}/buscador?body_value=&field_tipo_de_documento_tid[]={tid}"
        primera = pedir(url).text
        ultima = ultima_pagina(primera)
        if solo_primeras is not None:
            ultima = min(ultima, solo_primeras - 1)
        print(f"{tipo}: páginas 0 a {ultima}")
        for p in range(ultima + 1):
            html = primera if p == 0 else pedir(f"{url}&page={p}").text
            filas = parsear_listado(html, tipo)
            nuevos_pagina = 0
            for fila in filas:
                previa = indice.get(fila["id"])
                if previa is None:
                    nuevos += 1
                    nuevos_pagina += 1
                    indice[fila["id"]] = fila
                elif previa.get("pdf_url") != fila["pdf_url"]:
                    fila.update({"metodo_texto": "", "palabras": ""})
                    indice[fila["id"]] = {**previa, **fila}
            # Se recorre siempre el listado completo: el orden del buscador no es
            # estrictamente cronológico y un documento viejo puede cargarse tarde.
        escribir_indice(indice)
    return nuevos


def extraer_texto(pdf: Path) -> tuple[str, int, str]:
    paginas = 0
    info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True)
    m = re.search(r"Pages:\s+(\d+)", info.stdout)
    if m:
        paginas = int(m.group(1))
    txt = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True).stdout
    if len(re.findall(r"\w+", txt)) >= max(50, 30 * paginas):
        return txt, paginas, "pdftotext"
    if os.environ.get("SIN_OCR") == "1":
        # Pasada rápida: el PDF escaneado queda marcado para una pasada de OCR posterior.
        return "", paginas, "pendiente_ocr"
    # PDF escaneado: OCR en español, página por página.
    partes = []
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(["pdftoppm", "-r", "200", "-gray", str(pdf), f"{d}/p"], check=False)
        for img in sorted(Path(d).glob("p*.pgm")):
            r = subprocess.run(["tesseract", str(img), "-", "-l", "spa"], capture_output=True, text=True)
            partes.append(r.stdout)
    return "\n\f".join(partes), paginas, "ocr"


def textos(indice: dict[str, dict], maximo: int, minutos: float) -> int:
    limite = time.time() + minutos * 60
    pendientes = [r for r in indice.values() if r.get("pdf_url") and not r.get("metodo_texto")]
    pendientes.sort(key=lambda r: r["fecha"], reverse=True)
    hechos = 0
    for fila in pendientes[:maximo]:
        if time.time() > limite:
            print("  se alcanzó el tiempo máximo de la corrida; sigue en la próxima")
            break
        try:
            r = pedir(fila["pdf_url"])
        except RuntimeError as e:
            print(e, file=sys.stderr)
            fila["metodo_texto"] = "error_descarga"
            continue
        with tempfile.NamedTemporaryFile(suffix=".pdf") as tmp:
            tmp.write(r.content)
            tmp.flush()
            txt, paginas, metodo = extraer_texto(Path(tmp.name))
            _guardar_texto(indice, fila, _sha1(Path(tmp.name)), txt, paginas, metodo, len(r.content))
        hechos += 1
        if hechos % 25 == 0:
            escribir_indice(indice)
            print(f"  {hechos} textos extraídos")
    escribir_indice(indice)
    return hechos


def _sha1(ruta: Path) -> str:
    import hashlib
    return hashlib.sha1(ruta.read_bytes()).hexdigest()


def _guardar_texto(indice: dict[str, dict], fila: dict, sha1: str, txt: str, paginas: int, metodo: str,
                   pdf_bytes: int) -> None:
    """Guarda el texto salvo que el mismo PDF (mismo sha1) ya esté en otro registro."""
    # Sólo cuenta como original un registro que ya tiene su texto: si no, dos copias pendientes de OCR
    # se marcaban como repetidas entre sí y ninguna guardaba el texto (pasó con 14 documentos).
    previo = next((r["id"] for r in indice.values() if r.get("sha1") == sha1 and r["id"] != fila["id"]
                   and r.get("metodo_texto") in ("pdftotext", "ocr")), None)
    fila.update({"sha1": sha1, "paginas": paginas, "pdf_bytes": fila.get("pdf_bytes") or pdf_bytes,
                 "actualizado": time.strftime("%Y-%m-%d")})
    if previo:
        mismo = indice[previo].get("expediente") == fila.get("expediente")
        acto = indice[previo].get("fecha_acto", "") if mismo else ""
        fila.update({"metodo_texto": f"duplicado_de:{previo}", "palabras": "", "fecha_acto": acto,
                     "fecha_control": fecha_acto.estado(fila, acto)})
        return
    if metodo == "pendiente_ocr":
        fila.update({"metodo_texto": metodo, "palabras": ""})
        return
    destino = TEXTO / fila["tipo"] / f"{fila['id']}.txt"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(_cabecera(fila, metodo) + txt, encoding="utf-8")
    acto, control = fecha_acto.comparar(fila, txt)
    fila.update({"metodo_texto": metodo, "palabras": len(re.findall(r"\w+", txt)),
                 "fecha_acto": acto, "fecha_control": control})
    if control in ("distinta", "revisar"):
        print(f"  AVISO {fila['id']}: el buscador dice {fila['fecha']} y el acto, {acto or 'otra fecha y otro número'}")


def _cabecera(fila: dict, metodo: str) -> str:
    return (
        f"# {fila['caratula']}\n# Tipo: {fila['tipo']} | Dictamen: {fila['dictamen']} | "
        f"Resolución: {fila['resolucion']} | Fecha: {fila['fecha']}\n# PDF oficial: {fila['pdf_url']}\n"
        f"# Texto extraído automáticamente ({metodo}); puede contener errores. Citar siempre el PDF oficial.\n\n"
    )


def textos_locales(indice: dict[str, dict], carpeta: Path, procesos: int = 2) -> int:
    """Extrae el texto de PDF ya descargados (por ejemplo, un lote bajado desde un navegador).

    La carpeta debe tener la forma <tipo>/<id>.pdf, con los mismos valores que el índice.
    """
    from concurrent.futures import ProcessPoolExecutor

    tareas = []
    for pdf in sorted(carpeta.glob("*/*.pdf")):
        fila = indice.get(pdf.stem)
        pendiente = not fila.get("metodo_texto") if fila else False
        if fila and os.environ.get("SIN_OCR") != "1" and fila.get("metodo_texto") == "pendiente_ocr":
            pendiente = True
        if fila and fila["tipo"] == pdf.parent.name and pendiente:
            tareas.append((fila, pdf))
    hechos = 0
    with ProcessPoolExecutor(max_workers=procesos) as ex:
        for (fila, pdf), (txt, paginas, metodo) in zip(tareas, ex.map(extraer_texto, [t[1] for t in tareas])):
            _guardar_texto(indice, fila, _sha1(pdf), txt, paginas, metodo, pdf.stat().st_size)
            hechos += 1
            if hechos % 25 == 0:
                escribir_indice(indice)
                print(f"  {hechos}/{len(tareas)} textos extraídos", flush=True)
    escribir_indice(indice)
    return hechos


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--listar", action="store_true", help="recorre el buscador y actualiza el índice")
    ap.add_argument("--paginas", type=int, default=None, help="solo las N primeras páginas por tipo (prueba)")
    ap.add_argument("--textos", action="store_true", help="descarga PDF pendientes y extrae el texto")
    ap.add_argument("--max", type=int, default=300, help="máximo de textos por corrida")
    ap.add_argument("--minutos", type=float, default=300, help="tiempo máximo de extracción por corrida")
    ap.add_argument("--desde-carpeta", type=Path, default=None,
                    help="extrae el texto de PDF ya descargados en <carpeta>/<tipo>/<id>.pdf")
    a = ap.parse_args()
    indice = leer_indice()
    if a.listar:
        print(f"Documentos nuevos en el índice: {listar(indice, a.paginas)}")
    if a.textos:
        print(f"Textos extraídos en esta corrida: {textos(indice, a.max, a.minutos)}")
    if a.desde_carpeta:
        print(f"Textos extraídos desde {a.desde_carpeta}: {textos_locales(indice, a.desde_carpeta)}")
    pend = sum(1 for r in indice.values() if r.get("pdf_url") and not r.get("metodo_texto"))
    print(f"Total en el índice: {len(indice)} | textos pendientes: {pend}")


if __name__ == "__main__":
    main()
