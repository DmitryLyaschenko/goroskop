"""Место рождения: что известно и что из этого можно посчитать.

Три вида ответа:
  exact     — человек выбрал конкретный населённый пункт из списка;
  timezone  — помнит только часовой пояс (считаем по центру пояса, предупреждаем);
  unknown   — не знает совсем (карта без домов и Асцендента).

Раньше было хуже: если город не распознан, сайт молча брал координаты Москвы.
Для Омска это давало Асцендент 13°50′ Лев вместо 11°55′ Рак, а для Токио —
сдвиг всей карты на шесть часов.
"""

from typing import Optional

# Порядок важен для документации и тестов, поэтому кортеж, а не множество.
PLACE_ACCURACIES = ("exact", "timezone", "unknown")

# Представитель каждого пояса: город, по которому считаем, когда известен
# только пояс. Координаты — центр города. Подписи человеческие, не IANA.
TZ_HINTS = {
    "Europe/Kaliningrad": ("Калининград", 54.7104, 20.4522, "+2"),
    "Europe/Moscow": ("Москва", 55.7558, 37.6176, "+3"),
    "Europe/Minsk": ("Минск", 53.9006, 27.5590, "+3"),
    "Europe/Kiev": ("Киев", 50.4501, 30.5234, "+2"),
    "Europe/Simferopol": ("Симферополь", 44.9521, 34.1024, "+3"),
    "Europe/Chisinau": ("Кишинёв", 47.0105, 28.8638, "+2"),
    "Asia/Tbilisi": ("Тбилиси", 41.7151, 44.8271, "+4"),
    "Asia/Yerevan": ("Ереван", 40.1872, 44.5152, "+4"),
    "Asia/Baku": ("Баку", 40.4093, 49.8671, "+4"),
    "Asia/Almaty": ("Алматы", 43.2220, 76.8512, "+5"),
    "Asia/Tashkent": ("Ташкент", 41.2995, 69.2401, "+5"),
    "Asia/Bishkek": ("Бишкек", 42.8746, 74.5698, "+6"),
    "Europe/Samara": ("Самара", 53.1959, 50.1002, "+4"),
    "Asia/Yekaterinburg": ("Екатеринбург", 56.8389, 60.6057, "+5"),
    "Asia/Omsk": ("Омск", 54.9885, 73.3242, "+6"),
    "Asia/Novosibirsk": ("Новосибирск", 55.0084, 82.9357, "+7"),
    "Asia/Krasnoyarsk": ("Красноярск", 56.0153, 92.8932, "+7"),
    "Asia/Irkutsk": ("Иркутск", 52.2870, 104.3050, "+8"),
    "Asia/Yakutsk": ("Якутск", 62.0355, 129.6755, "+9"),
    "Asia/Vladivostok": ("Владивосток", 43.1155, 131.8855, "+10"),
    "Asia/Magadan": ("Магадан", 59.5638, 150.8035, "+11"),
    "Asia/Kamchatka": ("Петропавловск-Камчатский", 53.0452, 158.6483, "+12"),
    "Europe/Berlin": ("Берлин", 52.5200, 13.4050, "+1"),
    "Europe/London": ("Лондон", 51.5074, -0.1278, "+0"),
    "America/New_York": ("Нью-Йорк", 40.7128, -74.0060, "-5"),
    "America/Los_Angeles": ("Лос-Анджелес", 34.0522, -118.2437, "-8"),
    "Asia/Tokyo": ("Токио", 35.6769, 139.7639, "+9"),
    "Asia/Shanghai": ("Шанхай", 31.2304, 121.4737, "+8"),
    "Asia/Dubai": ("Дубай", 25.2048, 55.2708, "+4"),
    "Asia/Tel_Aviv": ("Тель-Авив", 32.0853, 34.7818, "+2"),
    "Australia/Sydney": ("Сидней", -33.8688, 151.2093, "+10"),
}

# Для подписи в интерфейсе: пояс, город-представитель и смещение.
ZONE_CHOICES = [
    {"tz": tz, "city": city, "offset": offset}
    for tz, (city, _lat, _lon, offset) in TZ_HINTS.items()
]


def normalize_place(
    value: Optional[str],
    latitude: Optional[float],
    longitude: Optional[float],
    timezone: str,
) -> dict:
    """Приводит ответ про место к одному из трёх видов и выдаёт координаты.

    Возвращает словарь:
      kind          — exact | timezone | unknown
      lat, lon      — координаты для расчёта (None, если место неизвестно)
      tz            — часовой пояс для расчёта
      center_city   — город-представитель пояса (для текста), либо None
      offset        — смещение пояса словами (для текста), либо None

    Правило: молчаливых подстановок нет. Если координат нет и человек
    не назвал пояс — это unknown, а не Москва.
    """
    kind = (value or "").strip().lower()

    has_coords = latitude is not None and longitude is not None

    # Старый клиент не присылает вид места: доверяем координатам, если они есть.
    if kind not in PLACE_ACCURACIES:
        kind = "exact" if has_coords else "unknown"

    if kind == "exact" and not has_coords:
        # Сказал «точное место», но координат нет — значит место потерялось.
        kind = "unknown"

    if kind == "exact":
        return {
            "kind": "exact",
            "lat": float(latitude),
            "lon": float(longitude),
            "tz": timezone,
            "center_city": None,
            "offset": None,
        }

    if kind == "timezone":
        city, lat, lon, offset = TZ_HINTS.get(timezone, (None, None, None, None))
        return {
            "kind": "timezone",
            "lat": lat,
            "lon": lon,
            "tz": timezone,
            "center_city": city,
            "offset": offset,
        }

    # unknown: координат нет вовсе — дома и Асцендент считать не из чего.
    return {
        "kind": "unknown",
        "lat": None,
        "lon": None,
        "tz": timezone,
        "center_city": None,
        "offset": None,
    }


def houses_are_reliable(place: dict) -> bool:
    """Дома надёжны только тогда, когда известен настоящий населённый пункт."""
    return place.get("kind") == "exact"


def build_place_note(place: dict) -> Optional[dict]:
    """Плашка про место рождения. Для точного места плашки нет."""
    kind = place.get("kind")

    if kind == "exact":
        return None

    if kind == "timezone":
        city = place.get("center_city") or "центру пояса"
        offset = place.get("offset")
        head = "Место рождения указано только часовым поясом"
        lines = [
            f"Разбор посчитан по центру пояса (UTC{offset}) — {city}." if offset
            else "Разбор посчитан по центру часового пояса.",
            "Если пояс указан неверно, ошибка сдвигает всю карту: не только дома "
            "и Асцендент, но и положение планет по знакам.",
            "Дома и Асцендент приблизительны: они зависят от точной широты "
            "и долготы, а не только от пояса.",
        ]
        return {"kind": "timezone", "headline": head, "lines": lines}

    head = "Место рождения не указано"
    lines = [
        "Карта посчитана по дате, без домов и Асцендента: без места рождения "
        "их не определить.",
        "Время рождения тоже не использовано: пока неизвестен пояс, «девять утра» "
        "не перевести во всемирное время.",
        "Планеты в знаках верны. Луна за сутки проходит 12–15 градусов, "
        "поэтому её знак может быть соседним.",
    ]
    return {"kind": "unknown", "headline": head, "lines": lines}
