# tests/conftest.py
"""Общие фикстуры и утилиты для проверки расчётов.

Принцип: эталоны берём из pyswisseph напрямую, минуя наш код.
Если наш код и эталон сходятся — расчёт верный. Если нет — виноват код.
"""

import json
import os
import sys
from pathlib import Path

import pytest
import swisseph as swe

sys.path.insert(0, "/app")

from app.core.calculations import (  # noqa: E402
    calculate_natal_chart,
    generate_chart_svg,
)

FIXTURES = Path(__file__).parent / "fixtures"

# Солнце, Луна, Меркурий…Плутон — 0..9
MAIN_PLANETS = [
    (0, "Солнце"), (1, "Луна"), (2, "Меркурий"), (3, "Венера"), (4, "Марс"),
    (5, "Юпитер"), (6, "Сатурн"), (7, "Уран"), (8, "Нептун"), (9, "Плутон"),
]

# Допуск сверки: 1 угловая минута = 1/60 градуса.
# Эфемериды Мосхиера дают расхождение ~0.001° с DE431, этого хватает.
TOL = 1.0 / 60.0


def reference_positions(year, month, day, hour_ut, minute_ut=0):
    """Позиции планет по pyswisseph БЕЗ нашего кода. Возвращает {имя: (lon, speed)}."""
    jd = swe.julday(year, month, day, hour_ut + minute_ut / 60.0)
    out = {}
    for pid, name in MAIN_PLANETS:
        r = swe.calc_ut(jd, pid, swe.FLG_MOSEPH | swe.FLG_SPEED)
        out[name] = (r[0][0], r[0][3])
    return out, jd


def angle_diff(a, b):
    """Минимальная разница углов с учётом перехода через 360°."""
    d = abs(a - b) % 360.0
    return min(d, 360.0 - d)


def assert_close(actual, expected, tol=TOL, label=""):
    d = angle_diff(actual, expected)
    assert d <= tol, f"{label}: расхождение {d * 60:.2f}' > {tol * 60:.0f}' ({actual} vs {expected})"


@pytest.fixture
def moscow_1990():
    """Контрольная карта: 1990-05-15 14:30 МСК, СПб."""
    return calculate_natal_chart(1990, 5, 15, 14, 30, "Europe/Moscow", 59.93, 30.31)


@pytest.fixture
def fixture_cards():
    """Все карты из fixtures/cards.json."""
    with open(FIXTURES / "cards.json", encoding="utf-8") as f:
        return json.load(f)
