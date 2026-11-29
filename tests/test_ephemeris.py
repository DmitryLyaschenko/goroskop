# tests/test_ephemeris.py
"""Сверка расчётов с эталоном pyswisseph.

Эталон считается напрямую через swe.calc_ut, без участия нашего кода.
Если тест падает — расхождение в нашем расчёте, а не в эфемеридах.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
import swisseph as swe

from conftest import TOL, angle_diff, assert_close, MAIN_PLANETS


def _utc_params(card):
    """Возвращает (год, месяц, день, час_UTC) из эталонной карты."""
    y, m, d = card["date"]
    if card["time"]:
        hh, mm = card["time"]
        local = datetime(y, m, d, hh, mm, tzinfo=ZoneInfo(card["tz"]))
        off = local.utcoffset().total_seconds() / 3600
        utc_h = hh + mm / 60.0 - off
        # Перенос через сутки (Владивосток 03:00 +10 → предыдущий день 17:00 UTC)
        jd = swe.julday(y, m, d, utc_h)
        back = swe.revjul(jd)
        return back[0], back[1], back[2], back[3]
    return y, m, d, 9.0  # полдень МСК


@pytest.mark.parametrize("card_id", [
    "spb_1990", "msk_1985", "murmansk", "vladivostok", "cape_town",
])
def test_planets_match_swisseph(card_id, fixture_cards):
    """Все 10 планет совпадают с эталоном в пределах 1 угловой минуты."""
    card = next(c for c in fixture_cards if c["id"] == card_id)
    y, m, d, utc_h = _utc_params(card)

    jd = swe.julday(y, m, d, utc_h)
    # Сверяем, что мы правильно поняли момент времени
    assert abs(jd - card["jd_ut"]) < 1e-6, f"JD не совпал: {jd} vs {card['jd_ut']}"

    for pid, name in MAIN_PLANETS:
        r = swe.calc_ut(jd, pid, swe.FLG_MOSEPH | swe.FLG_SPEED)
        ref_lon, ref_speed = r[0][0], r[0][3]
        exp = card["planets"][name]
        assert_close(exp["lon"], ref_lon, TOL, f"{card_id}/{name}")

        # Скорость: ретроградность должна совпадать по знаку
        assert (exp["speed"] < 0) == (ref_speed < 0), f"{card_id}/{name}: ретроградность разошлась"


def test_our_code_matches_reference(fixture_cards):
    """Наш calculate_natal_chart даёт те же планеты, что эталон."""
    from app.core.calculations import calculate_natal_chart

    card = next(c for c in fixture_cards if c["id"] == "spb_1990")
    y, m, d = card["date"]
    hh, mm = card["time"]
    res = calculate_natal_chart(y, m, d, hh, mm, card["tz"], card["lat"], card["lon"])

    assert res["time_known"] is True
    assert abs(res["julian_day_utc"] - card["jd_ut"]) < 1e-6, (
        f"JD нашего кода {res['julian_day_utc']} != эталон {card['jd_ut']}"
    )

    for _, name in MAIN_PLANETS:
        got = res["planets"][name]["longitude"]
        exp = card["planets"][name]["lon"]
        assert_close(got, exp, TOL, f"наш код/{name}")


def test_no_ephemeris_files_needed():
    """FLG_MOSEPH работает без файлов .se1 — проверить, что не упадёт."""
    jd = swe.julday(2020, 1, 1, 12.0)
    r = swe.calc_ut(jd, swe.SUN, swe.FLG_MOSEPH)
    assert 279 < r[0][0] < 282, "Солнце 2020-01-01 должно быть ~280.5° Козерога"


def test_asc_mc_present_for_known_time(moscow_1990):
    """При известном времени ASC и MC рассчитаны и в разумных пределах."""
    asc = moscow_1990["ascendant"]["longitude"]
    mc = moscow_1990["mc"]["longitude"]
    assert 0 <= asc < 360
    assert 0 <= mc < 360
    # MC всегда впереди ASC на 0..180° по эклиптике в средних широтах
    assert 0 < (asc - mc) % 360 < 180


def test_houses_12_and_asc_matches_first_cusp(moscow_1990):
    """ASC должен совпадать с куспидом первого дома."""
    houses = moscow_1990["houses"]
    assert len(houses) == 12
    cusp1 = houses["house_1"]["longitude"]
    assert_close(cusp1, moscow_1990["ascendant"]["longitude"], TOL, "ASC vs куспид 1")


def test_houses_ordered(moscow_1990):
    """Куспиды идут по возрастанию долготы с переходом через 0° (по Плацидусу)."""
    houses = moscow_1990["houses"]
    cusps = [houses[f"house_{i}"]["longitude"] for i in range(1, 13)]
    total = sum((cusps[i + 1] - cusps[i]) % 360 for i in range(11))
    total += (cusps[0] - cusps[11]) % 360
    # Сумма всех 12 дуг должна дать ровно 360°
    assert abs(total - 360) < 0.01, f"сумма дуг домов {total:.3f} != 360"


def test_planet_house_assignment(moscow_1990):
    """Планета отнесена к тому дому, в чьём интервале лежит её долгота."""
    houses = moscow_1990["houses"]
    cusps = [houses[f"house_{i}"]["longitude"] for i in range(1, 13)]

    def house_of(lon):
        for i in range(12):
            start = cusps[i]
            end = cusps[(i + 1) % 12]
            span = (end - start) % 360
            if (lon - start) % 360 <= span:
                return i + 1
        return None

    for name, p in moscow_1990["planets"].items():
        expected = house_of(p["longitude"])
        assert p["house"] == expected, f"{name}: дом {p['house']}, ожидался {expected}"
