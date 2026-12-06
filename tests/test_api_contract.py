# tests/test_api_contract.py
"""Контракт HTTP API: обязательные поля, устойчивость типов, 4xx вместо 500.

LLM здесь НЕ вызывается: requests.post в app.core.llm подменён заглушкой,
иначе тест ходил бы в DeepSeek и зависел от сети/денег.
"""

import json
import re

import pytest

# Тесты API требуют httpx (для fastapi.testclient): pip install httpx==0.28.1
pytest.importorskip("httpx", reason="нет httpx — тесты контракта API пропущены")

# --- Совместимость TestClient с httpx ---
# В контейнере starlette 0.36.3 (@annotations) уходит от httpx.Client через
# super(), а httpx.Client.__init__ не принимает позиционных/asgi-параметров
# TestClient (app=, base_url, headers, transport...). Изолируем это здесь,
# чтобы остальные тесты работали штатно. См. отчёт, баг №2.
import httpx  # noqa: E402

_ORIG_INIT = httpx.Client.__init__
_SHIM_APPLIED = None


def _compat_init(self, *args, **kwargs):
    # TestClient передаёт app первым (позиционно) или как app= — отбрасываем
    kwargs.pop("app", None)
    if args:
        args = args[1:]
    return _ORIG_INIT(self, *args, **kwargs)


if "app" not in _ORIG_INIT.__code__.co_varnames:
    httpx.Client.__init__ = _compat_init
    _SHIM_APPLIED = "app"


@pytest.fixture(scope="module")
def llm_stub():
    """Заглушка DeepSeek: возвращает текст, считает обращения."""
    import app.core.llm as llm

    state = {"calls": 0, "last_payload": None}

    class _Resp:
        def __init__(self, text):
            self._t = text

        def raise_for_status(self):
            pass

        def json(self):
            return {"choices": [{"message": {"content": self._t}}]}

    def fake_post(url, headers=None, json=None, timeout=None, **kw):
        state["calls"] += 1
        state["last_payload"] = json
        return _Resp(f"ЗАГЛУШКА LLM #{state['calls']}")

    orig = llm.requests.post
    llm.requests.post = fake_post
    try:
        yield state
    finally:
        llm.requests.post = orig


@pytest.fixture(scope="module")
def client(llm_stub):
    from fastapi.testclient import TestClient
    from app.api.main import app
    # raise_server_exceptions=False → 500 превращается в ответ, а не в трейсбек
    return TestClient(app, raise_server_exceptions=False)


BIRTH = {
    "year": 1990, "month": 5, "day": 15, "hour": 14, "minute": 30,
    "timezone": "Europe/Moscow", "latitude": 59.93, "longitude": 30.31,
}


# ---------- /natal: обязательные поля и типы ----------

def test_natal_required_fields(client):
    """Ответ /natal содержит chart_data, description, svg.

    С 2026-12 текст натальной карты собирается из готовых словарей,
    поэтому заглушка LLM здесь появляться не должна.
    """
    r = client.post("/api/natal", json=BIRTH)
    assert r.status_code == 200
    body = r.json()
    assert set(body) >= {"chart_data", "description", "svg"}, sorted(body)
    assert body["description"], "описание пустое"
    assert "ЗАГЛУШКА" not in body["description"], "описание пришло от LLM-слоя"
    assert body["sections_count"] == 14


def test_natal_returns_cards(client):
    """Ответ /natal отдаёт готовые карточки по планетам в знаках."""
    body = client.post("/api/natal", json=BIRTH).json()
    cards = body.get("cards")
    assert isinstance(cards, dict) and cards, "карточки не пришли"
    for key, card in cards.items():
        assert "_" in key
        assert card["key"] == key
        for field in ("head", "lead", "body", "plus", "minus"):
            assert card.get(field), f"{key}: пустое {field}"


def test_card_endpoint_planet(client):
    """GET /api/card по ключу планеты в знаке."""
    r = client.get("/api/card", params={"key": "Венера_Телец"})
    assert r.status_code == 200
    body = r.json()
    assert body["key"] == "Венера_Телец"
    assert body["head"] and body["body"]


def test_card_endpoint_by_params(client):
    """Тот же ответ через planet+sign."""
    r = client.get("/api/card", params={"planet": "Венера", "sign": "Телец"})
    assert r.status_code == 200
    assert r.json()["key"] == "Венера_Телец"


