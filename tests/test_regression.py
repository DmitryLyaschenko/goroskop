# tests/test_regression.py
"""Регрессия: фиксированный набор запросов → эталон в fixtures/regression.json.

Первый запуск (файла нет) — эталон создаётся, тест проходит.
Дальнейшие — сверка; расхождения печатаются построчно с указанием поля.
Перезапись эталона: REGRESSION_UPDATE=1 pytest test_regression.py
"""

import json
import math
import os

import pytest

from conftest import FIXTURES

GOLDEN = FIXTURES / "regression.json"

# Допуск на числа: расчёт детерминирован, но float repr может отличаться
# между сборками pyswisseph. 1e-9° — на порядки меньше значимой точности.
NUM_TOL = 1e-9

CASES = [
    ("natal_spb_1990", "natal", {
        "year": 1990, "month": 5, "day": 15, "hour": 14, "minute": 30,
        "timezone": "Europe/Moscow", "latitude": 59.93, "longitude": 30.31,
    }),
    ("natal_msk_1985", "natal", {
        "year": 1985, "month": 3, "day": 20, "hour": 8, "minute": 15,
        "timezone": "Europe/Moscow", "latitude": 55.75, "longitude": 37.62,
    }),
    ("natal_murmansk_polar", "natal", {
        "year": 1995, "month": 6, "day": 10, "hour": 23, "minute": 45,
        "timezone": "Europe/Moscow", "latitude": 68.97, "longitude": 33.08,
    }),
    ("natal_no_time", "natal", {
        "year": 1992, "month": 8, "day": 7,
        "timezone": "Europe/Moscow", "latitude": 55.79, "longitude": 49.12,
    }),
    ("compat_1990_1985", "compatibility", {
        "person1": {
            "year": 1990, "month": 5, "day": 15, "hour": 14, "minute": 30,
            "timezone": "Europe/Moscow", "latitude": 59.93, "longitude": 30.31,
        },
        "person2": {
            "year": 1985, "month": 3, "day": 20, "hour": 8, "minute": 15,
            "timezone": "Europe/Moscow", "latitude": 55.75, "longitude": 37.62,
        },
    }),
    ("transit_2026_11_29", "transit", {
        "birth_data": {
            "year": 1990, "month": 5, "day": 15, "hour": 14, "minute": 30,
            "timezone": "Europe/Moscow", "latitude": 59.93, "longitude": 30.31,
        },
        "target_year": 2026, "target_month": 11, "target_day": 29,
        "target_hour": 12, "target_minute": 0,
    }),
    ("natal_vladivostok_dst", "natal", {
        "year": 2000, "month": 1, "day": 1, "hour": 3, "minute": 0,
        "timezone": "Asia/Vladivostok", "latitude": 43.12, "longitude": 131.89,
    }),
    ("natal_cape_town", "natal", {
        "year": 1988, "month": 11, "day": 3, "hour": 19, "minute": 20,
        "timezone": "Africa/Johannesburg", "latitude": -33.92, "longitude": 18.42,
    }),
]

# Поля, которые заведомо зависят от момента запуска/LLM — в эталон не пишем
VOLATILE = {"description", "datetime_utc", "target_datetime"}


def compute_all():
    """Считаем эталон напрямую через функции расчёта (без HTTP/LLM)."""
    from app.core import calculations as calc

    out = {}
    for name, kind, payload in CASES:
        if kind == "natal":
            b = payload
            out[name] = calc.calculate_natal_chart(
                b["year"], b["month"], b["day"], b.get("hour"), b.get("minute"),
                b["timezone"], b["latitude"], b["longitude"],
            )
        elif kind == "compatibility":
            charts = []
            for key in ("person1", "person2"):
                b = payload[key]
                charts.append(calc.calculate_natal_chart(
                    b["year"], b["month"], b["day"], b.get("hour"), b.get("minute"),
                    b["timezone"], b["latitude"], b["longitude"],
                ))
            out[name] = calc.calculate_compatibility(*charts)
        elif kind == "transit":
            b = payload["birth_data"]
            natal = calc.calculate_natal_chart(
                b["year"], b["month"], b["day"], b.get("hour"), b.get("minute"),
                b["timezone"], b["latitude"], b["longitude"],
            )
            out[name] = calc.calculate_transits(
                natal, payload["target_year"], payload["target_month"],
                payload["target_day"], payload.get("target_hour", 12.0),
                payload.get("target_minute", 0.0),
            )
        else:  # pragma: no cover
            raise AssertionError(kind)
    return out


