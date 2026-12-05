"""
Числа: нумерология и квадрат Пифагора.

Считается строгим кодом, без LLM — иначе числа «поплывут» и человек
получит разные ответы при повторном запросе.

Правила (проверенные, из методики):
  • Складываем цифры даты рождения, пока не получим однозначное.
  • Мастер-числа 11 и 22 НЕ сокращаются — это исключение из правила.
  • Для рождённых после 2000 года классическая формула квадрата Пифагора
    не работает: третье рабочее число = первое + 19 (а не + 2×(первая цифра)).
  • «Ъ» и «Ь» в именах не считаются.
  • Личный год всегда в цикле 1–9 (мастер-числа здесь не сохраняются).

Каждое значение сопровождается полем `how` — как получено. Это требование
к честности: пользователь должен видеть, откуда взялось число, а не верить.
"""

from datetime import date
from typing import Dict, List, Optional

# Буквы русского алфавита → число (таблица Пифагора, адаптированная)
# Ъ и Ь исключены намеренно.
LETTER_VALUES = {
    "а": 1, "б": 2, "в": 3, "г": 4, "д": 5, "е": 6, "ё": 7, "ж": 8, "з": 9,
    "и": 1, "й": 2, "к": 3, "л": 4, "м": 5, "н": 6, "о": 7, "п": 8, "р": 9,
    "с": 1, "т": 2, "у": 3, "ф": 4, "х": 5, "ц": 6, "ч": 7, "ш": 8, "щ": 9,
    "ы": 1, "э": 2, "ю": 3, "я": 4,
}

MASTER_NUMBERS = {11, 22}


def _digits_sum(n: int) -> int:
    """Сумма цифр числа."""
    return sum(int(d) for d in str(abs(n)))


def reduce_number(n: int, keep_master: bool = True) -> int:
    """
    Сводит число к однозначному, складывая цифры.

    keep_master=True — 11 и 22 остаются как есть (мастер-числа).
    """
    while n > 9:
        if keep_master and n in MASTER_NUMBERS:
            return n
        n = _digits_sum(n)
    return n


def life_path(day: int, month: int, year: int) -> Dict:
    """
    Число жизненного пути — сумма всех цифр даты рождения.

    Считаем по цифрам, а не по «день+месяц+год» отдельно: это
    распространённая ошибка, при которой теряются мастер-числа.
    """
    raw = _digits_sum(day) + _digits_sum(month) + _digits_sum(year)
    total = raw
    # Складываем, пока не получим однозначное или мастер-число
    steps = [total]
    while total > 9 and total not in MASTER_NUMBERS:
        total = _digits_sum(total)
        steps.append(total)

    return {
        "value": total,
        "raw_date": f"{day:02d}.{month:02d}.{year}",
        "sum_of_digits": raw,
        "steps": steps,
        "is_master": total in MASTER_NUMBERS,
        "how": (
            f"Сумма всех цифр даты рождения {day:02d}.{month:02d}.{year}: "
            f"{' + '.join(list(str(day).zfill(2) + str(month).zfill(2) + str(year)))} = {raw}"
            + (f", затем {' → '.join(str(s) for s in steps[1:])}" if len(steps) > 1 else "")
        ),
    }


def birthday_number(day: int) -> Dict:
    """Число дня рождения — только число месяца, сведённое к однозначному."""
    value = reduce_number(day)
    return {
        "value": value,
        "is_master": value in MASTER_NUMBERS,
        "how": f"День рождения {day}" + (f" → {value}" if day != value else " (уже однозначное)"),
    }


def pythagoras_square(day: int, month: int, year: int) -> Dict:
    """
    Квадрат Пифагора — психоматрица по дате рождения.

    Четыре рабочих числа:
      1-е: сумма всех цифр даты
      2-е: сумма цифр 1-го
      3-е: 1-е минус удвоенная первая цифра даты
           (для рождённых с 2000 года: 1-е ПЛЮС 19 — формула изменилась)
      4-е: сумма цифр 3-го

    Затем все цифры исходной даты и рабочих чисел раскладываются
    по ячейкам 1–9, и по количеству цифр в ячейке строится характеристика.
    """
    ds = str(day).zfill(2) + str(month).zfill(2) + str(year)
    first = sum(int(d) for d in ds)

    second = _digits_sum(first)

    # Ключевое различие: до 2000 и после 2000 считаются по-разному
    if year >= 2000:
        third = first + 19
        third_rule = "рождение с 2000 года: первое рабочее число + 19"
    else:
        third = first - 2 * int(ds[0])
        third_rule = f"рождение до 2000 года: первое рабочее число − 2 × {ds[0]}"

    fourth = _digits_sum(third)

    workers = [first, second, third, fourth]

    # Все цифры: дата + рабочие числа.
    # Нули в ячейки не попадают — ячейки только 1–9, но в строке
    # цифр они остаются (для наглядности в поле all_digits).
    all_digits = list(ds) + [d for w in workers for d in str(w)]

    cells = {}
    for n in range(1, 10):
        cells[str(n)] = all_digits.count(str(n))
    # Контроль: сумма по ячейкам = количество НЕнулевых цифр

    return {
        "workers": {
            "first": {"value": first, "how": f"сумма цифр даты {ds} = {first}"},
            "second": {"value": second, "how": f"сумма цифр {first} = {second}"},
            "third": {"value": third, "how": f"{third_rule} = {third}"},
            "fourth": {"value": fourth, "how": f"сумма цифр {third} = {fourth}"},
        },
        "cells": cells,
        "all_digits": "".join(all_digits),
        "how": (
            f"Рабочие числа: {first}, {second}, {third}, {fourth}. "
            f"Раскладка цифр {''.join(all_digits)} по ячейкам 1–9."
        ),
    }


