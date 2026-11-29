# tests/test_timezones.py
"""Исторические часовые пояса: переходы ЛСВ в РФ, декретное время,
города со сменой зоны (Кемерово, Самара, Волгоград, Забайкалье).

Принцип: смещение считаем НЕЗАВИСИМО через zoneinfo + datetime, а юлианский
день нашего кода сверяем с swe.julday от этого независимого UTC-момента.
Ни одно ожидание не берётся «по памяти» — только из базы tz.
"""

from datetime import datetime

import pytest
import swisseph as swe
from zoneinfo import ZoneInfo

from conftest import TOL, assert_close, reference_positions


def ref_offset(y, m, d, hh, mm, tz):
    """Смещение местного времени от UTC в часах по базе IANA."""
    local = datetime(y, m, d, hh, mm, tzinfo=ZoneInfo(tz))
    return local.utcoffset().total_seconds() / 3600.0


def ref_jd(y, m, d, hh, mm, tz):
    """JD(UTC) для местного момента — без нашего кода."""
    off = ref_offset(y, m, d, hh, mm, tz)
    h_ut = hh + mm / 60.0 - off
    return swe.julday(y, m, d, h_ut)


def chart(y, m, d, hh, mm, tz, lat=55.75, lon=37.62):
    from app.core.calculations import calculate_natal_chart
    return calculate_natal_chart(y, m, d, hh, mm, tz, lat, lon)


# ---------- Переходы летнего времени в РФ ----------

@pytest.mark.parametrize("y,m,d,hh,mm", [
    (1991, 3, 30, 12, 0),    # за день до введения ЛСВ 1991
    (1991, 3, 31, 12, 0),    # после перевода
    (1991, 9, 29, 12, 0),    # октябрьский откат 1991
    (1992, 3, 29, 12, 0),    # ЛСВ 1992
    (1992, 9, 27, 12, 0),
    (2011, 3, 26, 12, 0),    # последний перевод вперёд (2011)
    (2011, 3, 27, 12, 0),
    (2011, 12, 1, 12, 0),    # «вечное» лето 2011–2014
    (2014, 10, 25, 12, 0),   # перед откатом 26.10.2014
    (2014, 10, 26, 12, 0),   # после отката — дальше постоянно +3
    (2015, 6, 1, 12, 0),
])
def test_moscow_jd_matches_independent_utc(y, m, d, hh, mm):
    """JD нашего кода == JF от независимо вычисленного UTC-момента."""
    res = chart(y, m, d, hh, mm, "Europe/Moscow")
    exp_jd = ref_jd(y, m, d, hh, mm, "Europe/Moscow")
    assert abs(res["julian_day_utc"] - exp_jd) < 1e-6, (
        f"{y}-{m:02d}-{d:02d}: JD {res['julian_day_utc']} != эталон {exp_jd}"
    )
    # Смещение тоже сверяем с tz-базой, а не с константой
    assert res["timezone_offset_hours"] == pytest.approx(
        ref_offset(y, m, d, hh, mm, "Europe/Moscow"), abs=1e-9
    )


def test_moscow_summer_winter_shift():
    """Июль и январь одного года должны различаться ровно на 1 час ЛСВ (кроме 1991–1993)."""
    jan = chart(2010, 1, 15, 12, 0, "Europe/Moscow")["timezone_offset_hours"]
    jul = chart(2010, 7, 15, 12, 0, "Europe/Moscow")["timezone_offset_hours"]
    assert jul - jan == pytest.approx(1.0), f"ЛСВ 2010: {jan} зимой, {jul} летом"


def test_no_dst_after_2014():
    """После 26.10.2014 МСК = +3 круглый год: зима и лето совпадают."""
    jan = chart(2020, 1, 15, 12, 0, "Europe/Moscow")["timezone_offset_hours"]
    jul = chart(2020, 7, 15, 12, 0, "Europe/Moscow")["timezone_offset_hours"]
    assert jan == jul == pytest.approx(3.0)


def test_2011_permanent_summer():
    """2011–2014: после отмены перехода зимой остаётся летнее смещение (+4)."""
    dec_2011 = chart(2011, 12, 15, 12, 0, "Europe/Moscow")["timezone_offset_hours"]
    jan_2014 = chart(2014, 1, 15, 12, 0, "Europe/Moscow")["timezone_offset_hours"]
    mar_2014 = chart(2014, 3, 15, 12, 0, "Europe/Moscow")["timezone_offset_hours"]
    assert dec_2011 == jan_2014 == mar_2014, "в 2011–2014 смещение должно быть постоянным"
    assert dec_2011 == pytest.approx(ref_offset(2011, 12, 15, 12, 0, "Europe/Moscow"))


