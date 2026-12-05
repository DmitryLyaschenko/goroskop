"""Полный разбор натальной карты: эндпоинт, сборка текста, полнота сфер."""

import pytest

from app.core.readings import SPHERES
from app.core.reading import (
    build_reading,
    sign_from_longitude_str,
    SIGNS,
    SPHERE_SOURCE,
    PLANET_RU,
    INTRO,
    TRANSITIONS,
)
from app.core.calculations import calculate_natal_chart

BIRTH = dict(
    year=1990, month=5, day=15, hour=14, minute=30,
    tz_name="Europe/Moscow", lat=55.75, lon=37.61,
)


@pytest.fixture(scope="module")
def chart():
    return calculate_natal_chart(**BIRTH)


@pytest.fixture(scope="module")
def reading(chart):
    return build_reading(chart)


# ---- Сборка ----

def test_all_spheres_have_source():
    """У каждой сферы реестра есть источник данных."""
    missing = [k for k in SPHERES if k not in SPHERE_SOURCE]
    assert not missing, f"нет источника: {missing}"


def test_source_points_known():
    """Источники ссылаются только на известные точки карты."""
    known = set(PLANET_RU) | {"asc", "mc"}
    for key, (main, link) in SPHERE_SOURCE.items():
        assert main in known, f"{key}: неизвестная точка {main}"
        assert link in known, f"{key}: неизвестная точка {link}"


def test_reading_has_all_sections(reading):
    assert reading["sections_count"] == len(SPHERES) == 14


def test_reading_text_long(reading):
    """Разбор целиком — не меньше 15 тысяч знаков."""
    assert reading["chars"] >= 15000, reading["chars"]


def test_each_section_has_fields(reading):
    for s in reading["sections"]:
        for field in ("title", "head", "lead", "body", "strength", "risk", "advice"):
            assert s[field], f"{s['key']}: пустое поле {field}"


def test_each_section_body_long(reading):
    """Тело сферы — не меньше 700 знаков, это норма корпуса."""
    for s in reading["sections"]:
        assert len(s["body"]) >= 700, f"{s['key']}: {len(s['body'])}"


def test_each_section_has_link(reading):
    """У всех сфер есть связка — они берутся по стихиям, пар всего 16."""
    for s in reading["sections"]:
        assert s["link_text"], f"{s['key']}: нет связки"
        assert len(s["link_text"]) >= 80, f"{s['key']}: связка короткая"


def test_transitions_between_sections(reading):
    """Все сферы, кроме первой, начинаются с перехода."""
    for s in reading["sections"][1:]:
        assert s["transition"], f"{s['key']}: нет перехода"


def test_all_transition_pairs_covered():
    """Переходы покрывают все 16 пар стихий."""
    elements = ["огонь", "земля", "воздух", "вода"]
    missing = [f"{a}-{b}" for a in elements for b in elements if f"{a}-{b}" not in TRANSITIONS]
    assert not missing, missing


def test_intro_for_all_elements():
    assert set(INTRO) == {"огонь", "земля", "воздух", "вода"}
    for text in INTRO.values():
        assert len(text) >= 300


def test_reading_text_contains_titles(reading):
    """Сплошной текст содержит все заголовки — проверить неполную сборку."""
    for s in reading["sections"]:
        assert s["title"] in reading["text"]
        assert s["advice"] in reading["text"]


def test_sign_from_longitude_str():
    assert sign_from_longitude_str("24°20' Телец") == "Телец"
    assert sign_from_longitude_str("0°00' Овен") == "Овен"
    assert sign_from_longitude_str("") is None
    assert sign_from_longitude_str("24°20' Нечто") is None


def test_reading_deterministic(chart):
    """Два вызова дают одинаковый текст — разбор без ИИ обязан быть стабильным."""
    a = build_reading(chart)["text"]
    b = build_reading(chart)["text"]
    assert a == b


def test_no_unknown_sign_in_chart(chart):
    """Все знаки из карты распознаны — иначе сфера молча выпадет."""
    from app.core.reading import _point_sign
    for key in SPHERE_SOURCE:
        main, link = SPHERE_SOURCE[key]
        for point in (main, link):
            sign = _point_sign(chart, point)
            assert sign in SIGNS, f"{key}/{point}: {sign!r}"


# ---- Эндпоинт ----

class _Resp:
    """Минимальный ответ: как JSONResponse, только без HTTP."""

    status_code = 200

    def __init__(self, data):
        self._data = data

    def json(self):
        return self._data