def name_number(name: str) -> Dict:
    """
    Число имени — сумма числовых значений букв, сведённая к однозначному.
    «Ъ» и «Ь» не считаются.
    """
    clean = "".join(ch for ch in name.lower() if ch in LETTER_VALUES)
    if not clean:
        return {"value": None, "how": "в имени нет букв, которым соответствует число"}

    total = sum(LETTER_VALUES[ch] for ch in clean)
    value = reduce_number(total)

    skipped = [ch for ch in name.lower() if ch in ("ъ", "ь")]

    return {
        "value": value,
        "letter_sum": total,
        "letters_counted": len(clean),
        "is_master": value in MASTER_NUMBERS,
        "how": (
            f"Сумма букв имени «{name}» = {total}"
            + (f" → {value}" if total != value else "")
            + (f". Не считались: {', '.join(skipped)}" if skipped else "")
        ),
    }


def personal_year(day: int, month: int, current_year: int) -> Dict:
    """
    Личный год — всегда в цикле 1–9.

    Считается от дня и месяца рождения плюс текущий год.
    Мастер-числа здесь НЕ сохраняются: год всегда 1–9 по определению цикла.
    """
    raw = _digits_sum(day) + _digits_sum(month) + _digits_sum(current_year)
    value = reduce_number(raw, keep_master=False)

    return {
        "value": value,
        "year": current_year,
        "how": (
            f"День и месяц рождения ({day:02d}.{month:02d}) + {current_year}: "
            f"сумма цифр = {raw}, сводим к 1–9 → {value}"
        ),
    }


def calculate_numbers(
    day: int, month: int, year: int,
    name: Optional[str] = None,
    current_year: Optional[int] = None,
) -> Dict:
    """
    Полный числовой разбор: всё, что считается по дате рождения и имени.
    """
    today_year = current_year or date.today().year

    result = {
        "birth_date": f"{day:02d}.{month:02d}.{year}",
        "life_path": life_path(day, month, year),
        "birthday_number": birthday_number(day),
        "personal_year": personal_year(day, month, today_year),
        "pythagoras": pythagoras_square(day, month, year),
    }

    if name:
        result["name_number"] = name_number(name)

    return result


# ---------- Смысловые расшифровки ----------
# Держим отдельно от расчёта: числа считает код, значения — справочник.
# Так проверка расчётов не зависит от текстов.

LIFE_PATH_MEANINGS = {
    1: {"title": "Ведущий", "text": "Самостоятельность и инициатива. Вы привыкли решать сами и плохо переносите, когда за вас что-то решают. Сильная сторона — способность начать с нуля. Теневая — трудность в просьбах о помощи."},
    2: {"title": "Партнёр", "text": "Чувствительность к другому и умение договариваться. Вы замечаете настроение раньше слов. Сильная сторона — дипломатия. Теневая — склонность уступать там, где не надо."},
    3: {"title": "Выражающий", "text": "Потребность говорить, показывать, создавать. Сильная сторона — лёгкость в контакте и в идеях. Теневая — распыление: начали много, довели мало."},
    4: {"title": "Строитель", "text": "Порядок, надёжность, система. Вы делаете то, что обещали. Сильная сторона — на вас можно положиться. Теневая — упрямство и страх перемен."},
    5: {"title": "Свободный", "text": "Потребность в движении и новизне. Сильная сторона — гибкость и адаптация. Теневая — трудность с обязательствами и доведением до конца."},
    6: {"title": "Заботящийся", "text": "Ответственность за близких, чувство дома. Сильная сторона — умение создать уют и поддержку. Теневая — гиперопека и жизнь чужими проблемами."},
    7: {"title": "Ищущий", "text": "Склонность к анализу, уединению, глубокому изучению. Сильная сторона — способность видеть суть. Теневая — отстранённость и недоверие."},
    8: {"title": "Управляющий", "text": "Отношение с властью, деньгами, масштабом. Сильная сторона — умение организовать и довести до результата. Теневая — жёсткость и страх потерять контроль."},
    9: {"title": "Отдающий", "text": "Широкий взгляд, сочувствие, служение. Сильная сторона — способность видеть картину целиком. Теневая — разочарование в людях и склонность спасать всех."},
    11: {"title": "Мастер-число 11: Проводник", "text": "Усиленная двойка: обострённая чувствительность и вдохновляющая сила. Мастер-число не сокращается. Сильная сторона — интуиция и умение вести за собой словом. Теневая — внутреннее напряжение между высоким запросом и бытовой реальностью."},
    22: {"title": "Мастер-число 22: Зодчий", "text": "Усиленная четвёрка: способность строить большое и надолго. Сильная сторона — соединение мечты с практикой. Теневая — давление собственных ожиданий и страх не справиться."},
}


def meaning_for(number: int) -> Dict:
    """Расшифровка числа. Если числа нет в справочнике — честно об этом говорит."""
    m = LIFE_PATH_MEANINGS.get(number)
    if m:
        return m
    return {"title": f"Число {number}", "text": "Расшифровки для этого числа нет в справочнике."}