def stripped(obj):
    """Убираем летучие поля рекурсивно."""
    if isinstance(obj, dict):
        return {k: stripped(v) for k, v in obj.items() if k not in VOLATILE}
    if isinstance(obj, list):
        return [stripped(v) for v in obj]
    return obj


def diff(exp, got, path=""):
    """Построчный список расхождений вида 'поле: ожидалось / получено'."""
    problems = []
    if isinstance(exp, dict) and isinstance(got, dict):
        for k in sorted(set(exp) | set(got)):
            p = f"{path}.{k}" if path else k
            if k not in exp:
                problems.append(f"{p}: лишнее поле (получено {got[k]!r})")
            elif k not in got:
                problems.append(f"{p}: пропало поле (ожидалось {exp[k]!r})")
            else:
                problems += diff(exp[k], got[k], p)
        return problems
    if isinstance(exp, list) and isinstance(got, list):
        if len(exp) != len(got):
            problems.append(f"{path}: длина {len(got)} != {len(exp)}")
        for i, (e, g) in enumerate(zip(exp, got)):
            problems += diff(e, g, f"{path}[{i}]")
        return problems
    if isinstance(exp, bool) or isinstance(got, bool):
        if exp is not got:
            problems.append(f"{path}: {got!r} != {exp!r}")
        return problems
    if isinstance(exp, (int, float)) and isinstance(got, (int, float)):
        if not math.isclose(exp, got, rel_tol=0, abs_tol=NUM_TOL):
            problems.append(f"{path}: {got!r} != {exp!r} (Δ={got - exp:.3e})")
        return problems
    if exp != got:
        problems.append(f"{path}: {got!r} != {exp!r}")
    return problems


def test_regression_snapshot():
    """Снимок совпадает с эталоном; при отсутствии — создаётся."""
    current = stripped(compute_all())

    existed = GOLDEN.exists()
    if not existed or os.getenv("REGRESSION_UPDATE") == "1":
        GOLDEN.parent.mkdir(parents=True, exist_ok=True)
        with open(GOLDEN, "w", encoding="utf-8") as f:
            json.dump(current, f, ensure_ascii=False, indent=1, sort_keys=True)
        if not existed:
            # Первый прогон: эталон создан — это успех, а не пропуск
            return
        return  # явная перезапись по REGRESSION_UPDATE=1

    with open(GOLDEN, encoding="utf-8") as f:
        expected = json.load(f)

    assert set(expected) == set(current), (
        f"набор кейсов изменился: +{set(current) - set(expected)} "
        f"-{set(expected) - set(current)}"
    )
    problems = []
    for name in CASES:
        problems += diff(expected[name[0]], current[name[0]], name[0])
    assert not problems, "регрессия:\n  " + "\n  ".join(problems[:40])


def test_regression_golden_is_stable():
    """Повторный расчёт даёт тот же снимок — эталон не «плывёт» сам по себе."""
    a = stripped(compute_all())
    b = stripped(compute_all())
    problems = diff(a, b)
    assert not problems, "недетерминированный расчёт:\n  " + "\n  ".join(problems[:20])


def test_golden_covers_key_quantities():
    """В эталоне реально есть планеты, дома, аспекты — тест не пустой."""
    with open(GOLDEN, encoding="utf-8") as f:
        golden = json.load(f)
    spb = golden["natal_spb_1990"]
    assert spb["timezone_offset_hours"] == 4.0
    assert len(spb["planets"]) == 11
    assert len(spb["houses"]) == 12
    assert spb["aspects"], "у контрольной карты нет аспектов"
    assert golden["natal_murmansk_polar"]["houses_system"] == "equal"
    assert golden["natal_no_time"]["houses"] == {}
    assert golden["compat_1990_1985"]["planet_aspects"]
    assert golden["transit_2026_11_29"]["transit_planets"]