def test_card_endpoint_angle(client):
    """Ключ угла: ASC_Овен."""
    r = client.get("/api/card", params={"key": "ASC_Овен"})
    assert r.status_code == 200
    assert r.json()["angle"] == "ASC"


def test_card_endpoint_aspect(client):
    """Ключ аспекта: порядок планет любой."""
    r = client.get("/api/card", params={"key": "Луна-Солнце"})
    assert r.status_code == 200
    assert r.json()["key"] == "Солнце-Луна"


def test_card_endpoint_missing(client):
    """Нет текста — 404, а не пустая заглушка."""
    r = client.get("/api/card", params={"key": "Луна_Юпитер"})
    assert r.status_code == 404
    assert "Подсказки нет" in r.json()["detail"]


def test_card_endpoint_no_params(client):
    """Без параметров — 422 с пояснением."""
    r = client.get("/api/card")
    assert r.status_code == 422


def test_cards_stats_endpoint(client):
    """Служебная сводка по полноте карточек."""
    r = client.get("/api/cards/stats")
    assert r.status_code == 200
    body = r.json()
    assert body["total_cards"] == 120
    assert body["angle_cards"] == 24
    assert body["aspects"] > 0


def test_natal_chart_data_contract(client):
    """Внутри chart_data — всё, что обещано контрактом расчёта."""
    chart = client.post("/api/natal", json=BIRTH).json()["chart_data"]
    for key in ("houses_system", "time_known", "planets", "houses",
                "ascendant", "mc", "julian_day_utc", "timezone_offset_hours",
                "aspects"):
        assert key in chart, f"нет поля {key}"
    assert chart["houses_system"] == "placidus"
    assert chart["time_known"] is True
    assert chart["timezone_offset_hours"] == 4.0  # май 1990 — летнее время
    assert len(chart["planets"]) == 11
    assert len(chart["houses"]) == 12
    assert isinstance(chart["aspects"], list)


def test_types_do_not_drift(client):
    """Типы полей не «плывут» между форматами (str/obj/число)."""
    body = client.post("/api/natal", json=BIRTH).json()
    chart = body["chart_data"]
    assert isinstance(body["svg"], str)
    assert isinstance(body["description"], str)
    assert isinstance(chart["houses"], dict)
    assert isinstance(chart["planets"], dict)
    assert isinstance(chart["julian_day_utc"], (int, float))
    assert isinstance(chart["houses"].get("house_1"), dict)
    p = chart["planets"]["Солнце"]
    assert isinstance(p["longitude"], (int, float))
    assert isinstance(p["longitude_str"], str)
    assert isinstance(p["retrograde"], bool)
    assert isinstance(p["speed"], (int, float))
    assert isinstance(p["house"], int) and 1 <= p["house"] <= 12
    # Полночь/шрифты в строке форматирования
    assert re.match(r"^\d{1,2}°\d{2}' [А-Яа-яЁё]+$", p["longitude_str"]), p["longitude_str"]


def test_no_time_natal_hides_houses(client):
    """Без времени: time_known=False, домов/ASC нет, но SVG всё равно строится."""
    body = dict(BIRTH)
    body.pop("hour")
    body.pop("minute")
    r = client.post("/api/natal", json=body)
    assert r.status_code == 200
    chart = r.json()["chart_data"]
    assert chart["time_known"] is False
    assert chart["houses"] == {}
    assert chart["ascendant"] is None
    assert r.json()["svg"].startswith("<svg")


# ---------- SVG ----------

def test_svg_is_valid(client):
    """SVG валиден по форме: тег <svg>, закрывающий тег, разумное число элементов."""
    svg = client.post("/api/natal", json=BIRTH).json()["svg"]
    assert svg.startswith("<svg"), svg[:60]
    assert svg.rstrip().endswith("</svg>")
    assert 'xmlns="http://www.w3.org/2000/svg"' in svg
    n_tags = len(re.findall(r"<(?:circle|line|text|rect)\b", svg))
    assert 20 < n_tags < 500, f"подозрительное число элементов: {n_tags}"
    # Планетные подписи на месте (по первым 4 символам имени)
    for name in ("Солн", "Луна", "Марс"):
        assert f">{name}" in svg, f"нет подписи {name}"


