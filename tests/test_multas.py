import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("am", Path(__file__).parents[1] / "scripts" / "actualizar_multas.py")
am = importlib.util.module_from_spec(spec)
spec.loader.exec_module(am)


def test_divisor_moneda():
    assert am.divisor_moneda("2005-07-25") == 1
    assert am.divisor_moneda("1990-03-01") == 10_000          # australes
    assert am.divisor_moneda("1984-01-01") == 10_000_000      # pesos argentinos
    assert am.divisor_moneda("1981-12-01") == 100_000_000_000 # pesos ley 18.188


def test_valor_um():
    assert am.valor_um("2026-07-29") == 1450.05
    assert am.valor_um("2026-01-10") == 1102.28   # antes de la publicación del valor 2026
    assert am.valor_um("2021-06-01") == 55.29
    assert am.valor_um("2020-01-20") == 26.40     # antes de la Res. SCI 13/2020
