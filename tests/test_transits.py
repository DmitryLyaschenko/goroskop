# tests/test_transits.py
"""Транзиты и прогнозы: calculate_transits / calculate_period_forecast /
calculate_sky_today.

Ключевая идея: транзитные позиции обязаны совпадать с прямым swe.calc_ut
на тот же UTC-момент, а повторный расчёт — с первым бит-в-бит.
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
import swisseph as swe

from conftest import TOL, assert_close, MAIN_PLANETS

FLAGS = swe.FLG_MOSEPH | swe.FLG_SPEED


@pytest.fixture(scope="module")
def natal():
    from app.core.calculations import calculate_natal_chart
    return calculate_natal_chart(1990, 5, 15, 14, 30, "Europe/Moscow", 59.93, 30.31)


# ---------- calculate_transits ----------

def test_transit_positions_match_reference(natal):
    """Транзитные планеты == прямой swe.calc_ut на 2026-11-29 12:00 (UTC, как в коде)."""
    from app.core.calculations import calculate_transits
    tr = calculate_transits(natal, 2026, 11, 29, 12.0, 0.0)
    jd = swe.julday(2026, 11, 29, 12.0)
    assert abs(tr["julian_day"] - jd) < 1e-9

    for pid, name in MAIN_PLANETS:
        ref = swe.calc_ut(jd, pid, FLAGS)
        got = tr["transit_planets"][name]
        assert_close(got["longitude"], ref[0][0], TOL, f"транзит {name}")
        assert got["retrograde"] == (ref[0][3] < 0), f"{name}: флаг ретро разошёлся"


def test_transit_deterministic(natal):
    """Один и тот же момент → одинаковый результат бит-в-бит."""
    from app.core.calculations import calculate_transits
    a = calculate_transits(natal, 2026, 11, 29, 12.0, 0.0)
    b = calculate_transits(natal, 2026, 11, 29, 12.0, 0.0)
    assert a == b


def test_transit_changes_with_date(natal):
    """Разные даты — разные положения (проверка, что дата реально участвует).

    Через год Солнце возвращается почти туда же (~0.25° разницы из-за
    нецелого числа суток в году), поэтому берём сдвиг на 3 месяца.
    """
    from app.core.calculations import calculate_transits
    a = calculate_transits(natal, 2026, 11, 29, 12.0, 0.0)
    b = calculate_transits(natal, 2027, 2, 28, 12.0, 0.0)
    d = abs(a["transit_planets"]["Солнце"]["longitude"] -
            b["transit_planets"]["Солнце"]["longitude"])
    assert min(d % 360, 360 - d % 360) > 45, "Солнце почти не сдвинулось — дата игнорируется"


def test_transit_aspects_consistent(natal):
    """Аспекты к натальной карте: орб в пределах (3° для светил транзита, иначе 2°),
    пары «транзитная планета × натальная планета» не повторяются внутри одного угла."""
    from app.core.calculations import calculate_transits
    tr = calculate_transits(natal, 2026, 11, 29, 12.0, 0.0)
    angles = {0: "соединение", 60: "секстиль", 90: "квадрат",
              120: "трин", 150: "квиконс", 180: "оппозиция"}
    seen = set()
    for asp in tr["aspects_to_natal"]:
        t = asp["transit_planet"]
        limit = 3.0 if t in ("Солнце", "Луна") else 2.0
        assert asp["orb"] <= limit + 1e-9, f"{t}/{asp['natal_planet']}: орб {asp['orb']}"
        assert angles[asp["angle"]] == asp["aspect_name"]
        key = (t, asp["natal_planet"])
        assert key not in seen, f"у пары {key} два аспекта одновременно"
        seen.add(key)
        # exact_angle — реальный угол к натальной планете
        real = abs(tr["transit_planets"][t]["longitude"] -
                   natal["planets"][asp["natal_planet"]]["longitude"]) % 360
        if real > 180:
            real = 360 - real
        assert abs(asp["exact_angle"] - real) < 1e-9


def test_transit_all_natal_planets_covered(natal):
    """Аспекты считаются ко ВСЕМ натальным планетам: результаты по каждой присутствуют."""
    from app.core.calculations import calculate_transits
    tr = calculate_transits(natal, 2026, 11, 29, 12.0, 0.0)
    covered = {a["natal_planet"] for a in tr["aspects_to_natal"]}
    # На 10 транзитных планет хотя бы половина натальных должна получать аспекты
    assert len(covered) >= 5, f"покрыто мало натальных планет: {covered}"


# ---------- calculate_period_forecast ----------

@pytest.mark.parametrize("days", [1, 7, 30])
def test_forecast_periods(natal, days):
    """'today'/'week'/'month' (1/7/30 дней) — непротиворечивый период и данные."""
    from app.core.calculations import calculate_period_forecast
    p = calculate_period_forecast(natal, 2026, 11, 29, days)
    start = datetime(2026, 11, 29)
    end = start + timedelta(days=days - 1)
    assert p["days"] == days
    assert p["start"] == start.strftime("%d.%m.%Y")
    assert p["end"] == end.strftime("%d.%m.%Y")
    # Позиции периода включают все планеты и Лунный узел (11 позиций)
    expect = {n for _, n in MAIN_PLANETS} | {"Сев.узел"}
    assert set(p["planets_start"]) == set(p["planets_end"]) == expect
    assert isinstance(p["aspects"], list)


def test_forecast_deterministic(natal):
    """Две одинаковые даты — бит-в-бит одинаковый результат."""
    from app.core.calculations import calculate_period_forecast
    a = calculate_period_forecast(natal, 2026, 11, 29, 7)
    b = calculate_period_forecast(natal, 2026, 11, 29, 7)
    assert a == b


def psign(lon):
    """'7°16\' Стрелец' — независимый формат долготы для сверки."""
    signs = ["Овен", "Телец", "Близнецы", "Рак", "Лев", "Дева",
             "Весы", "Скорпион", "Стрелец", "Козерог", "Водолей", "Рыбы"]
    lon %= 360
    d = int(lon % 30)
    m = int((lon % 30 - d) * 60)
    return f"{d}\u00b0{m:02d}' {signs[int(lon // 30)]}"


def test_forecast_positions_match_reference(natal):
    """Позиции на начало/конец периода == прямой расчёт swe на полдень этих дат."""
    from app.core.calculations import calculate_period_forecast
    p = calculate_period_forecast(natal, 2026, 11, 29, 7)
    for dt, key in [(datetime(2026, 11, 29), "planets_start"),
                    (datetime(2026, 12, 5), "planets_end")]:
        jd = swe.julday(dt.year, dt.month, dt.day, 12.0)
        for pid, name in MAIN_PLANETS:
            ref = swe.calc_ut(jd, pid, FLAGS)
            got = p[key][name]
            # Те же градусы·минуты и тот же знак, что даёт прямой расчёт
            assert got["longitude_str"] == psign(ref[0][0]), (
                f"{key}/{name}: {got['longitude_str']} != {psign(ref[0][0])}"
            )
            assert got["retrograde"] == (ref[0][3] < 0), f"{key}/{name}: ретро разошлось"


def test_forecast_aspects_inside_period(natal):
    """Даты аспектов лежат внутри периода, пары (транзит, натал, аспект) уникальны."""
    from app.core.calculations import calculate_period_forecast
    p = calculate_period_forecast(natal, 2026, 11, 29, 30)
    start = datetime(2026, 11, 29)
    end = datetime(2026, 12, 28)
    keys = set()
    for a in p["aspects"]:
        dd, mm = (int(x) for x in a["date"].split("."))
        day = datetime(2026, mm, dd)
        assert start <= day <= end, f"аспект {a} вне периода"
        key = (a["transit_planet"], a["natal_planet"], a["aspect_name"])
        assert key not in keys, f"дубль аспекта {key}"
        keys.add(key)


def test_forecast_longer_period_not_fewer_aspects(natal):
    """Месяц покрывает не меньше аспектов, чем неделя (дедуп не теряет найденное)."""
    from app.core.calculations import calculate_period_forecast
    week = calculate_period_forecast(natal, 2026, 11, 29, 7)
    month = calculate_period_forecast(natal, 2026, 11, 29, 30)
    wk = {(a["transit_planet"], a["natal_planet"], a["aspect_name"]) for a in week["aspects"]}
    mo = {(a["transit_planet"], a["natal_planet"], a["aspect_name"]) for a in month["aspects"]}
    assert wk <= mo, f"месячный прогноз потерял аспекты недели: {wk - mo}"


# ---------- calculate_sky_today ----------

def test_sky_today_twice_in_a_row_stable():
    """Два вызова подряд: планеты и фаза Луны идентичны (меняется только «сейчас»)."""
    from app.core.calculations import calculate_sky_today
    a = calculate_sky_today(55.75, 37.62)
    b = calculate_sky_today(55.75, 37.62)
    assert a["planets"] == b["planets"], "планеты разошлись между двумя вызовами"
    assert a["moon_phase"] == b["moon_phase"]
    assert len(a["planets"]) == 11


def test_sky_today_matches_now():
    """Позиции «неба сегодня» совпадают с прямым расчётом на текущий UTC-момент."""
    from app.core.calculations import calculate_sky_today
    sky = calculate_sky_today(55.75, 37.62)
    # Допуск: расчёт мог случиться на секунду позже захвата времени
    now = datetime.now().timestamp()
    jd = sky["julian_day"]
    y, m, d, h = swe.revjul(jd)
    dt = datetime(y, m, d, tzinfo=ZoneInfo("UTC")) + timedelta(hours=h)
    assert abs(dt.timestamp() - now) < 120, "JD не соответствует текущему моменту"
    for pid, name in MAIN_PLANETS:
        ref = swe.calc_ut(jd, pid, FLAGS)
        assert_close(sky["planets"][name]["longitude"], ref[0][0], TOL, name)


def test_moon_phase_geometry():
    """Фаза Луны соответствует углу Луна−Солнце и освещённость 0..100."""
    from app.core.calculations import calculate_sky_today
    sky = calculate_sky_today()
    sun = sky["planets"]["Солнце"]["longitude"]
    moon = sky["planets"]["Луна"]["longitude"]
    expect_angle = (moon - sun) % 360
    assert abs(sky["moon_phase"]["angle"] - expect_angle) < 1e-9
    assert 0 <= sky["moon_phase"]["illumination"] <= 100
    name = sky["moon_phase"]["name"]
    if expect_angle < 45 or expect_angle > 315:
        assert name == "Новолуние"
    elif expect_angle < 135:
        assert name == "Растущая Луна"
    elif expect_angle < 225:
        assert name == "Полнолуние"
    else:
        assert name == "Убывающая Луна"