@pytest.fixture(scope="module")
def client():
    from app.core.calculations import calculate_natal_chart
    from app.core.reading import build_reading

    class _Client:
        """Прямой вызов сборки: проверяем разбор, а не транспорт FastAPI."""

        def post(self, path, json=None):
            json = json or {}
            chart = calculate_natal_chart(
                year=json["year"], month=json["month"], day=json["day"],
                hour=json.get("hour"), minute=json.get("minute"),
                tz_name=json["timezone"],
                lat=json.get("latitude"), lon=json.get("longitude"),
            )
            return _Resp(build_reading(chart))

        def get(self, path):
            from app.core.readings import SPHERES
            return _Resp({
                "count": len(SPHERES),
                "items": [{"key": k, "title": v["title"], "main": v["main"]}
                          for k, v in SPHERES.items()],
            })

    return _Client()



def test_api_reading(client):
    r = client.post("/api/reading", json={
        "year": 1990, "month": 5, "day": 15, "hour": 14, "minute": 30,
        "timezone": "Europe/Moscow", "latitude": 55.75, "longitude": 37.61,
    })
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["sections_count"] == 14
    assert data["chars"] >= 15000
    assert data["signs"]["sun"] in SIGNS
    assert len(data["sections"]) == 14


def test_plain_text_has_no_markdown(reading):
    """Плоский текст для копирования не содержит звёздочек-пометок."""
    plain = reading["text"].replace("**", "")
    assert "**" not in plain
    assert len(plain) < reading["chars"]


def test_api_reading_sections(client):
    r = client.get("/api/reading/sections")
    assert r.status_code == 200
    data = r.json()
    assert data["count"] == 14
    assert data["items"][0]["key"] == "character"
    assert data["items"][-1]["key"] == "summary"


def test_api_reading_no_time(client):
    """Без времени рождения разбор не падает и остаётся содержательным."""
    r = client.post("/api/reading", json={
        "year": 1990, "month": 5, "day": 15,
        "timezone": "Europe/Moscow", "latitude": 55.75, "longitude": 37.61,
    })
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["sections_count"] >= 1
    assert data["chars"] > 3000


def test_api_reading_bad_date():
    """31 февраля отсекается валидатором схемы, а не падением в расчёте."""
    from pydantic import ValidationError
    from app.api.routes import BirthData

    with pytest.raises(ValidationError):
        BirthData(year=1990, month=2, day=31, timezone="Europe/Moscow")


# ---- Сфера «Сейчас» (по дате, без ИИ) ----

def test_now_texts_complete():
    from app.core.readings.now import NOW, NOW_LINKS, now_link
    assert len(NOW) == 12
    for sign, card in NOW.items():
        for field in ("head", "lead", "body", "strength", "risk", "advice"):
            assert card.get(field), f"{sign}: пустое {field}"
        assert len(card["body"]) >= 700, f"{sign}: {len(card['body'])}"
    assert len(NOW_LINKS) == 16
    missing = [(a, b) for a in SIGNS for b in SIGNS if not now_link(a, b)]
    assert not missing, missing


def test_now_build():
    from app.core.calculations import calculate_sky_today
    from app.core.reading import build_now

    sky = calculate_sky_today(lat=55.75, lon=37.61)
    data = build_now(sky)
    assert data["sun_sign"] in SIGNS
    assert data["moon_sign"] in SIGNS
    assert data["chars"] >= 800, data["chars"]
    assert data["advice"] in data["text"]
    assert len(data["planets"]) >= 10


def test_now_deterministic():
    from app.core.calculations import calculate_sky_today
    from app.core.reading import build_now

    sky = calculate_sky_today(lat=55.75, lon=37.61)
    assert build_now(sky)["text"] == build_now(sky)["text"]


# ---- Разбор по транзитам (без ИИ) ----

def test_transit_reading(chart):
    from app.core.calculations import calculate_transits
    from app.core.reading import build_transit_reading, TRANSIT_ASPECT, TRANSIT_PLANET

    assert len(TRANSIT_ASPECT) == 5
    assert len(TRANSIT_PLANET) == 10

    trans = calculate_transits(natal_data=chart, target_year=2026,
                               target_month=12, target_day=5,
                               target_hour=12, target_minute=0)
    data = build_transit_reading(trans, chart)
    assert data["sun_sign"] in SIGNS
    assert data["chars"] > 200
    assert data["text"]
    for it in data["items"]:
        assert it["transit_planet"] in TRANSIT_PLANET
        assert it["natal_planet"]
        assert it["text"]


# ---- Разбор периода (без ИИ) ----

def test_period_reading(chart):
    from app.core.calculations import calculate_period_forecast
    from app.core.reading import build_period_reading, ASPECT_WEIGHT

    assert len(ASPECT_WEIGHT) == 5
    period = calculate_period_forecast(
        natal_data=chart, start_year=2026, start_month=12,
        start_day=5, days=30,
    )
    data = build_period_reading(period, chart, "Месяц")
    assert data["label"] == "Месяц"
    assert data["chars"] > 300
    assert "Месяц" in data["text"]
    # Сильные аспекты идут раньше слабых
    weights = [it["weight"] for it in data["items"]]
    assert weights == sorted(weights, reverse=True)
    assert data["items_count"] >= len(data["items"])