def test_svg_scales_with_size(client):
    """Размер SVG управляется параметром size в generate_chart_svg."""
    from app.core.calculations import generate_chart_svg, calculate_natal_chart
    chart = calculate_natal_chart(1990, 5, 15, 14, 30, "Europe/Moscow", 59.93, 30.31)
    small = generate_chart_svg(chart, size=300)
    big = generate_chart_svg(chart, size=800)
    assert 'width="300"' in small and 'viewBox="0 0 300 300"' in small
    assert 'width="800"' in big and 'viewBox="0 0 800 800"' in big


# ---------- Ошибки: 4xx с JSON, не 500 ----------

@pytest.mark.parametrize("field,value", [
    ("year", 18000),
    ("month", 13),
    ("month", 0),
    ("day", 0),
    ("latitude", 200),
    ("latitude", -91),
    ("longitude", 999),
    ("hour", 25),
    ("minute", 60),
])
def test_validation_errors_are_4xx_json(client, field, value):
    """Битые значения → 4xx (не 500) и JSON с detail."""
    r = client.post("/api/natal", json={**BIRTH, field: value})
    assert 400 <= r.status_code < 500, f"{field}={value}: {r.status_code}"
    assert r.headers["content-type"].startswith("application/json")
    assert "detail" in r.json()


def test_malformed_json_is_422(client):
    """Не JSON → 422 с JSON-ошибкой, а не трейсбек."""
    r = client.post("/api/natal", content=b'{"year": 1990,',
                    headers={"Content-Type": "application/json"})
    assert r.status_code == 422
    assert r.json()["detail"][0]["type"] == "json_invalid"


def test_missing_required_field(client):
    """Нет обязательного поля → 422 с указанием локации."""
    r = client.post("/api/natal", json={"month": 5, "day": 15})
    assert r.status_code == 422
    locs = [d["loc"] for d in r.json()["detail"]]
    assert ["body", "year"] in locs


def test_wrong_method(client):
    """GET на POST-эндпоинт → 405 JSON."""
    r = client.get("/api/natal")
    assert r.status_code == 405
    assert r.headers["content-type"].startswith("application/json")


def test_calendar_invalid_date_is_4xx(client):
    """31 февраля → 422. Раньше datetime() бросал ValueError и отдавал 500."""
    r = client.post("/api/natal", json={**BIRTH, "month": 2, "day": 31})
    assert 400 <= r.status_code < 500, f"получен {r.status_code}"


# ---------- /health, /history ----------

def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert isinstance(body["auth_enabled"], bool)
    assert body["profile_storage"] == "cookie"


def test_history_saves_and_returns_record(client):
    """После /natal в истории есть запись с тем же описанием."""
    marker_key = "test-contract-history"
    r = client.post("/api/natal", json={**BIRTH, "user_key": marker_key})
    assert r.status_code == 200
    desc = r.json()["description"]

    hist = client.get(f"/api/history?user_key={marker_key}&days=1&limit=5")
    assert hist.status_code == 200
    items = hist.json()["items"]
    assert items, "история пуста"
    assert items[0]["result_text"] == desc
    assert items[0]["mode"] == "natal"
    assert isinstance(items[0]["svg"], str)


# ---------- Прочие эндпоинты: контракт верхнего уровня ----------

def test_transit_contract(client):
    r = client.post("/api/transit", json={
        "birth_data": BIRTH, "target_year": 2026, "target_month": 11,
        "target_day": 29, "target_hour": 12, "target_minute": 0,
    })
    assert r.status_code == 200
    body = r.json()
    assert set(body) >= {"natal_chart", "transit_data", "description"}
    td = body["transit_data"]
    assert len(td["transit_planets"]) == 10
    assert isinstance(td["aspects_to_natal"], list)
    assert "ЗАГЛУШКА" in body["description"]


@pytest.mark.parametrize("period", ["today", "tomorrow", "week", "month"])
def test_forecast_contract(client, period):
    r = client.post("/api/forecast", json={"birth_data": BIRTH, "period": period})
    assert r.status_code == 200
    body = r.json()
    assert body["period"]["days"] == {"today": 1, "tomorrow": 1, "week": 7, "month": 30}[period]
    assert body["description"], "прогноз пустой"
    assert "ЗАГЛУШКА" in body["description"]


def test_forecast_bad_period(client):
    r = client.post("/api/forecast", json={"birth_data": BIRTH, "period": "century"})
    assert r.status_code == 422


