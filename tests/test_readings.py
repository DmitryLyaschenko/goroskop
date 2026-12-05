"""
Общие тесты слоя разбора: проверяем все готовые сферы одинаково.

Пока сфер две — «Любовь» и «Характер». Тест перебирает реестр,
поэтому новые сферы проверяются без правки этого файла.
"""

import pytest

from app.core.readings import SPHERES

SIGNS = [
    "Овен", "Телец", "Близнецы", "Рак", "Лев", "Дева",
    "Весы", "Скорпион", "Стрелец", "Козерог", "Водолей", "Рыбы",
]
REQUIRED = ("head", "lead", "body", "strength", "risk", "advice")


def test_registry_not_empty():
    assert SPHERES, "реестр сфер пуст"


@pytest.mark.parametrize("name", list(SPHERES))
def test_sphere_complete(name):
    """В каждой сфере все 12 знаков и все поля заполнены."""
    sphere = SPHERES[name]
    texts = sphere["texts"]
    assert sorted(texts) == sorted(SIGNS), f"{name}: набор знаков не полный"
    for sign in SIGNS:
        for field in REQUIRED:
            assert texts[sign].get(field), f"{name}/{sign}: пустое {field}"


@pytest.mark.parametrize("name", list(SPHERES))
def test_sphere_body_length(name):
    """Текст сферы — разбор, а не карточка: не короче 700 знаков."""
    for sign, card in SPHERES[name]["texts"].items():
        assert len(card["body"]) >= 700, f"{name}/{sign}: {len(card['body'])} знаков"


@pytest.mark.parametrize("name", list(SPHERES))
def test_sphere_paragraphs(name):
    for sign, card in SPHERES[name]["texts"].items():
        assert card["body"].count("\n\n") >= 3, f"{name}/{sign}: меньше четырёх абзацев"


@pytest.mark.parametrize("name", list(SPHERES))
def test_heads_unique_within_sphere(name):
    heads = [c["head"] for c in SPHERES[name]["texts"].values()]
    assert len(set(heads)) == len(heads), f"{name}: повторяются заголовки"


@pytest.mark.parametrize("name", list(SPHERES))
def test_links_cover_all_pairs(name):
    """Для любой пары стихий должна находиться связка."""
    link = SPHERES[name]["link"]
    for a in SIGNS:
        for b in SIGNS:
            assert link(a, b), f"{name}: нет связки {a} + {b}"


@pytest.mark.parametrize("name", list(SPHERES))
def test_link_unknown_sign(name):
    assert SPHERES[name]["link"]("Овен", "Змееносец") is None


@pytest.mark.parametrize("name", list(SPHERES))
def test_all_spheres_have_distinct_heads(name):
    """
    Заголовки соседних сфер не должны совпадать — иначе разделы
    сливаются в один.
    """
    heads = {c["head"] for c in SPHERES[name]["texts"].values()}
    for other, data in SPHERES.items():
        if other == name:
            continue
        other_heads = {c["head"] for c in data["texts"].values()}
        assert not (heads & other_heads), f"{name} и {other}: общие заголовки {heads & other_heads}"
