# tests/test_edge_cases.py
"""Границы и крайние случаи: полярные широты, полюса, экватор,
линия перемены дат, отсутствие времени, границы эфемерид.
"""

import pytest

from conftest import MAIN_PLANETS


# ---------- Полярные широты ----------

@pytest.mark.parametrize("city,lat,lon", [
    ("Мурманск", 68.97, 33.08),        # 68.97° — за полярным кругом
    ("Норильск", 69.35, 88.20),
    ("Салехард", 66.53, 66.61),        # чуть за кругом
    ("Хатанга", 71.98, 102.47),
    ("Тромсё", 69.65, 18.96),
])
def test_polar_latitudes_use_equal_houses(city, lat, lon):
    """Выше 66.5° Плацидус не определён → равные дома, без падения."""
    from app.core.calculations import calculate_natal_chart

    res = calculate_natal_chart(1990, 6, 21, 12, 0, "Europe/Moscow", lat, lon)
    assert res["houses_system"] == "equal", f"{city}: дома Плацидуса на полярной широте"
    assert len(res["houses"]) == 12
    assert res["ascendant"] is not None

    # Равные дома: каждый по 30°, первый = ASC
    houses = res["houses"]
    for i in range(1, 12):
        a = houses[f"house_{i}"]["longitude"]
        b = houses[f"house_{i + 1}"]["longitude"]
        assert abs((b - a) % 360 - 30.0) < 0.01, f"{city}: дом {i} не 30°"


@pytest.mark.parametrize("lat", [66.4, 66.5, 66.6])
def test_polar_boundary(lat):
    """Ровно на границе 66.5° поведение не скачет."""
    from app.core.calculations import calculate_natal_chart

    res = calculate_natal_chart(1990, 6, 21, 12, 0, "Europe/Moscow", lat, 30.0)
    assert len(res["houses"]) == 12
    assert res["houses_system"] in ("placidus", "equal")


# ---------- Экватор и южное полушарие ----------

@pytest.mark.parametrize("city,lat,lon", [
    ("Кейптаун", -33.92, 18.42),
    ("Буэнос-Айрес", -34.60, -58.38),
    ("Сидней", -33.87, 151.21),
    ("Кито", -0.18, -78.47),            # почти экватор
])
def test_southern_hemisphere(city, lat, lon):
    """Южное полушарие: дома считаются, ASC и MC есть."""
    from app.core.calculations import calculate_natal_chart

    res = calculate_natal_chart(1990, 6, 21, 12, 0, "UTC", lat, lon)
    assert len(res["houses"]) == 12, f"{city}: домов не 12"
    assert res["ascendant"] is not None
    assert res["mc"] is not None
    assert res["houses_system"] == "placidus", f"{city}: Плацидус работает на юге"


# ---------- Линия перемены дат ----------

def test_date_line_east():
    """Владивосток 03:00 — в UTC это предыдущие сутки 17:00."""
    from app.core.calculations import calculate_natal_chart

    res = calculate_natal_chart(2000, 1, 1, 3, 0, "Asia/Vladivostok", 43.12, 131.89)
    # 2000-01-01 03:00 +10 → 1999-12-31 17:00 UTC = JD 2451544.2083
    # Полночь 2000-01-01 00:00 UTC = JD 2451544.5
    assert res["julian_day_utc"] < 2451544.5, "переход через дату не учтён"
    assert res["datetime_local"].startswith("2000-01-01")


def test_date_line_west():
    """Гонолулу -10: полдень местного = 22:00 UTC того же дня."""
    from app.core.calculations import calculate_natal_chart

    res = calculate_natal_chart(2000, 1, 1, 12, 0, "Pacific/Honolulu", 21.31, -157.86)
    assert res["timezone_offset_hours"] == -10.0
    assert len(res["houses"]) == 12


# ---------- Без времени рождения ----------

