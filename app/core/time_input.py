# app/core/time_input.py
"""Время рождения: как из ответа пользователя получить время для расчёта.

Пользователь может не знать время рождения или знать его приблизительно.
Раньше сайт в этом случае молча подставлял полдень и ничего не объяснял.
Теперь пользователь выбирает вид неизвестности, а расчёт и текст
предупреждения строятся здесь, в одном месте — чтобы интерфейс и API
не расходились в формулировках.

Виды ответа (accuracy):
  exact        — точное время (час и минуты известны)
  approx       — приблизительное: час помнит, минуты нет; плюс разброс
  part_of_day  — знает только часть суток (ночь/утро/день/вечер)
  unknown      — не знает совсем
"""

from typing import Optional

# Части суток: границы и середина отрезка.
DAY_PARTS = {
    "night":   {"title": "ночь",  "h_from": 0,  "h_to": 6,  "mid": 3},
    "morning": {"title": "утро",  "h_from": 6,  "h_to": 12, "mid": 9},
    "day":     {"title": "день",  "h_from": 12, "h_to": 18, "mid": 15},
    "evening": {"title": "вечер", "h_from": 18, "h_to": 24, "mid": 21},
}

ACCURACIES = ("exact", "approx", "part_of_day", "unknown")

# Разброс для приблизительного времени — минуты.
RANGES = (30, 60, 120)

# Насколько может уехать Луна. За сутки она проходит около 13 градусов,
# то есть знак меняет примерно раз в двое с половиной суток. Поэтому
# при разбросе до двух часов это редкость, а при «части суток» — реально.
MOON_NOTE_FROM_MINUTES = 120


def normalize_accuracy(value: Optional[str], hour: Optional[int]) -> str:
    """Приводит ответ к одному из четырёх видов.

    Если время не передано вовсе, никакой «точности» быть не может —
    это всегда «не знаю», даже если клиент прислал accuracy=exact.
    Так старый клиент, который просто не заполнил время, получает
    честный ответ, а не молчаливый полдень.
    """
    # «Только часть суток» — самостоятельный ответ, часы для него не нужны.
    if value == "part_of_day":
        return "part_of_day"
    if value == "unknown":
        return "unknown"
    if hour is None:
        return "unknown"
    if value in ("exact", "approx"):
        return value
    return "exact"


def time_for_calc(hour: Optional[int], minute: Optional[int],
                  accuracy: str, day_part: Optional[str]) -> tuple:
    """Возвращает (час, минута) для расчёта карты.

    Для «части суток» берём середину отрезка: это самое близкое к правде,
    что можно предположить, и это же значение показывается пользователю.
    Для «не знаю» возвращаем (None, None) — карта посчитается без домов
    и Асцендента, как и должно быть.
    """
    if accuracy == "unknown":
        return None, None
    if accuracy == "part_of_day":
        part = DAY_PARTS.get(day_part or "morning") or DAY_PARTS["morning"]
        return part["mid"], 0
    return hour, (minute or 0)


def asc_is_reliable(accuracy: str) -> bool:
    """Можно ли показывать связку с Асцендентом.

    При точном и приблизительном времени — можно (при приблизительном
    показываем середину и предупреждаем словами). При «части суток»
    и «не знаю» — нельзя: за три часа Асцендент меняет знак всегда.
    """
    return accuracy in ("exact", "approx")


def edges(hour: int, minute: int, range_minutes: int) -> list:
    """Два края диапазона: (час, минута, подпись «ЧЧ:ММ»)."""
    total = hour * 60 + (minute or 0)
    out = []
    for delta in (-range_minutes, range_minutes):
        m = (total + delta) % (24 * 60)
        h, mi = divmod(m, 60)
        out.append((h, mi, f"{h:02d}:{mi:02d}"))
    return out


def _hhmm(hour: int, minute: int) -> str:
    return f"{hour:02d}:{(minute or 0):02d}"