def test_compatibility_contract(client):
    r = client.post("/api/compatibility", json={"person1": BIRTH, "person2": BIRTH})
    assert r.status_code == 200
    body = r.json()
    assert set(body) >= {"chart1", "chart2", "compatibility_data", "description"}
    assert body["chart1"]["julian_day_utc"] == body["chart2"]["julian_day_utc"]
    assert body["compatibility_data"]["planet_aspects"]


def test_sky_today_contract(client):
    r = client.post("/api/sky_today", json={})
    assert r.status_code == 200
    body = r.json()
    assert set(body) >= {"sky_data", "description"}
    assert len(body["sky_data"]["planets"]) == 11
    assert "angle" in body["sky_data"]["moon_phase"]
    r2 = client.post("/api/sky_today", json={"latitude": 91})
    assert r2.status_code == 422


def test_svg_has_hit_zones(client):
    """В SVG есть невидимые зоны нажатия с ключами карточек."""
    import re
    svg = client.post("/api/natal", json=BIRTH).json()["svg"]
    keys = re.findall(r'data-key="([^"]+)"', svg)
    # Точки карты: планеты, ASC, MC — у них в ключе «_».
    point_keys = [k for k in keys if "_" in k]
    assert len(point_keys) >= 11, keys
    assert any(k.startswith("ASC_") for k in point_keys)
    assert any(k.startswith("MC_") for k in point_keys)


def test_svg_hit_keys_resolve_to_cards(client):
    """Каждый ключ в SVG, кроме узла, открывается через /api/card."""
    import re
    from urllib.parse import quote
    svg = client.post("/api/natal", json=BIRTH).json()["svg"]
    keys = [
        k for k in re.findall(r'data-key="([^"]+)"', svg)
        if "узел" not in k and "|" not in k
    ]
    for key in keys:
        r = client.get(f"/api/card?key={quote(key)}")
        assert r.status_code == 200, f"{key}: {r.status_code}"


def test_no_use_statement_breaks_css_selectors(client):
    """
    В SVG не должно быть <use> и внешних ссылок: inline-вставка
    через innerHTML ломается на href="#id" и id-селекторах.
    """
    svg = client.post("/api/natal", json=BIRTH).json()["svg"]
    assert "<use" not in svg
    assert "xlink" not in svg
    # id внутри SVG допустимы, но не для позиционирования зон
    assert 'class="hit"' in svg


def test_svg_has_aspect_markers(client):
    """
    Метки аспектов — кружки только для пар, у которых есть текст.
    Линий в карте больше, чем меток: это ожидаемо и правильно.
    """
    import re
    body = client.post("/api/natal", json=BIRTH).json()
    svg = body["svg"]
    marks = re.findall(r'class="hit hit-aspect" data-key="([^"]+)"', svg)
    assert marks, "меток аспектов нет"
    for key in marks:
        pair, _, kind = key.partition("|")
        assert "-" in pair, key
        assert kind, f"{key}: нет типа угла"

    # каждая метка открывается через /api/card вместе с пояснением типа
    from urllib.parse import quote
    r = client.get(f"/api/card?key={quote(marks[0])}")
    assert r.status_code == 200
    assert r.json()["aspect"]


def test_aspect_marker_count_matches_known_pairs(client):
    """Число меток равно числу аспектов, для которых есть текст."""
    import re
    from app.core.cards import resolve_pair
    body = client.post("/api/natal", json=BIRTH).json()
    expected = sum(
        1 for a in body["chart_data"]["aspects"]
        if resolve_pair(a["planet1"], a["planet2"])
    )
    marks = re.findall(r'class="hit hit-aspect" data-key="[^"]+"', body["svg"])
    assert len(marks) == expected


def test_no_hit_zones_without_cards(client):
    """
    На карте не должно быть зон, которые открывают пустоту.
    Точка без текста (например, Северный узел) остаётся без кружка.
    """
    import re
    body = client.post("/api/natal", json=BIRTH).json()
    zone_keys = [k for k in re.findall(r'data-key="([^"]+)"', body["svg"]) if "|" not in k]
    for key in zone_keys:
        # узел не должен попадать в зоны вовсе
        assert "узел" not in key, f"зона без текста: {key}"


def test_angles_resolvable(client):
    """ASC и MC открываются через /api/card — иначе попап покажет пустоту."""
    from urllib.parse import quote
    from app.core.cards import SIGNS
    for angle in ("ASC", "MC"):
        for sign in SIGNS:
            r = client.get(f"/api/card?key={quote(angle + '_' + sign)}")
            assert r.status_code == 200, f"{angle}_{sign}: {r.status_code}"
