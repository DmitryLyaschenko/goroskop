# tests/test_place_input.py
"""Место рождения: три вида ответа и никаких молчаливых подстановок.

До этой правки:
  • нераспознанный город молча становился Москвой;
  • «не знаю место» тоже давало Москву;
  • любой город мира получал московский часовой пояс, потому что
    страна из справочника не запрашивалась.

Каждый тест ниже падает, если такая подстановка вернётся.
"""

import pytest

from app.core.place_input import (
    PLACE_ACCURACIES,
    TZ_HINTS,
    ZONE_CHOICES,
    build_place_note,
    houses_are_reliable,
    normalize_place,
)


# ---------- приведение ответа к виду ----------

def test_unknown_without_coords_stays_unknown():
    p = normalize_place("unknown", None, None, "Europe/Moscow")
    assert p["kind"] == "unknown"
    assert p["lat"] is None and p["lon"] is None


def test_exact_without_coords_is_not_trusted():
    """Сказал «точное место», но координат нет — значит место потерялось."""
    p = normalize_place("exact", None, None, "Europe/Moscow")
    assert p["kind"] == "unknown"


def test_old_client_with_coords_is_treated_as_exact():
    """Старый клиент не присылает вид места — доверяем координатам."""
    p = normalize_place(None, 54.99, 73.32, "Asia/Omsk")
    assert p["kind"] == "exact"
    assert p["lat"] == pytest.approx(54.99)
    assert p["tz"] == "Asia/Omsk"


def test_old_client_without_coords_does_not_get_moscow():
    """Главная защита: нет координат — нет Москвы."""
    p = normalize_place(None, None, None, "Europe/Moscow")
    assert p["kind"] == "unknown"
    assert p["lat"] is None


def test_timezone_only_uses_center_of_that_zone_not_moscow():
    p = normalize_place("timezone", 55.7558, 37.6176, "Asia/Omsk")
    assert p["kind"] == "timezone"
    assert p["center_city"] == "Омск"
    # координаты московские клиент мог прислать по привычке — они игнорируются
    assert p["lat"] == pytest.approx(TZ_HINTS["Asia/Omsk"][1])
    assert p["lon"] == pytest.approx(TZ_HINTS["Asia/Omsk"][2])


def test_timezone_unknown_zone_does_not_crash():
    p = normalize_place("timezone", None, None, "Mars/Olympus")
    assert p["kind"] == "timezone"
    assert p["lat"] is None


# ---------- надёжность домов ----------

def test_houses_reliable_only_for_exact_place():
    assert houses_are_reliable({"kind": "exact"}) is True
    assert houses_are_reliable({"kind": "timezone"}) is False
    assert houses_are_reliable({"kind": "unknown"}) is False


# ---------- плашки ----------

def test_exact_place_has_no_note():
    assert build_place_note({"kind": "exact"}) is None


def test_timezone_note_warns_that_wrong_zone_breaks_everything():
    note = build_place_note({
        "kind": "timezone", "center_city": "Омск", "offset": "+6",
    })
    text = " ".join(note["lines"])
    assert "Омск" in text
    assert "UTC+6" in text
    # владелец просил прямо предупредить: неверный пояс — неверный прогноз
    assert "Если пояс указан неверно" in text
    assert "всю карту" in text


def test_unknown_place_note_explains_time_is_not_used():
    note = build_place_note({"kind": "unknown"})
    text = " ".join(note["lines"])
    assert "без домов и Асцендента" in text
    assert "Время рождения тоже не использовано" in text
    assert "Луна" in text


def test_unknown_place_note_does_not_promise_houses():
    note = build_place_note({"kind": "unknown"})
    joined = note["headline"] + " " + " ".join(note["lines"])
    assert "приблизительн" not in joined.lower(), (
        "при неизвестном месте дома не считаются вовсе, а не «приблизительно»"
    )


# ---------- справочники ----------

def test_place_accuracies_are_stable():
    assert PLACE_ACCURACIES == ("exact", "timezone", "unknown")


def test_zone_choices_cover_russia_eleven_zones():
    tzs = {z["tz"] for z in ZONE_CHOICES}
    for tz in (
        "Europe/Kaliningrad", "Europe/Moscow", "Europe/Samara",
        "Asia/Yekaterinburg", "Asia/Omsk", "Asia/Novosibirsk",
        "Asia/Krasnoyarsk", "Asia/Irkutsk", "Asia/Yakutsk",
        "Asia/Vladivostok", "Asia/Magadan", "Asia/Kamchatka",
    ):
        assert tz in tzs, f"нет пояса {tz}"


