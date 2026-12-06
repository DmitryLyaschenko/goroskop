# tests/test_time_input.py
"""Время рождения: разбор «знаю точно / приблизительно / только часть суток / не знаю».

Проверяем две вещи:
  1. Расчёт получает правильное время для каждого вида ответа.
  2. Текст предупреждения честный: не обещает точности, которой нет,
     и не молчит о том, что потеряно.
"""

import pytest

from app.core.time_input import (
    ACCURACIES,
    DAY_PARTS,
    RANGES,
    asc_is_reliable,
    build_time_note,
    edges,
    normalize_accuracy,
    time_for_calc,
)


# ---------- приведение ответа к виду ----------

def test_missing_hour_means_unknown_even_if_client_says_exact():
    """
    Старый клиент не заполнил время, но прислал accuracy=exact.
    Считать это точным временем нельзя — иначе полдень вернётся молча.
    """
    assert normalize_accuracy("exact", None) == "unknown"
    assert normalize_accuracy("approx", None) == "unknown"


def test_known_accuracy_values_pass_through():
    for a in ACCURACIES:
        assert normalize_accuracy(a, 9) == a


def test_part_of_day_needs_no_hour():
    """«Знаю только утро» — это ответ, а не отсутствие ответа."""
    assert normalize_accuracy("part_of_day", None) == "part_of_day"
    assert normalize_accuracy("unknown", None) == "unknown"


def test_garbage_accuracy_falls_back_to_exact_only_when_time_present():
    assert normalize_accuracy("что-то", 9) == "exact"
    assert normalize_accuracy("", 9) == "exact"


# ---------- время для расчёта ----------

def test_unknown_time_gives_no_time_to_calculator():
    """Не знаю совсем — карта считается без домов и Асцендента."""
    assert time_for_calc(None, None, "unknown", None) == (None, None)


def test_part_of_day_uses_middle_of_the_segment():
    assert time_for_calc(None, None, "part_of_day", "morning") == (9, 0)
    assert time_for_calc(None, None, "part_of_day", "night") == (3, 0)
    assert time_for_calc(None, None, "part_of_day", "day") == (15, 0)
    assert time_for_calc(None, None, "part_of_day", "evening") == (21, 0)


def test_part_of_day_without_value_defaults_to_morning_not_noon_silently():
    """Нет значения — берём утро, но это видно в ответе: 09:00, а не 12:00."""
    assert time_for_calc(None, None, "part_of_day", None) == (9, 0)


def test_exact_and_approx_use_given_time():
    assert time_for_calc(7, 45, "exact", None) == (7, 45)
    assert time_for_calc(7, 45, "approx", None) == (7, 45)


# ---------- Асцендент ----------

def test_ascendant_is_reliable_only_for_exact_and_approx():
    assert asc_is_reliable("exact") is True
    assert asc_is_reliable("approx") is True
    assert asc_is_reliable("part_of_day") is False
    assert asc_is_reliable("unknown") is False


# ---------- края диапазона ----------

def test_edges_wrap_around_midnight():
    before, after = edges(0, 30, 60)
    assert before[2] == "23:30"
    assert after[2] == "01:30"


def test_edges_for_half_hour_range():
    before, after = edges(9, 0, 30)
    assert before[2] == "08:30"
    assert after[2] == "09:30"


# ---------- текст предупреждения ----------

def test_exact_time_has_no_warning():
    assert build_time_note("exact", 9, 0) is None


def test_approx_with_same_sign_says_it_does_not_affect_impression():
    note = build_time_note(
        "approx", 9, 0, range_minutes=60,
        asc_before={"time": "08:00", "sign": "Рак"},
        asc_after={"time": "10:00", "sign": "Рак"},
    )
    text = " ".join(note["lines"])
    assert "одном знаке" in text
    assert "не влияет" in text


def test_approx_with_different_signs_names_both_signs():
    note = build_time_note(
        "approx", 9, 0, range_minutes=60,
        asc_before={"time": "08:00", "sign": "Рак"},
        asc_after={"time": "10:00", "sign": "Лев"},
    )
    text = " ".join(note["lines"])
    assert "08:00" in text and "Рак" in text
    assert "10:00" in text and "Лев" in text
    assert "может быть другим" in text


def test_part_of_day_note_does_not_repeat_headline():
    """Заголовок и первый абзац не должны начинаться одинаково."""
    note = build_time_note("part_of_day", 9, 0, day_part="morning")
    assert not note["lines"][0].startswith("Время рождения известно только как")