def test_no_birth_time():
    """Без времени: планеты есть, домов и ASC нет."""
    from app.core.calculations import calculate_natal_chart

    res = calculate_natal_chart(1990, 5, 15, None, None, "Europe/Moscow", 59.93, 30.31)
    assert res["time_known"] is False
    assert res["houses"] == {}
    assert res["ascendant"] is None
    assert res["mc"] is None
    assert len(res["planets"]) == 11, "должно быть 10 планет + Лилит/Хирон"


def test_no_time_only_hour_given():
    """Указан час, но не минута — считается неизвестным временем."""
    from app.core.calculations import calculate_natal_chart

    res = calculate_natal_chart(1990, 5, 15, 14, None, "Europe/Moscow", 59.93, 30.31)
    assert res["time_known"] is False


# ---------- Полночь и полдень ----------

@pytest.mark.parametrize("hh,mm", [(0, 0), (23, 59), (12, 0)])
def test_extreme_times_of_day(hh, mm):
    """Полночь, последняя минута суток, полдень — считаются без сюрпризов."""
    from app.core.calculations import calculate_natal_chart

    res = calculate_natal_chart(1990, 5, 15, hh, mm, "Europe/Moscow", 59.93, 30.31)
    assert res["time_known"] is True
    assert len(res["houses"]) == 12
    for name in ["Солнце", "Луна"]:
        assert 0 <= res["planets"][name]["longitude"] < 360


def test_midnight_rolls_to_previous_utc_day():
    """00:30 МСК = 20:30 UTC предыдущего дня."""
    from app.core.calculations import calculate_natal_chart

    res = calculate_natal_chart(1990, 5, 15, 0, 30, "Europe/Moscow", 59.93, 30.31)
    assert res["datetime_local"].startswith("1990-05-15")
    # Смещение 4 часа → 14 мая 20:30 UTC = JD 2448026.3542
    # Полдень 15 мая = 2448026.9375 → наше значение должно быть меньше на ~0.58 суток
    assert abs(res["julian_day_utc"] - 2448026.3541666665) < 1e-6


# ---------- Границы эфемерид ----------

@pytest.mark.parametrize("year", [1900, 1950, 2000, 2026, 2100])
def test_ephemeris_year_range(year):
    """Мосхиер покрывает 1800–2399, крайние годы не падают."""
    from app.core.calculations import calculate_natal_chart

    res = calculate_natal_chart(year, 6, 15, 12, 0, "UTC", 55.75, 37.62)
    assert len(res["planets"]) == 11
    assert res["planets"]["Солнце"]["longitude"] > 0


# ---------- Ретроградные планеты ----------

def test_retrograde_flag_consistent():
    """Флаг retrograde совпадает со знаком скорости."""
    from app.core.calculations import calculate_natal_chart

    res = calculate_natal_chart(2024, 1, 15, 12, 0, "UTC", 55.75, 37.62)
    for name, p in res["planets"].items():
        assert p["retrograde"] == (p["speed"] < 0), f"{name}: флаг ретро не совпал со скоростью"


def test_mercury_retrograde_known_periods():
    """Проверка известных периодов ретроградности Меркурия."""
    from app.core.calculations import calculate_natal_chart

    # Ретроградный: 1–25 апреля 2024 включительно
    retro = calculate_natal_chart(2024, 4, 10, 12, 0, "UTC", 55.75, 37.62)
    assert retro["planets"]["Меркурий"]["retrograde"] is True, "10.04.2024 Меркурий ретрограден"

    # Директный: 15 января 2024
    direct = calculate_natal_chart(2024, 1, 15, 12, 0, "UTC", 55.75, 37.62)
    assert direct["planets"]["Меркурий"]["retrograde"] is False, "15.01.2024 Меркурий директен"

    # Ретроградный: 15 декабря 2023 (период 13.12.2023–01.01.2024)
    retro2 = calculate_natal_chart(2023, 12, 20, 12, 0, "UTC", 55.75, 37.62)
    assert retro2["planets"]["Меркурий"]["retrograde"] is True
