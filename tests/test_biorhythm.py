"""
Тесты биоритмов.

Эталон считается вручную по формуле sin(2π·дни/период) — мимо нашего кода.
Если наш код и формула расходятся, виноват код.
"""

from datetime import date, timedelta
import math

import pytest

from app.core.biorhythm import (
    CYCLES,
    calculate_biorhythm,
    value_for,
    is_critical,
    level_for,
    days_alive,
)

BIRTH = date(1990, 5, 15)


def test_cycles_periods():
    """Периоды классические: 23, 28, 33."""
    assert [p for _, _, p in CYCLES] == [23, 28, 33]


def test_zero_on_birthday():
    """В день рождения все циклы в нуле."""
    for _, _, period in CYCLES:
        assert value_for(0, period) == 0.0


def test_max_at_quarter():
    """Четверть периода — максимум (+100)."""
    assert value_for(23 / 4, 23) == pytest.approx(100.0, abs=0.1)
    assert value_for(28 / 4, 28) == pytest.approx(100.0, abs=0.1)
    assert value_for(33 / 4, 33) == pytest.approx(100.0, abs=0.1)


def test_min_at_three_quarters():
    """Три четверти периода — минимум (−100)."""
    assert value_for(23 * 0.75, 23) == pytest.approx(-100.0, abs=0.1)
    assert value_for(28 * 0.75, 28) == pytest.approx(-100.0, abs=0.1)


def test_value_in_range():
    """Значение всегда в пределах −100…+100 на любом дне."""
    for _, _, period in CYCLES:
        for d in range(0, 200):
            v = value_for(d, period)
            assert -100.0 <= v <= 100.0


def test_reference_point():
    """
    Контрольная точка, посчитанная вручную:
    13353 дня, физический цикл 23 → sin(2π·13353/23) = −39.8%.
    """
    v = value_for(13353, 23)
    expected = round(100 * math.sin(2 * math.pi * 13353 / 23), 1)
    assert v == expected
    assert v == pytest.approx(-39.8, abs=0.1)


def test_days_alive():
    assert days_alive(date(2020, 1, 1), date(2020, 1, 1)) == 0
    assert days_alive(date(2020, 1, 1), date(2020, 1, 2)) == 1
    assert days_alive(date(2019, 12, 31), date(2020, 1, 1)) == 1


def test_critical_at_start_and_half():
    """Критические дни — начало цикла и его середина."""
    for _, _, period in CYCLES:
        assert is_critical(0, period)
        assert is_critical(period // 2, period)
        assert is_critical(period, period)
        assert not is_critical(1, period)
        assert not is_critical(period // 4, period)


def test_level_boundaries():
    assert level_for(70) == "high"
    assert level_for(69.9) == "mid"
    assert level_for(-70) == "low"
    assert level_for(0) == "mid"
    # Критический день перекрывает значение
    assert level_for(100, critical=True) == "critical"


def test_calculate_structure():
    r = calculate_biorhythm(BIRTH, date(2026, 12, 5), 14)
    assert r["birth_date"] == "1990-05-15"
    assert r["target_date"] == "2026-12-05"
    assert r["days_alive"] == days_alive(BIRTH, date(2026, 12, 5))
    assert len(r["cycles"]) == 3
    assert set(r["chart"]) == {"physical", "emotional", "intellectual"}
    assert r["method_note"] and "научного" in r["method_note"]


def test_cycle_row_fields():
    r = calculate_biorhythm(BIRTH, date(2026, 12, 5), 3)
    for c in r["cycles"]:
        for field in ("key", "name", "period", "value", "level", "critical",
                      "day_in_cycle", "phase_degrees", "text", "how"):
            assert field in c, field
        assert c["text"], f"{c['key']}: пустой текст"
        assert c["how"]
        assert 1 <= c["day_in_cycle"] <= c["period"]
        assert 0 <= c["phase_degrees"] < 360


def test_chart_points_count():
    r = calculate_biorhythm(BIRTH, date(2026, 12, 5), 14)
    for key, row in r["chart"].items():
        assert len(row) == 15, key
        dates = [p["date"] for p in row]
        assert dates[0] == "2026-12-05"
        assert dates[-1] == (date(2026, 12, 5) + timedelta(days=14)).isoformat()
        # значения совпадают с формулой
        for p in row:
            period = dict((k, per) for k, _, per in [(c[0], c[1], c[2]) for c in CYCLES])[key]
            assert p["value"] == value_for(p["days"], period)


def test_chart_values_match_cycles_today():
    """Первая точка графика равна значению в блоке cycles."""
    r = calculate_biorhythm(BIRTH, date(2026, 12, 5), 7)
    for c in r["cycles"]:
        assert r["chart"][c["key"]][0]["value"] == c["value"]


def test_critical_days_listed():
    r = calculate_biorhythm(BIRTH, date(2026, 12, 5), 30)
    assert r["critical_days"], "за 30 дней критический день должен найтись"
    target = date(2026, 12, 5)
    horizon = (target + timedelta(days=30)).isoformat()
    for d in r["critical_days"]:
        assert d["cycles"], "день без указания цикла"
        # критические дни лежат в окне графика, а не только в текущем месяце
        assert d["date"] <= horizon


def test_birthday_today():
    """Если сегодня день рождения — все циклы в нуле и все критические."""
    r = calculate_biorhythm(BIRTH, BIRTH, 0)
    assert r["days_alive"] == 0
    for c in r["cycles"]:
        assert c["value"] == 0.0
        assert c["critical"] is True


def test_future_birth_rejected():
    with pytest.raises(ValueError):
        calculate_biorhythm(date(2030, 1, 1), date(2026, 12, 5))


def test_summary_not_empty():
    r = calculate_biorhythm(BIRTH, date(2026, 12, 5), 0)
    assert r["summary"].endswith(".")
    assert len(r["summary"]) > 20