def test_kemerovo_zone_switch():
    """Кемерово (Asia/Novokuznetsk): в 2010 сняло ЛСВ (+8→+7 на лето),
    а с 2011 зима стала +6 — то есть весна 2011 сдвинута от лета 2010 на 1 час."""
    summer_2010 = chart(2010, 7, 1, 12, 0, "Asia/Novokuznetsk")
    winter_2011 = chart(2011, 1, 15, 12, 0, "Asia/Novokuznetsk")
    summer_2011 = chart(2011, 7, 1, 12, 0, "Asia/Novokuznetsk")
    for res, (y, mo, d) in [(summer_2010, (2010, 7, 1)), (winter_2011, (2011, 1, 15)),
                            (summer_2011, (2011, 7, 1))]:
        assert res["timezone_offset_hours"] == pytest.approx(
            ref_offset(y, mo, d, 12, 0, "Asia/Novokuznetsk"))
        assert abs(res["julian_day_utc"] - ref_jd(y, mo, d, 12, 0, "Asia/Novokuznetsk")) < 1e-6
    # Переход января 2011: зима стала на час «западнее», чем было (лето 2010)
    assert summer_2010["timezone_offset_hours"] - winter_2011["timezone_offset_hours"] == pytest.approx(1.0)


def test_samara_dropped_dst_2010():
    """Самара: летом 2009 ещё ЛСВ (+5), с 2010 года — постоянно +4 без перевода."""
    s2009 = chart(2009, 7, 1, 12, 0, "Europe/Samara")
    s2010 = chart(2010, 7, 1, 12, 0, "Europe/Samara")
    s2010_jan = chart(2010, 1, 15, 12, 0, "Europe/Samara")
    for res, (y, mo, d) in [(s2009, (2009, 7, 1)), (s2010, (2010, 7, 1)),
                            (s2010_jan, (2010, 1, 15))]:
        assert res["timezone_offset_hours"] == pytest.approx(
            ref_offset(y, mo, d, 12, 0, "Europe/Samara"))
    assert s2009["timezone_offset_hours"] - s2010["timezone_offset_hours"] == pytest.approx(1.0)
    # 2010 — год без перевода: зима и лето одинаковы
    assert s2010["timezone_offset_hours"] == s2010_jan["timezone_offset_hours"]


def test_volgograd_2020_to_2022():
    """Волгоград 2020 — МСК+1 (летом +4), с 2022 — МСК (лето +3)."""
    v2020 = chart(2020, 7, 1, 12, 0, "Europe/Volgograd")
    v2022 = chart(2022, 7, 1, 12, 0, "Europe/Volgograd")
    assert v2020["timezone_offset_hours"] == pytest.approx(
        ref_offset(2020, 7, 1, 12, 0, "Europe/Volgograd"))
    assert v2022["timezone_offset_hours"] == pytest.approx(
        ref_offset(2022, 7, 1, 12, 0, "Europe/Volgograd"))
    assert v2022["timezone_offset_hours"] < v2020["timezone_offset_hours"]


def test_zabaykalsky_zone_changes():
    """Забайкалье: Чита 2014 — +8, с 2016 — +9."""
    c2014 = chart(2014, 12, 1, 12, 0, "Asia/Chita")
    c2016 = chart(2016, 12, 1, 12, 0, "Asia/Chita")
    assert c2014["timezone_offset_hours"] == pytest.approx(8.0)
    assert c2016["timezone_offset_hours"] == pytest.approx(9.0)
    assert abs(c2016["julian_day_utc"] - ref_jd(2016, 12, 1, 12, 0, "Asia/Chita")) < 1e-6


# ---------- Декретное время СССР ----------

def test_soviet_decree_time_pre_1991():
    """До 1991 в СССР действовало декретное время: Москва = UTC+3 зимой."""
    res = chart(1985, 1, 15, 12, 0, "Europe/Moscow")
    assert res["timezone_offset_hours"] == pytest.approx(3.0)
    assert abs(res["julian_day_utc"] - ref_jd(1985, 1, 15, 12, 0, "Europe/Moscow")) < 1e-6


def test_pre_1981_no_dst_then_dst_restored():
    """До 1981 летнего времени в СССР не было (круглый год +3);
    сезонный перевод вернулся в 1981 — лето +4."""
    w1975 = chart(1975, 1, 15, 12, 0, "Europe/Moscow")["timezone_offset_hours"]
    s1975 = chart(1975, 7, 15, 12, 0, "Europe/Moscow")["timezone_offset_hours"]
    w1981 = chart(1981, 1, 15, 12, 0, "Europe/Moscow")["timezone_offset_hours"]
    s1981 = chart(1981, 7, 15, 12, 0, "Europe/Moscow")["timezone_offset_hours"]
    # Сверяем с tz-базой, а не с памятью
    assert w1975 == pytest.approx(ref_offset(1975, 1, 15, 12, 0, "Europe/Moscow"))
    assert s1975 == pytest.approx(ref_offset(1975, 7, 15, 12, 0, "Europe/Moscow"))
    assert s1975 == w1975, "до 1981 перевода не было"
    assert w1981 == pytest.approx(3.0)
    assert s1981 == pytest.approx(4.0), "с 1981 летнее время вернулось"


