# tests/test_chart_lines.py
"""Карта без домов не должна выглядеть пустой.

Повод: после правки про место рождения человек, выбравший «совсем не знаю»,
увидел колесо с одними планетами. Причина была не в месте, а в том, что
аспекты считались только при известном времени — хотя аспект это угол между
планетами, дома для него не нужны.

Здесь закреплено:
  • аспекты считаются и без времени;
  • аспекты Луны при неизвестном времени не выдумываются;
  • на карте без домов есть подпись, объясняющая пустое место.
"""

import pytest

from app.core.calculations import calculate_natal_chart, generate_chart_svg


def chart(**kw):
    base = dict(year=1990, month=5, day=15, tz_name="Asia/Omsk",
                lat=54.9885, lon=73.3242)
    base.update(kw)
    return calculate_natal_chart(**base)


def test_aspects_exist_without_birth_time():
    c = chart(hour=None, minute=None)
    assert c["aspects"], "без времени аспекты всё равно считаются"
    assert c["aspects_moon_excluded"] is True


def test_moon_is_not_used_in_aspects_without_time():
    c = chart(hour=None, minute=None)
    pairs = [(a["planet1"], a["planet2"]) for a in c["aspects"]]
    assert all("Луна" not in p for p in pairs), (
        "Луна за сутки проходит 12–15 градусов — её аспект нельзя показывать "
        "как факт, если время неизвестно"
    )


def test_moon_aspects_present_when_time_known():
    c = chart(hour=9, minute=0)
    pairs = [(a["planet1"], a["planet2"]) for a in c["aspects"]]
    assert any("Луна" in p for p in pairs)
    assert c.get("aspects_moon_excluded") is None


def test_svg_without_houses_still_has_aspect_lines():
    c = chart(hour=None, minute=None)
    svg = generate_chart_svg(c)
    lines = svg.count("<line")
    # 12 спиц знаков + линии аспектов; раньше было ровно 12
    assert lines > 12, f"линий {lines}: карта выглядит пустой"
    assert '<circle class="hit hit-aspect"' in svg or "hit-aspect" in svg


def test_svg_without_houses_explains_why():
    """Причина подписи зависит от того, чего именно не хватает.

    Если карта построена напрямую (без сведений о месте), честнее сказать
    про время: именно из-за него дома не посчитаны. Про место пишет
    эндпоинт, который это место знает.
    """
    svg = generate_chart_svg(chart(hour=None, minute=None))
    assert "Дома и Асцендент не показаны" in svg
    assert "неизвестно время рождения" in svg
    assert "Аспекты Луны не показаны" in svg


def test_svg_with_houses_has_no_caption():
    svg = generate_chart_svg(chart(hour=9, minute=0))
    assert "Дома и Асцендент не показаны" not in svg
    # и домов на карте 12
    assert svg.count("<line") > 40