def build_time_note(accuracy: str,
                    calc_hour: Optional[int],
                    calc_minute: Optional[int],
                    range_minutes: Optional[int] = None,
                    day_part: Optional[str] = None,
                    asc_before: Optional[dict] = None,
                    asc_after: Optional[dict] = None,
                    moon_before: Optional[str] = None,
                    moon_after: Optional[str] = None,
                    for_chart: bool = False) -> Optional[dict]:
    """Текст предупреждения над разбором.

    Возвращает None, если предупреждать не о чем (точное время).
    Иначе — {kind, headline, lines} для показа и для текстовой версии.

    for_chart — те же предупреждения для натальной карты. Отличаются словами:
    в разборе четырнадцати сфер есть «впечатление о вас» и «связки», а в карте
    ничего этого нет, зато есть дома. Одинаковый текст в двух разных разделах
    читался бы как ошибка.
    """
    if accuracy == "exact":
        return None

    if for_chart:
        return _chart_time_note(
            accuracy, calc_hour, calc_minute, range_minutes, day_part,
            moon_before, moon_after,
        )

    # --- приблизительное время ---
    if accuracy == "approx":
        mid = _hhmm(calc_hour, calc_minute or 0)
        span = range_minutes or 60
        same = bool(asc_before and asc_after and asc_before.get("sign") == asc_after.get("sign"))

        if same:
            lines = [
                f"Разбор посчитан на {mid}. При {asc_before['time']} и при "
                f"{asc_after['time']} Асцендент остаётся в одном знаке — "
                f"значит, на впечатление о вас это не влияет.",
            ]
            return {
                "kind": "approx",
                "headline": "Время рождения указано приблизительно",
                "lines": lines,
            }

        lines = []
        if asc_before and asc_after:
            lines.append(
                f"Разбор посчитан на {mid}. При {asc_before['time']} Асцендент — "
                f"{asc_before['sign']}, при {asc_after['time']} — {asc_after['sign']}."
            )
            lines.append(
                "Если настоящее время ближе к краю диапазона, впечатление, "
                "которое вы производите на других, может быть другим."
            )
        else:
            lines.append(
                f"Разбор посчитан на {mid}. Ошибка в пределах "
                f"{_span_words(span)} может изменить впечатление, "
                f"которое вы производите на других."
            )
        return {
            "kind": "approx",
            "headline": "Время рождения указано приблизительно",
            "lines": lines,
        }

    # --- только часть суток ---
    if accuracy == "part_of_day":
        part = DAY_PARTS.get(day_part or "morning") or DAY_PARTS["morning"]
        mid = _hhmm(part["mid"], 0)
        # Заголовок уже говорит «известно только как утро» — второй раз
        # ту же фразу в тексте не повторяем.
        lines = [
            f"Разбор посчитан на {mid} — середину этого отрезка.",
            "Асцендент при таком разбросе меняется всегда, поэтому впечатление, "
            "которое вы производите на других, в разбор не включено.",
        ]
        moon = _moon_line(moon_before, moon_after)
        if moon:
            lines.append(moon)
        return {
            "kind": "part_of_day",
            "headline": f"Время рождения известно только как «{part['title']}»",
            "lines": lines,
        }

    # --- не знает совсем ---
    lines = [
        "Разбор не включает впечатление, которое вы производите на других: "
        "без времени эта часть невозможна.",
        "Остальные тринадцать тем от времени не зависят и посчитаны полностью.",
    ]
    moon = _moon_line(moon_before, moon_after)
    if moon:
        lines.append(moon)
    return {
        "kind": "unknown",
        "headline": "Время рождения не указано",
        "lines": lines,
    }


def _chart_time_note(accuracy: str,
                     calc_hour: Optional[int],
                     calc_minute: Optional[int],
                     range_minutes: Optional[int],
                     day_part: Optional[str],
                     moon_before: Optional[str],
                     moon_after: Optional[str]) -> Optional[dict]:
    """Предупреждение о времени для натальной карты (без слов «разбор» и «впечатление»)."""
    # При неизвестном времени часов нет вовсе — строку с временем не строим.
    mid = _hhmm(calc_hour, calc_minute or 0) if calc_hour is not None else None

    if accuracy == "approx":
        span = range_minutes or 60
        return {
            "kind": "approx",
            "headline": "Время рождения указано приблизительно",
            "lines": [
                f"Дома и Асцендент посчитаны на {mid} — по указанному вами времени.",
                f"Ошибка в пределах {_span_words(span)} может сдвинуть дома "
                f"и Асцендент, а вместе с ними и связки, которые на них опираются.",
            ],
        }

    if accuracy == "part_of_day":
        part = DAY_PARTS.get(day_part or "morning") or DAY_PARTS["morning"]
        mid = _hhmm(part["mid"], 0)
        lines = [
            f"Дома и Асцендент посчитаны на {mid} — середину этого отрезка.",
            "При таком разбросе Асцендент меняется всегда, поэтому связки "
            "по нему в разборе не приводятся, а на карте он показан условно.",
        ]
        moon = _moon_line(moon_before, moon_after)
        if moon:
            lines.append(moon)
        return {
            "kind": "part_of_day",
            "headline": f"Время рождения известно только как «{part['title']}»",
            "lines": lines,
        }

    lines = [
        "Дома и Асцендент не посчитаны: без времени рождения их не определить.",
        "Остальные темы от времени не зависят и посчитаны полностью.",
    ]
    moon = _moon_line(moon_before, moon_after)
    if moon:
        lines.append(moon)
    return {
        "kind": "unknown",
        "headline": "Время рождения не указано",
        "lines": lines,
    }


def _span_words(minutes: int) -> str:
    if minutes % 60 == 0:
        hours = minutes // 60
        return f"{hours} часа" if hours < 5 else f"{hours} часов"
    return f"{minutes} минут"


def _moon_line(before: Optional[str], after: Optional[str]) -> Optional[str]:
    """Строка про Луну — только если она правда могла перейти в соседний знак."""
    if before and after and before != after:
        return (
            f"Кроме того, Луна могла перейти в соседний знак: в начале отрезка "
            f"она — {before}, в конце — {after}. Тогда отличались бы темы "
            f"«Чувства и внутренняя опора» и «Дом и корни»."
        )
    return None
