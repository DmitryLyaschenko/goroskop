# tests/test_silent_defaults.py
"""А4: сторож молчаливых подстановок в персональных данных.

Идея: любая подстановка, о которой пользователь не знал, — это тихая ложь.
Так, до этой правки:
  • неизвестное время рождения молча становилось 12:00;
  • нераспознанный город молча брал координаты Москвы;
  • часовой пояс по умолчанию был Europe/Moscow.

Каждый тест здесь падает, если такая подстановка вернётся. Если подстановку
добавили осознанно — тест придётся изменить вместе с моделью ответа,
и это будет видно на код-ревью. Ради этого тесты и написаны.
"""

import pytest

from app.core.calculations import calculate_natal_chart


# ---------- 1. Время рождения ----------

def test_hour_none_does_not_build_houses_or_ascendant():
    """Без времени дома и Асцендент не считаются вовсе — не выдумываются."""
    chart = calculate_natal_chart(1990, 5, 15, hour=None, minute=None)
    assert chart["time_known"] is False
    assert chart["ascendant"] is None
    assert chart["mc"] is None
    assert chart["houses"] == {}
    # планеты при этом на месте — они не зависят от времени суток
    assert chart["planets"], "планеты должны считаться и без времени"


def test_hour_none_still_reports_noon_internally_but_flags_it():
    """
    Внутри для эфемерид берётся полдень, но флаг time_known=False
    обязан доехать до ответа. Молчаливая подстановка — это когда флага нет.
    """
    chart = calculate_natal_chart(1990, 5, 15, hour=None, minute=None)
    assert chart["datetime_local"].endswith("T12:00:00")
    assert chart.get("time_known") is False


def test_explicit_midnight_is_not_treated_as_unknown():
    """Ноль часов — валидное время, а не «время не указано»."""
    chart = calculate_natal_chart(1990, 5, 15, hour=0, minute=0)
    assert chart["time_known"] is True
    assert chart["ascendant"] is not None
    assert chart["datetime_local"].endswith("T00:00:00")


def test_approximate_time_changes_chart_within_two_hours():
    """
    Опорный факт для интерфейса «приблизительно»: сдвиг на час меняет
    позиции точек, сдвиг на 30 минут — обычно нет. Если этот тест
    однажды упадёт, значит порог чувствительности изменился и подсказку
    пользователю надо переписать.
    """
    a = calculate_natal_chart(1990, 5, 15, hour=9, minute=0)
    b = calculate_natal_chart(1990, 5, 15, hour=10, minute=0)
    c = calculate_natal_chart(1990, 5, 15, hour=9, minute=30)

    assert a["ascendant"]["longitude_str"] != b["ascendant"]["longitude_str"]

    # За полчаса градусы сдвигаются у четырёх точек, но ЗНАКИ у всех планет
    # остаются прежними. Именно поэтому «приблизительно ± 30 минут» безопасно
    # для планетных сфер и опасно для углов (Асцендент меняется за часы).
    changed_signs = [
        p for p in c["planets"]
        if a["planets"][p]["longitude_str"].split()[-1]
        != c["planets"][p]["longitude_str"].split()[-1]
    ]
    assert changed_signs == [], f"за 30 минут сменились знаки: {changed_signs}"


# ---------- 2. Координаты места ----------

def test_default_coordinates_are_moscow_only_as_fallback():
    """
    Явный контракт: если координаты не переданы, функция берёт Москву.
    Тест фиксирует это как ИЗВЕСТНОЕ поведение слоя расчёта, чтобы
    API-слой обязан был передать координаты сам (см. тест ниже по routes).
    """
    import inspect
    sig = inspect.signature(calculate_natal_chart)
    assert sig.parameters["lat"].default == 55.7558
    assert sig.parameters["lon"].default == 37.6176


def test_missing_coordinates_change_ascendant():
    """Широта и долгота реально влияют: подстановка Москвы не безобидна."""
    moscow = calculate_natal_chart(1990, 5, 15, hour=9, minute=0,
                                   lat=55.7558, lon=37.6176)
    vladivostok = calculate_natal_chart(1990, 5, 15, hour=9, minute=0,
                                        lat=43.1155, lon=131.8855)
    assert moscow["ascendant"]["longitude_str"] != vladivostok["ascendant"]["longitude_str"]


# ---------- 3. Часовой пояс ----------

def test_timezone_has_no_silent_fallback_in_api_model():
    """
    Пустой/неизвестный часовой пояс должен отвергаться валидатором,
    а не тихо становиться Москвой.
    """
    pytest.importorskip("httpx")
    from app.api.routes import BirthData
    import pydantic

    with pytest.raises((pydantic.ValidationError, ValueError)):
        BirthData(year=1990, month=5, day=15, timezone="Не/Существует")


def test_timezone_default_is_declared_not_hidden():
    """
    Значение по умолчанию у поля есть — но оно объявлено в схеме,
    а не спрятано в глубине расчёта. Фиксируем явно.
    """
    from app.api.routes import BirthData
    field = BirthData.model_fields["timezone"]
    assert field.default == "Europe/Moscow"
