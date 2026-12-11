"""Arma la serie mensual de precios al consumidor empalmada que usa actualizar_multas.py.

Empalme (criterio sugerido por el INDEC al declarar la emergencia estadística en 2016):
- hasta dic-2006: IPC-GBA del INDEC, serie histórica empalmada (bases 1943, 1960, 1974,
  1988, 1999 y abril 2008), archivo oficial sh_ipc_2008.xls, hoja "Serie Histórica";
- ene-2007 a jul-2012: IPC de la Provincia de San Luis (Dirección Provincial de Estadística y
  Censos), porque el IPC de la Ciudad de Buenos Aires empieza en jul-2012;
- ago-2012 a dic-2016: IPC de la Ciudad de Buenos Aires (IPCBA, base jul-2011/jun-2012);
- desde ene-2017: IPC nacional del INDEC (base dic-2016).
En cada empalme se encadena con la variación mensual de la serie siguiente, de modo que el
nivel no salta. Fuentes en datos/fuentes_ipc/ (series de San Luis y CABA tomadas de
apis.datos.gob.ar, publicadas por la Subsecretaría de Programación Macroeconómica).

Salida: datos/ipc_empalme.csv con periodo (AAAA-MM), indice (oct-2026 = 100 o el último
mes disponible) y fuente del tramo.

Uso: python scripts/armar_ipc.py
"""
import csv
import os

import pandas as pd

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = os.path.join(RAIZ, "datos", "fuentes_ipc")


def leer_csv(nombre, serie):
    out = {}
    with open(os.path.join(F, nombre), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["serie"] == serie and r["valor"]:
                out[r["periodo"]] = float(r["valor"])
    return out


def main():
    d = pd.read_excel(os.path.join(F, "indec_sh_ipc_2008.xls"), "Serie Histórica", header=None).iloc[5:, :3]
    d = d.dropna()
    # sólo hasta dic-2006 (después la serie del INDEC no se usa y tiene celdas con texto)
    gba = {f"{int(a):04d}-{int(m):02d}": float(v) for a, m, v in d.itertuples(index=False) if int(a) <= 2006}
    sl = leer_csv("series_ipc_datos_gob_ar.csv", "san_luis_base2003")
    caba = leer_csv("series_ipc_datos_gob_ar.csv", "caba_base_jul2011_jun2012")
    nac = leer_csv("series_ipc_indec_nacional.csv", "indec_nacional_dic2016")

    tramos = [("INDEC IPC-GBA serie histórica (sh_ipc_2008.xls)", gba, None, "2006-12"),
              ("IPC San Luis (DPEyC San Luis, vía apis.datos.gob.ar)", sl, "2007-01", "2012-07"),
              ("IPCBA, Ciudad de Buenos Aires (vía apis.datos.gob.ar)", caba, "2012-08", "2016-12"),
              ("INDEC IPC nacional base dic-2016 (serie_ipc_divisiones.csv)", nac, "2017-01", None)]
    serie, fuente = {}, {}
    for nombre, s, desde, hasta in tramos:
        meses = sorted(p for p in s if (desde is None or p >= desde) and (hasta is None or p <= hasta))
        if not serie:
            for p in meses:
                serie[p], fuente[p] = s[p], nombre
            continue
        for p in meses:
            ant = sorted(serie)[-1]
            if ant not in s:
                raise SystemExit(f"Falta {ant} en {nombre} para encadenar")
            serie[p] = serie[ant] * s[p] / s[ant]
            fuente[p] = nombre
    base = sorted(serie)[-1]
    with open(os.path.join(RAIZ, "datos", "ipc_empalme.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["periodo", "indice", "fuente"])
        for p in sorted(serie):
            w.writerow([p, f"{serie[p] / serie[base] * 100:.12g}", fuente[p]])
    print(f"{len(serie)} meses, de {min(serie)} a {base} (base = 100)")


if __name__ == "__main__":
    main()