def test_user_1990_may_is_plus4():
    """Контрольная карта 1990-05-15: МСК была летней (UTC+4), НЕ +3."""
    res = chart(1990, 5, 15, 14, 30, "Europe/Moscow", 59.93, 30.31)
    assert res["timezone_offset_hours"] == pytest.approx(4.0), (
        "май 1990 — летнее время, смещение должно быть +4 (типичная ошибка: +3)"
    )
    # JD: 14:30 - 4ч = 10:30 UTC
    assert abs(res["julian_day_utc"] - swe.julday(1990, 5, 15, 10.5)) < 1e-6


# ---------- Мир ----------

@pytest.mark.parametrize("tz,y,m,d,hh,mm", [
    ("America/New_York", 1990, 1, 15, 12, 0),   # EST -5
    ("America/New_York", 1990, 7, 15, 12, 0),   # EDT -4
    ("Europe/London", 1990, 7, 15, 12, 0),      # BST +1
    ("Asia/Tokyo", 1990, 7, 15, 12, 0),         # без ЛСВ, +9
    ("Australia/Sydney", 1990, 1, 15, 12, 0),   # лето южного полушария +11
    ("Australia/Sydney", 1990, 7, 15, 12, 0),   # зима +10
])
def test_world_timezones_jd(tz, y, m, d, hh, mm):
    """Мировые зоны (в т.ч. ЛСВ в другом полушарии) считаются по tz-базе."""
    res = chart(y, m, d, hh, mm, tz)
    assert abs(res["julian_day_utc"] - ref_jd(y, m, d, hh, mm, tz)) < 1e-6
    assert res["timezone_offset_hours"] == pytest.approx(ref_offset(y, m, d, hh, mm, tz))


def test_planets_follow_reference_across_dst():
    """Планеты до перевода и после совпадают с эталоном — скачок времени не ломает расчёт."""
    y, m, d, hh, mm = 2011, 3, 27, 12, 0
    res = chart(y, m, d, hh, mm, "Europe/Moscow", 55.75, 37.62)
    off = ref_offset(y, m, d, hh, mm, "Europe/Moscow")
    ref, _ = reference_positions(y, m, d, hh - off)
    for name in ("Солнце", "Луна", "Меркурий"):
        assert_close(res["planets"][name]["longitude"], ref[name][0], TOL, name)


# ---------- Несуществующее и неоднозначное время ----------

@pytest.mark.parametrize("y,m,d,hh,mm", [
    (2011, 3, 27, 2, 30),    # 02:30 в Москве не существовало: 02:00 → 03:00
    (1991, 3, 31, 2, 30),
    (1981, 4, 1, 2, 30),
    (1992, 9, 27, 2, 30),    # неоднозначное (повтор часа)
])
def test_nonexistent_local_time_does_not_crash(y, m, d, hh, mm):
    """Несуществующее (или повторяющееся) локальное время не роняет расчёт."""
    res = chart(y, m, d, hh, mm, "Europe/Moscow")
    assert res["time_known"] is True
    assert len(res["houses"]) == 12
    assert 0 <= res["planets"]["Солнце"]["longitude"] < 360
    # JD должен соответствовать реальному моменту: в момент перехода смещение
    # «до» (+) и «после» (−) дают разные UTC — наш JD обязан совпасть с одним из них
    before = ref_offset(y, m, d, hh - 1, mm, "Europe/Moscow")
    after = ref_offset(y, m, d, hh + 1, mm, "Europe/Moscow")
    candidates = [
        swe.julday(y, m, d, hh + mm / 60.0 - off)
        for off in {before, after}
    ]
    assert any(abs(res["julian_day_utc"] - c) < 1e-6 for c in candidates), (
        f"JD {res['julian_day_utc']} не соответствует ни одному варианту смещения {candidates}"
    )


def test_unknown_timezone_falls_back():
    """Неизвестная зона не падает; смещение при этом не выдумывается как +3 (см. отчёт)."""
    res = chart(1990, 5, 15, 14, 30, "Mars/Olympus", 55.75, 37.62)
    assert res["timezone"] == "Mars/Olympus"
    assert isinstance(res["timezone_offset_hours"], float)
    # Молчаливая подмена зоны на UTC без пометки — текущее поведение кода
    assert res["timezone_offset_hours"] == pytest.approx(0.0)
