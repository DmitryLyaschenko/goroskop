# tests/test_geocode.py
"""Поиск места рождения: справочник спрашивается правильно, ответ не угадывается.

Главная проверка здесь — параметр addressdetails. Именно из-за его отсутствия
страна не приходила, и любой город мира получал московский часовой пояс.
"""

import pytest

import app.core.geocode as geo


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


@pytest.fixture(autouse=True)
def clean():
    geo.clear_cache()
    yield
    geo.clear_cache()


@pytest.fixture
def captured(monkeypatch):
    """Перехватывает запрос и запоминает параметры."""
    state = {"params": None, "calls": 0}
    payload = [
        {
            "lat": "54.9885", "lon": "73.3242", "name": "Омск",
            "display_name": "Омск, Омская область, Россия",
            "address": {
                "city": "Омск", "state": "Омская область",
                "country": "Россия", "country_code": "ru",
            },
        },
        {
            "lat": "54.9885", "lon": "73.3242", "name": "Омск",
            "display_name": "Омск, Омская область, Россия",
            "address": {
                "city": "Омск", "state": "Омская область",
                "country": "Россия", "country_code": "ru",
            },
        },
    ]

    def fake_get(url, params=None, headers=None, timeout=None, **kw):
        state["params"] = params
        state["calls"] += 1
        return FakeResponse(payload)

    monkeypatch.setattr(geo.requests, "get", fake_get)
    monkeypatch.setattr(geo, "tz_at", lambda lat, lon: "Asia/Omsk")
    return state


def test_city_search_asks_for_country_details(captured):
    """Без addressdetails страна не приходит — и всё ломается."""
    geo.search("Омск")
    assert captured["params"]["addressdetails"] == 1
    assert captured["params"]["format"] == "jsonv2"


def test_city_search_returns_region_country_and_zone(captured):
    res = geo.search("Омск")
    assert len(res) == 1, "дубли одного города должны склеиваться"
    r = res[0]
    assert r["name"] == "Омск"
    assert r["region"] == "Омская область"
    assert r["country"] == "Россия"
    assert r["timezone"] == "Asia/Omsk"


def test_short_query_does_not_hit_network(captured):
    assert geo.search("О") == []
    assert captured["calls"] == 0


def test_repeat_query_is_cached(captured):
    geo.search("Омск")
    geo.search("Омск")
    assert captured["calls"] == 1


def test_network_failure_gives_empty_list_not_moscow(monkeypatch):
    def boom(*a, **kw):
        raise OSError("сети нет")

    monkeypatch.setattr(geo.requests, "get", boom)
    assert geo.search("Омск") == []


def test_empty_result_is_an_empty_list(monkeypatch):
    monkeypatch.setattr(
        geo.requests, "get",
        lambda *a, **kw: FakeResponse([]),
    )
    assert geo.search("Питерр") == []


def test_streets_are_not_returned_as_cities(monkeypatch):
    """featureType=city — иначе улица «Омская» может стать местом рождения."""
    captured = {}

    def fake_get(url, params=None, headers=None, timeout=None, **kw):
        captured.update(params or {})
        return FakeResponse([])

    monkeypatch.setattr(geo.requests, "get", fake_get)
    geo.search("Омская")
    assert captured["featureType"] == "city"


def test_user_agent_is_set(monkeypatch):
    """Справочник блокирует запросы без своего User-Agent."""
    seen = {}

    def fake_get(url, params=None, headers=None, timeout=None, **kw):
        seen.update(headers or {})
        return FakeResponse([])

    monkeypatch.setattr(geo.requests, "get", fake_get)
    geo.search("Омск")
    assert "goroskop" in seen.get("User-Agent", "")
