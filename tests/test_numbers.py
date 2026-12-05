# tests/test_numbers.py
"""Числа и матрица судьбы: расчёты по правилам методики.

Проверяем правила, а не «функция вернула число»:
  • свёртка цифр и мастер-числа 11/22
  • формула квадрата Пифагора до 2000 и после 2000
  • «Ъ»/«Ь» в именах не считаются
  • личный год всегда в цикле 1–9
  • арканы сводятся в диапазон 1–22, 22 = «Шут»
  • у каждого значения есть `how` — как получено
"""

import pytest

from app.core.numbers import (
    calculate_numbers,
    life_path,
    pythagoras_square,
    name_number,
    personal_year,
    reduce_number,
)
from app.core.matrix import (
    calculate_matrix,
    reduce_to_arcana,
    arcana_meaning,
    ARCANA,
)


# ---------- Свёртка чисел ----------

@pytest.mark.parametrize("n,expected", [
    (5, 5), (9, 9), (10, 1), (19, 1), (28, 1), (30, 3),
    (38, 2), (99, 9),
])
def test_reduce_plain(n, expected):
    assert reduce_number(n, keep_master=False) == expected


@pytest.mark.parametrize("master", [11, 22])
def test_master_numbers_kept(master):
    """11 и 22 не сокращаются, если keep_master=True."""
    assert reduce_number(master, keep_master=True) == master


def test_master_numbers_not_kept_when_disabled():
    """В личном году мастер-числа НЕ сохраняются — год всегда 1–9."""
    assert reduce_number(11, keep_master=False) == 2
    assert reduce_number(22, keep_master=False) == 4


# ---------- Жизненный путь ----------

def test_life_path_known_date():
    """15.05.1990: 1+5+0+5+1+9+9+0 = 30 → 3."""
    r = life_path(15, 5, 1990)
    assert r["value"] == 3
    assert r["sum_of_digits"] == 30
    assert "how" in r and "30" in r["how"]


@pytest.mark.parametrize("day,month,year", [
    (29, 11, 1980),   # может дать 11 или 22
    (11, 11, 1979),
    (22, 4, 1988),
])
def test_life_path_master_range(day, month, year):
    """Жизненный путь всегда однозначный или мастер-число."""
    r = life_path(day, month, year)
    assert r["value"] in list(range(1, 10)) + [11, 22], f"получилось {r['value']}"


def test_life_path_has_steps():
    """Промежуточные шаги записаны — видно, как получено."""
    r = life_path(15, 5, 1990)
    assert r["steps"][0] == 30
    assert r["steps"][-1] == 3


# ---------- Квадрат Пифагора ----------

def test_pythagoras_before_2000():
    """До 2000: третье число = первое − 2 × первая цифра даты."""
    p = pythagoras_square(15, 5, 1990)
    w = p["workers"]
    # Дата: 15051990, первая цифра 1, первое число = 30
    assert w["first"]["value"] == 30
    assert w["second"]["value"] == 3
    assert w["third"]["value"] == 30 - 2 * 1  # = 28
    assert w["fourth"]["value"] == 10


def test_pythagoras_after_2000_uses_plus_19():
    """
    После 2000 формула другая: третье число = первое + 19.
    Это ключевое отличие, на котором ломаются копии калькуляторов.
    """
    p = pythagoras_square(10, 3, 2005)
    w = p["workers"]
    assert w["first"]["value"] == 11   # 1+0+0+3+2+0+0+5 = 11
    assert w["third"]["value"] == 11 + 19  # = 30
    assert "19" in w["third"]["how"]


def test_pythagoras_2000_boundary():
    """Ровно 2000 год попадает в «после 2000»."""
    p = pythagoras_square(1, 1, 2000)
    assert "+ 19" in p["workers"]["third"]["how"]


def test_pythagoras_cells_complete():
    """Все девять ячеек присутствуют, даже пустые."""
    p = pythagoras_square(15, 5, 1990)
    assert set(p["cells"].keys()) == {str(i) for i in range(1, 10)}
    assert all(isinstance(v, int) and v >= 0 for v in p["cells"].values())