def test_every_zone_has_city_and_offset():
    for z in ZONE_CHOICES:
        assert z["city"], z
        assert z["offset"].startswith(("+", "-")), z


# ---------- проверка через HTTP ----------

@pytest.fixture(scope="module")
def api():
    pytest.importorskip("httpx", reason="нет httpx — проверки HTTP пропущены")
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


BASE = {
    "year": 1990, "month": 5, "day": 15, "hour": 9, "minute": 0,
    "timezone": "Asia/Omsk",
}

OMSK = {"latitude": 54.9885, "longitude": 73.3242}
MOSCOW = {"latitude": 55.7558, "longitude": 37.6176}


def test_api_exact_place_has_no_note(api):
    r = api.post("/api/reading", json={**BASE, **OMSK, "place_accuracy": "exact"})
    assert r.status_code == 200
    d = r.json()
    assert d["place_note"] is None
    assert d["houses_reliable"] is True
    assert d["signs"]["asc"] == "Рак"


def test_api_timezone_place_uses_zone_center_not_moscow(api):
    """Клиент мог по привычке прислать московские координаты — их нельзя брать."""
    r = api.post("/api/reading", json={
        **BASE, **MOSCOW, "place_accuracy": "timezone", "place_city": "",
    })
    assert r.status_code == 200
    d = r.json()
    assert d["place_accuracy"] == "timezone"
    assert d["houses_reliable"] is False
    assert d["place_note"]["kind"] == "timezone"
    # Омск, а не Москва: Асцендент в Раке
    assert d["signs"]["asc"] == "Рак"
    assert "Омск" in " ".join(d["place_note"]["lines"])


def test_api_unknown_place_drops_houses(api):
    r = api.post("/api/reading", json={**BASE, "place_accuracy": "unknown"})
    assert r.status_code == 200
    d = r.json()
    assert d["place_accuracy"] == "unknown"
    assert d["houses_reliable"] is False
    assert d["time_resolved"] is None
    assert d["asc_reliable"] is False
    assert d["signs"]["asc"] is None
    # главное: предупреждение попало в сплошной текст, а не только в поле
    assert "Место рождения не указано" in d["text"]
    # и оно первое, до вступления
    assert d["text"].index("Место рождения не указано") < 200


def test_api_unknown_place_does_not_add_second_note_about_time(api):
    """Две плашки подряд читались бы как два разных признания."""
    r = api.post("/api/reading", json={**BASE, "place_accuracy": "unknown"})
    assert r.json()["time_note"] is None


def test_api_old_client_without_place_field_keeps_working(api):
    r = api.post("/api/reading", json={**BASE, **OMSK})
    assert r.status_code == 200
    d = r.json()
    assert d["place_accuracy"] == "exact"
    assert d["houses_reliable"] is True


def test_api_rejects_unknown_place_accuracy(api):
    r = api.post("/api/reading", json={**BASE, **OMSK, "place_accuracy": "где-то"})
    assert r.status_code == 422


def test_api_plain_returns_place_note(api):
    r = api.post("/api/reading/plain", json={**BASE, "place_accuracy": "unknown"})
    assert r.status_code == 200
    d = r.json()
    assert d["place_note"]["kind"] == "unknown"
    assert "**" not in d["text"]


def test_api_natal_reports_place(api):
    r = api.post("/api/natal", json={**BASE, "place_accuracy": "unknown"})
    assert r.status_code == 200
    d = r.json()
    assert d["houses_reliable"] is False
    assert d["place_note"]["headline"] == "Место рождения не указано"
    assert d["chart_data"]["ascendant"] is None


def test_api_compatibility_labels_whose_place_is_uncertain(api):
    r = api.post("/api/compatibility", json={
        "person1": {**BASE, **OMSK, "place_accuracy": "timezone"},
        "person2": {
            "year": 1992, "month": 3, "day": 2, "hour": 14, "minute": 0,
            "timezone": "Europe/Moscow", "place_accuracy": "unknown",
        },
    })
    assert r.status_code == 200
    d = r.json()
    heads = [n["headline"] for n in d["place_notes"]]
    assert heads[0].startswith("Первый человек")
    assert heads[1].startswith("Второй человек")
    assert "Второй человек" in d["description"]
