"""Требования к разделу «Личная натальная карта».

Проверяем то, что владелец просил явно:
  * текст не приходит от нейросети и не меняется от запроса к запросу;
  * сфер ровно четырнадцать, у каждой есть текст;
  * при неизвестном времени или месте появляется честная плашка,
    а Асцендент не попадает ни в текст, ни в связки;
  * в поле для каналов без разметки нет звёздочек.
"""
import pytest

pytest.importorskip("httpx", reason="нет httpx — тесты API пропущены")

import httpx  # noqa: E402

BASE = {
    "year": 1990, "month": 5, "day": 15, "hour": 9, "minute": 0,
    "timezone": "Asia/Omsk", "place_accuracy": "exact",
    "latitude": 54.9885, "longitude": 73.3242,
}

_client = None


def api():
    """TestClient с обходом несовместимости starlette 0.36.3 и httpx 0.28."""
    global _client
    if _client is None:
        orig_init = httpx.Client.__init__

        def compat_init(self, *args, **kwargs):
            kwargs.pop("app", None)
            if args:
                args = args[1:]
            return orig_init(self, *args, **kwargs)

        if "app" not in orig_init.__code__.co_varnames:
            httpx.Client.__init__ = compat_init

        from fastapi.testclient import TestClient
        from app.api.main import app
        _client = TestClient(app, raise_server_exceptions=False)
    return _client


def natal(**extra):
    r = api().post("/api/natal", json={**BASE, **extra})
    assert r.status_code == 200, r.text
    return r.json()


def test_title_and_fourteen_spheres():
    body = natal()
    assert body["title"] == "Личная натальная карта"
    assert body["sections_count"] == 14
    assert len(body["sections"]) == 14
    for section in body["sections"]:
        assert section["title"]
        assert section["body"], section["key"]


def test_same_input_same_text():
    a = natal()
    b = natal()
    assert a["text"] == b["text"]
    assert a["chars"] == b["chars"]


def test_no_llm_called(monkeypatch):
    """Ни одна функция нейросети не должна вызываться при сборке карты."""
    import app.core.llm as llm
    called = []

    def boom(*a, **kw):
        called.append(1)
        raise AssertionError("Раздел натальной карты не должен звать нейросеть")

    for name in ("generate_horoscope_text", "generate_sky_today_text"):
        if hasattr(llm, name):
            monkeypatch.setattr(llm, name, boom)
    natal()
    assert not called


def test_exact_input_has_no_warnings():
    body = natal()
    assert body["time_note"] is None
    assert body["place_note"] is None
    assert body["asc_reliable"] is True


def test_part_of_day_time_is_honest():
    body = natal(hour=None, minute=None, time_accuracy="part_of_day",
                 day_part="morning")
    assert body["time_note"], "должна быть плашка о времени"
    assert "утро" in body["text"].lower()
    assert body["asc_reliable"] is False
    # Карта на середину отрезка строится, поэтому Асцендент виден,
    # но помечен как условный — и в связки не идёт.
    assert body["signs"]["asc"]
    assert "услов" in body["text"].lower() or "может" in body["text"].lower()
    # Связки по планетам остаются, связки по углам — нет
    for section in body["sections"]:
        if section["link_point"] in ("Асцендент", "MC"):
            assert not section["link_text"], section["key"]
            assert section["link_suppressed"], section["key"]


def test_unknown_time_is_honest():
    body = natal(time_accuracy="unknown")
    assert body["time_note"]["headline"] == "Время рождения не указано"
    assert body["asc_reliable"] is False
    assert body["signs"]["asc"] in (None, "")
    for section in body["sections"]:
        if section["link_point"] in ("Асцендент", "MC"):
            assert not section["link_text"], section["key"]
            assert section["link_suppressed"], section["key"]


def test_unknown_place_single_warning():
    body = natal(place_accuracy="unknown")
    assert body["place_note"]["headline"] == "Место рождения не указано"
    # Про место уже сказано; второй плашки про время быть не должно
    assert body["time_note"] is None
    assert body["houses_reliable"] is False
    assert body["asc_reliable"] is False


def test_description_is_plain_text():
    body = natal(place_accuracy="unknown")
    assert "**" not in body["description"]
    assert body["description"].strip()
    # разметка для сайта при этом сохраняется
    assert "**" in body["text"]


def test_bot_fields_still_present():
    body = natal()
    for key in ("description", "svg", "cards", "chart_data",
                "time_resolved", "time_accuracy"):
        assert key in body, key
    assert "<svg" in body["svg"]