def test_pythagoras_digits_count_matches():
    """Сумма по ячейкам равна количеству НЕнулевых цифр: нули в ячейки не идут."""
    p = pythagoras_square(15, 5, 1990)
    non_zero = sum(1 for d in p["all_digits"] if d != "0")
    assert sum(p["cells"].values()) == non_zero


# ---------- Число имени ----------

def test_name_number_soft_sign_not_counted():
    """«Ь» не считается: Ольга и Олга должны дать одинаковое число."""
    a = name_number("Ольга")
    b = name_number("Олга")
    assert a["value"] == b["value"], "мягкий знак попал в расчёт"
    assert "ь" in a["how"]


def test_name_number_hard_sign_not_counted():
    """«Ъ» тоже не считается."""
    a = name_number("Подъезд")
    b = name_number("Подезд")
    assert a["value"] == b["value"]


def test_name_number_empty():
    """Имя без считаемых букв — честный отказ, а не ноль."""
    r = name_number("ЬЬЬ")
    assert r["value"] is None


def test_name_number_known():
    """«Дмитрий»: д5+м5+и1+т2+р9+и1+й2 = 25 → 7."""
    r = name_number("Дмитрий")
    assert r["letter_sum"] == 25
    assert r["value"] == 7


# ---------- Личный год ----------

@pytest.mark.parametrize("year", [2020, 2021, 2022, 2023, 2024, 2025, 2026])
def test_personal_year_in_cycle(year):
    """Личный год всегда 1–9, никогда не 11 или 22."""
    r = personal_year(15, 5, year)
    assert 1 <= r["value"] <= 9, f"в {year} получилось {r['value']}"


# ---------- Арканы ----------

@pytest.mark.parametrize("n,expected", [
    (1, 1), (22, 22), (23, 1), (44, 22), (45, 1), (100, 12),
])
def test_reduce_to_arcana(n, expected):
    assert reduce_to_arcana(n) == expected


def test_arcana_never_zero():
    """Ноль превращается в аркан 22 («Шут»), а не остаётся нулём."""
    assert reduce_to_arcana(0) == 22
    assert reduce_to_arcana(44) == 22


def test_all_22_arcana_have_meaning():
    """В справочнике есть все 22 аркана с текстом."""
    assert len(ARCANA) == 22
    for n in range(1, 23):
        m = arcana_meaning(n)
        assert m["name"] and m["text"], f"аркан {n} без расшифровки"


# ---------- Матрица целиком ----------

def test_matrix_four_points():
    """Четыре ключевые точки, у каждой — значение, how и расшифровка."""
    m = calculate_matrix(15, 5, 1990)
    assert set(m["points"].keys()) == {"personal", "relationship", "money", "karma"}
    for key, point in m["points"].items():
        assert 1 <= point["value"] <= 22, f"{key}: аркан {point['value']} вне диапазона"
        assert "how" in point and point["how"]
        assert "title" in point


def test_matrix_has_method_note():
    """Матрица обязана предупреждать, что методики расходятся."""
    m = calculate_matrix(15, 5, 1990)
    assert "how" in m["method_note"].lower() or "расчёт" in m["method_note"].lower()


def test_matrix_deterministic():
    """Один и тот же вход даёт один и тот же результат."""
    a = calculate_matrix(15, 5, 1990)
    b = calculate_matrix(15, 5, 1990)
    assert a["points"]["personal"]["value"] == b["points"]["personal"]["value"]


# ---------- Полный разбор ----------

def test_calculate_numbers_complete():
    """Полный разбор содержит все обязательные части."""
    r = calculate_numbers(15, 5, 1990, name="Дмитрий", current_year=2026)
    for key in ["birth_date", "life_path", "birthday_number", "personal_year", "pythagoras", "name_number"]:
        assert key in r, f"нет поля {key}"
    assert r["birth_date"] == "15.05.1990"


def test_calculate_numbers_without_name():
    """Без имени поля name_number нет — не подставляем пустышку."""
    r = calculate_numbers(15, 5, 1990)
    assert "name_number" not in r
