# tests/test_natal_time.py
"""Натальная карта уважает выбор про время рождения.

Раньше /natal брал часы напрямую: «не знаю время» игнорировалось (карта
считалась на присланный час), «утро» молча превращалось в полдень.
Теперь время разбирается тем же кодом, что и в полном разборе.
"""

import pytest


@pytest.fixture(scope="module")
def api():
    pytest.importorskip("httpx")
    import httpx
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
    return TestClient(app, raise_server_exceptions=False)


BIRTH = {
    "year": 1990, "month": 5, "day": 15,
    "timezone": "Asia/Omsk",
    "place_accuracy": "exact", "latitude": 54.9885, "longitude": 73.3242,
}


def natal(api, **extra):
    r = api.post("/api/natal", json={**BIRTH, **extra})
    assert r.status_code == 200, r.text
    return r.json()


def test_unknown_time_is_not_replaced_by_sent_hour(api):
    """Человек сказал «не знаю время», а клиент всё равно прислал 9:00."""
    d = natal(api, hour=9, minute=0, time_accuracy="unknown")
    assert d["chart_data"]["time_known"] is False
    assert d["chart_data"]["houses"] == {}
    assert d["asc_reliable"] is False
    assert d["time_resolved"] is None


def test_part_of_day_uses_middle_of_segment(api):
    d = natal(api, time_accuracy="part_of_day", day_part="morning")
    assert d["time_resolved"] == "09:00"
    assert d["chart_data"]["time_known"] is True
    assert len(d["chart_data"]["houses"]) == 12
    # Асцендент при таком разбросе недостоверен, даже если дома нарисованы
    assert d["asc_reliable"] is False


def test_part_of_day_chart_explains_the_assumption(api):
    d = natal(api, time_accuracy="part_of_day", day_part="morning")
    assert "посчитаны на 09:00" in d["svg"]
    assert "известно только время суток" in d["svg"]


def test_approx_chart_says_time_is_approximate(api):
    d = natal(api, hour=9, minute=0, time_accuracy="approx", time_range_minutes=60)
    assert "время рождения приблизительное" in d["svg"]


def test_exact_time_has_no_caption(api):
    d = natal(api, hour=9, minute=0, time_accuracy="exact")
    assert "посчитаны на" not in d["svg"]
    assert d["asc_reliable"] is True


def test_no_houses_caption_names_the_right_reason_time(api):
    """Дома пропали из-за времени, а не из-за места — так и пишем."""
    d = natal(api, hour=9, time_accuracy="unknown")
    assert "неизвестно время рождения" in d["svg"]


def test_no_houses_caption_names_the_right_reason_place(api):
    r = api.post("/api/natal", json={
        "year": 1990, "month": 5, "day": 15, "hour": 9,
        "timezone": "Asia/Omsk", "place_accuracy": "unknown",
    })
    d = r.json()
    assert "неизвестно место рождения" in d["svg"]
    assert d["chart_data"]["place_known"] is False
