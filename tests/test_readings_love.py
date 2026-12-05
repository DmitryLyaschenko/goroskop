"""
Тесты разбора: сфера «Любовь и ценности».

Проверяем не литературный вкус, а целостность: все 12 знаков, полный
набор полей, объём текста и то, что связка находится для любой пары стихий.
"""

import pytest

from app.core.readings.love import LOVE, LOVE_LINKS, ELEMENTS, love_link

SIGNS = [
    "Овен", "Телец", "Близнецы", "Рак", "Лев", "Дева",
    "Весы", "Скорпион", "Стрелец", "Козерог", "Водолей", "Рыбы",
]
REQUIRED = ("head", "lead", "body", "strength", "risk", "advice")


def test_all_signs_present():
    assert sorted(LOVE) == sorted(SIGNS)


@pytest.mark.parametrize("sign", SIGNS)
def test_fields_filled(sign):
    card = LOVE[sign]
    for field in REQUIRED:
        assert card.get(field), f"{sign}: пустое {field}"
        assert isinstance(card[field], str)


@pytest.mark.parametrize("sign", SIGNS)
def test_body_is_long_and_paragraphs(sign):
    """
    Текст сферы — не карточка: минимум 700 знаков и четыре абзаца.
    Иначе это не разбор, а пересказ подсказки.
    """
    body = LOVE[sign]["body"]
    assert len(body) >= 700, f"{sign}: тело короткое ({len(body)})"
    assert body.count("\n\n") >= 3, f"{sign}: меньше четырёх абзацев"


@pytest.mark.parametrize("sign", SIGNS)
def test_no_card_wording_reuse(sign):
    """Тексты сфер не должны начинаться одинаково с шаблоном карточек."""
    body = LOVE[sign]["body"]
    assert not body.startswith("Венера в"), f"{sign}: текст начинается как карточка"


def test_heads_are_unique():
    """Заголовки не повторяются — иначе разделы сливаются."""
    heads = [c["head"] for c in LOVE.values()]
    assert len(set(heads)) == len(heads)


def test_elements_cover_all_signs():
    assert set(ELEMENTS) == set(SIGNS)
    assert set(ELEMENTS.values()) == {"огонь", "земля", "воздух", "вода"}


def test_links_cover_all_element_pairs():
    """Для любой пары стихий должна находиться связка."""
    for a in SIGNS:
        for b in SIGNS:
            assert love_link(a, b), f"нет связки: {a} + {b}"


def test_link_is_symmetric():
    """Порядок знаков не влияет на связку."""
    assert love_link("Овен", "Рыбы") == love_link("Рыбы", "Овен")
    assert love_link("Телец", "Дева") == love_link("Дева", "Телец")


def test_link_unknown_sign():
    assert love_link("Овен", "Змееносец") is None
    assert love_link("", "Овен") is None


def test_links_count():
    """
    Связок 10 — по числу сочетаний четырёх стихий с повторами.
    Больше не нужно: заголовки по 12×12 не оправданы.
    """
    assert len(LOVE_LINKS) == 10


def test_links_not_empty():
    for key, text in LOVE_LINKS.items():
        assert len(text) >= 150, f"{key}: связка короткая"