def test_part_of_day_note_explains_what_is_missing():
    note = build_time_note("part_of_day", 9, 0, day_part="morning")
    text = " ".join(note["lines"])
    assert "утро" in note["headline"]
    assert "Асцендент" in text
    assert "не включено" in text


def test_unknown_time_note_says_thirteen_spheres_are_complete():
    note = build_time_note("unknown", None, None)
    text = " ".join(note["lines"])
    assert "тринадцать тем" in text
    assert "посчитаны полностью" in text


def test_moon_warning_appears_only_when_moon_really_changes_sign():
    same = build_time_note("unknown", None, None, moon_before="Козерог", moon_after="Козерог")
    assert not any("Луна" in l for l in same["lines"])

    diff = build_time_note("unknown", None, None, moon_before="Козерог", moon_after="Водолей")
    assert any("Луна" in l for l in diff["lines"])


def test_half_hour_range_never_promises_hours():
    """Формулировка о разбросе не должна путать минуты и часы."""
    note = build_time_note("approx", 9, 0, range_minutes=30)
    text = " ".join(note["lines"])
    assert "часа" not in text or "30 минут" in text


# ---------- наборы значений ----------

def test_ranges_and_day_parts_are_stable():
    assert RANGES == (30, 60, 120)
    assert set(DAY_PARTS) == {"night", "morning", "day", "evening"}
    assert set(ACCURACIES) == {"exact", "approx", "part_of_day", "unknown"}


# ---------- проверка через HTTP: как это видит сайт ----------

@pytest.fixture(scope="module")
def api():
    pytest.importorskip("httpx", reason="нет httpx — проверки HTTP пропущены")
    # В контейнере starlette 0.36.3 передаёт app в httpx.Client позиционно,
    # а httpx этого не принимает. Тот же обход, что в test_api_contract.py.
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
    "timezone": "Europe/Moscow", "latitude": 59.93, "longitude": 30.31,
}


def test_api_exact_time_has_no_note(api):
    r = api.post("/api/reading", json={**BIRTH, "hour": 9, "minute": 0, "time_accuracy": "exact"})
    assert r.status_code == 200
    d = r.json()
    assert d["time_note"] is None
    assert d["asc_reliable"] is True


def test_api_approx_time_keeps_link_and_adds_note(api):
    r = api.post("/api/reading", json={
        **BIRTH, "hour": 9, "minute": 0,
        "time_accuracy": "approx", "time_range_minutes": 60,
    })
    assert r.status_code == 200
    d = r.json()
    assert d["time_note"]["kind"] == "approx"
    assert d["asc_reliable"] is True
    character = [s for s in d["sections"] if s["key"] == "character"][0]
    # при приблизительном времени связка остаётся (считаем по середине)
    assert character["link_text"]


def test_api_part_of_day_drops_ascendant_link(api):
    r = api.post("/api/reading", json={
        **BIRTH, "time_accuracy": "part_of_day", "day_part": "morning",
    })
    assert r.status_code == 200
    d = r.json()
    assert d["asc_reliable"] is False
    assert d["time_note"]["kind"] == "part_of_day"
    character = [s for s in d["sections"] if s["key"] == "character"][0]
    assert character["link_text"] is None
    assert character["link_suppressed"] == "Асцендент"
    # остальные сферы на месте
    assert d["sections_count"] == 14


def test_api_unknown_time_is_honest(api):
    r = api.post("/api/reading", json={**BIRTH, "time_accuracy": "unknown"})
    assert r.status_code == 200
    d = r.json()
    assert d["asc_reliable"] is False
    assert d["time_resolved"] is None
    assert "не указано" in d["time_note"]["headline"]
    # предупреждение обязано попасть в сплошной текст, иначе потеряется в PDF
    assert "Время рождения не указано" in d["text"]


def test_api_rejects_bad_accuracy(api):
    r = api.post("/api/reading", json={**BIRTH, "hour": 9, "time_accuracy": "примерно"})
    assert r.status_code == 422


def test_api_rejects_bad_range(api):
    r = api.post("/api/reading", json={
        **BIRTH, "hour": 9, "time_accuracy": "approx", "time_range_minutes": 45,
    })
    assert r.status_code == 422


def test_api_rejects_bad_day_part(api):
    r = api.post("/api/reading", json={
        **BIRTH, "time_accuracy": "part_of_day", "day_part": "полдень",
    })
    assert r.status_code == 422


def test_api_old_client_without_time_still_works(api):
    """Старый клиент не присылает accuracy и не заполняет время — не должно быть 500."""
    r = api.post("/api/reading", json=BIRTH)
    assert r.status_code == 200
    d = r.json()
    assert d["time_accuracy"] == "unknown"
    assert d["asc_reliable"] is False
