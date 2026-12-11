"""Lleva las multas extraídas a pesos constantes del último mes de la serie de precios.

Lee datos/indice.csv (columnas multa_* de clasificar_conductas.py) y datos/ipc_empalme.csv
(armar_ipc.py) y completa:

- multa_fecha_ref: mes del documento; si el documento no tiene fecha, el de otro documento
  del mismo expediente con resultado de sanción o, si no hay, el más reciente del expediente.
- multa_total_pesos_1992: total en pesos de 1992 en adelante. Los montos de antes del 1/1/1992
  se pasan de la moneda de la época: australes (desde el 15/6/1985) ÷ 10.000; pesos argentinos
  (desde el 1/6/1983) ÷ 10.000.000; pesos ley 18.188 (antes) ÷ 100.000.000.000. Las multas en
  unidades móviles se pasan a pesos con el valor de la UM vigente en esa fecha.
- multa_total_constante: multa_total_pesos_1992 × índice del último mes ÷ índice del mes de
  referencia, en pesos del mes indicado en multa_base.
- multa_base: mes de los pesos constantes (ej. "2026-10").

Cautelas: "a cada uno" significa que el total suma un monto por sancionado según lo listado
en el texto y puede no ser el total impuesto; los montos de 2007-2016 se actualizan con el
empalme San Luis / CABA (ver armar_ipc.py), no con el IPC del INDEC de esos años.

Uso: python scripts/actualizar_multas.py
"""
import csv
import os
import re

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDICE = os.path.join(RAIZ, "datos", "indice.csv")
IPC = os.path.join(RAIZ, "datos", "ipc_empalme.csv")
NUEVAS = ["multa_fecha_ref", "multa_total_pesos_1992", "multa_total_constante", "multa_base"]

# Valor de la unidad móvil (art. 85, Ley 27.442) y fecha desde la que rige.
# Fuente: resoluciones de actualización publicadas en el Boletín Oficial (SCI 145/2019, SCI 13/2020,
# SCI 151/2021, SCI 35/2022, SC 63/2023, SC 48/2024, SIyC 21/2025, TDC 6/2026); cada valor rige
# desde el día siguiente a su publicación. Antes de la primera actualización rige el valor
# inicial de $ 20 (art. 85).
UM = [("2018-05-24", 20.0), ("2019-04-26", 26.40), ("2020-01-28", 40.61), ("2021-02-23", 55.29),
      ("2022-02-03", 83.45), ("2023-02-08", 162.55),
      ("2024-01-25", 506.19), ("2025-02-26", 1102.28), ("2026-01-17", 1450.05)]
UM_SIN_DATO = []


def divisor_moneda(fecha):
    if fecha >= "1992-01-01":
        return 1
    if fecha >= "1985-06-15":
        return 10_000
    if fecha >= "1983-06-01":
        return 10_000_000
    return 100_000_000_000


def valor_um(fecha):
    if any(a <= fecha <= b for a, b in UM_SIN_DATO):
        return None
    vigente = None
    for desde, v in UM:
        if fecha >= desde:
            vigente = v
    return vigente


def main():
    with open(IPC, encoding="utf-8") as f:
        ipc = {r["periodo"]: float(r["indice"]) for r in csv.DictReader(f)}
    base = max(ipc)
    with open(INDICE, encoding="utf-8", newline="") as f:
        lector = csv.DictReader(f)
        campos = list(lector.fieldnames)
        filas = list(lector)
    pos = campos.index("multa_ley") + 1
    for c in NUEVAS:
        if c not in campos:
            campos.insert(pos, c)
        pos = campos.index(c) + 1

    por_exp = {}
    for f in filas:
        if f.get("expediente"):
            por_exp.setdefault(f["expediente"], []).append(f)

    n = 0
    for f in filas:
        for c in NUEVAS:
            f[c] = ""
        if not (f.get("multa_total") or f.get("multa_total_um")):
            continue
        fecha = f.get("fecha", "")
        if not fecha and f.get("expediente"):
            hermanos = [h for h in por_exp.get(f["expediente"], []) if h.get("fecha")]
            sancion = [h["fecha"] for h in hermanos if h.get("resultado") == "sancion"]
            fecha = max(sancion) if sancion else (max(h["fecha"] for h in hermanos) if hermanos else "")
        if not fecha:
            continue
        mes = fecha[:7]
        total = 0.0
        if f.get("multa_total"):
            total += float(f["multa_total"]) / divisor_moneda(fecha)
        if f.get("multa_total_um"):
            um = valor_um(fecha)
            if um is None:
                continue
            total += float(f["multa_total_um"]) * um
        if mes not in ipc:
            continue
        f["multa_fecha_ref"] = mes
        f["multa_total_pesos_1992"] = f"{total:.6g}"
        f["multa_total_constante"] = f"{total * ipc[base] / ipc[mes]:.0f}"
        f["multa_base"] = base
        n += 1

    with open(INDICE, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(filas)
    print(f"multas actualizadas: {n} (pesos de {base})")


if __name__ == "__main__":
    main()
