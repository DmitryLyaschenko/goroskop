"""
Тесты карточек-подсказок.

Проверяем не смысл текстов (это редакторская работа), а полноту
и контракт: каждая комбинация есть, ни одно поле не пустое,
ключи канонические, отсутствие текста возвращает None, а не заглушку.
"""

import pytest

from app.core.cards import (
    BY_PLANET,
    BY_ANGLE,
    ASPECTS,
    PAIR_ORDER,
    PLANET_MEANING,
    HOUSE_MEANING,
    SIGNS,
    get_card,
    get_card_by_key,
    get_angle_card,
    get_aspect_card,
    resolve_pair,
    planets_in_signs,
    make_key,
    stats,
)

REQUIRED = ("head", "lead", "body", "plus", "minus")
PLANETS = [
    "Солнце", "Луна", "Меркурий", "Венера", "Марс",
    "Юпитер", "Сатурн", "Уран", "Нептун", "Плутон",
]


def test_signs_complete():
    """12 знаков, без пропусков и повторов."""
    assert len(SIGNS) == 12
    assert len(set(SIGNS)) == 12


def test_all_planets_covered():
    """Все 10 планет, по которым есть тексты, на месте."""
    assert sorted(BY_PLANET) == sorted(PLANETS)
    assert stats()["total_cards"] == 120


@pytest.mark.parametrize("planet", PLANETS)
def test_planet_has_all_signs(planet):
    """У каждой планеты — ровно 12 карточек, по одной на знак."""
    cards = BY_PLANET[planet]
    assert len(cards) == 12
    for sign in SIGNS:
        assert sign in cards, f"{planet}: нет знака {sign}"


@pytest.mark.parametrize("planet", PLANETS)
def test_planet_fields_filled(planet):
    """Ни одно поле карточки не пустое — пустая подсказка хуже отсутствия."""
    for sign in SIGNS:
        card = BY_PLANET[planet][sign]
        for field in REQUIRED:
            assert card.get(field), f"{planet} в {sign}: пустое поле {field}"
            assert isinstance(card[field], str)


@pytest.mark.parametrize("planet", PLANETS)
def test_planet_no_extra_keys(planet):
    """Лишних ключей нет — иначе они молча уедут во фронтенд."""
    for sign in SIGNS:
        extra = set(BY_PLANET[planet][sign]) - set(REQUIRED)
        assert not extra, f"{planet} в {sign}: лишние ключи {extra}"


@pytest.mark.parametrize("planet", PLANETS)
def test_body_is_two_paragraphs(planet):
    """Тело карточки — два абзаца и достаточная длина."""
    for sign in SIGNS:
        body = BY_PLANET[planet][sign]["body"]
        assert "\n\n" in body, f"{planet} в {sign}: тело без деления на абзацы"
        assert len(body) >= 180, f"{planet} в {sign}: тело короткое ({len(body)})"


def test_head_is_short():
    """Заголовок — короткая строка, он идёт в подпись к сектору карты."""
    for planet, cards in BY_PLANET.items():
        for sign, card in cards.items():
            assert len(card["head"]) <= 40, f"{planet} в {sign}: длинный head"
            assert "\n" not in card["head"]


def test_lead_is_one_phrase():
    """Лид — одна фраза без переноса строк."""
    for planet, cards in BY_PLANET.items():
        for sign, card in cards.items():
            assert "\n" not in card["lead"]
            assert len(card["lead"]) <= 120


def test_planet_meanings_complete():
    """Пояснение к каждой планете есть — оно нужно в подсказке."""
    for planet in PLANETS:
        assert PLANET_MEANING.get(planet)


def test_house_meanings_complete():
    """12 домов, у каждого пояснение."""
    assert sorted(HOUSE_MEANING) == list(range(1, 13))
    for n, text in HOUSE_MEANING.items():
        assert text, f"дом {n} без пояснения"


def test_get_card_returns_key():
    """Карточка приходит с ключом, планетой, знаком и пояснением."""
    card = get_card("Венера", "Телец")
    assert card["key"] == "Венера_Телец"
    assert card["planet"] == "Венера"
    assert card["sign"] == "Телец"
    assert card["planet_meaning"]
    for field in REQUIRED:
        assert card[field]


def test_get_card_unknown_planet():
    assert get_card("Сев.узел", "Овен") is None
    assert get_card("Плутон", "Змееносец") is None
    assert get_card("", "") is None


def test_make_key():
    assert make_key("Солнце", "Лев") == "Солнце_Лев"


def test_get_card_by_key():
    assert get_card_by_key("Солнце_Лев")["key"] == "Солнце_Лев"
    # Третий сегмент (дом) пока отбрасывается, но ключ принимается
    assert get_card_by_key("Солнце_Лев_5")["key"] == "Солнце_Лев"


def test_get_card_by_key_broken():
    assert get_card_by_key("") is None
    assert get_card_by_key("мусор") is None
    assert get_card_by_key("Солнце") is None
    assert get_card_by_key("Солнце_НетТакого") is None


@pytest.mark.parametrize("angle", ["ASC", "MC"])
def test_angle_cards_complete(angle):
    """У ASC и MC — по 12 карточек с полным набором полей."""
    cards = BY_ANGLE[angle]
    assert len(cards) == 12
    for sign in SIGNS:
        assert sign in cards, f"{angle}: нет знака {sign}"
        for field in REQUIRED:
            assert cards[sign].get(field), f"{angle} в {sign}: пустое {field}"


@pytest.mark.parametrize("angle", ["ASC", "MC"])
def test_get_angle_card(angle):
    card = get_angle_card(angle, "Овен")
    assert card["key"] == f"{angle}_Овен"
    assert card["angle"] == angle
    assert card["angle_meaning"]
    assert card["head"]


def test_get_angle_card_broken():
    assert get_angle_card("ASC", "Змееносец") is None
    assert get_angle_card("DSC", "Овен") is None


def test_aspects_complete():
    """У каждого аспекта все поля заполнены."""
    assert ASPECTS
    for key, card in ASPECTS.items():
        for field in REQUIRED:
            assert card.get(field), f"аспект {key}: пустое поле {field}"


def test_aspect_keys_canonical():
    """Ключи аспектов — канонические пары: младшая планета первой."""
    for key in ASPECTS:
        a, _, b = key.partition("-")
        assert a in PAIR_ORDER and b in PAIR_ORDER, f"{key}: неизвестная планета"
        assert PAIR_ORDER.index(a) < PAIR_ORDER.index(b), f"{key}: порядок не канонический"


def test_resolve_pair_both_orders():
    """Порядок планет в запросе не важен."""
    assert resolve_pair("Солнце", "Луна") == "Солнце-Луна"
    assert resolve_pair("Луна", "Солнце") == "Солнце-Луна"
    assert resolve_pair("Солнце", "Солнце") is None


def test_resolve_pair_unknown():
    assert resolve_pair("Сев.узел", "Солнце") is None
    assert resolve_pair("Луна", "Юпитер") is None  # текста для пары нет


def test_get_aspect_card_with_nature():
    """Тип угла добавляет пояснение, но не меняет текст."""
    card = get_aspect_card("Луна", "Солнце", "квадрат")
    assert card["key"] == "Солнце-Луна"
    assert card["planets"] == ["Солнце", "Луна"]
    assert card["aspect"] == "квадрат"
    assert "разные стороны" in card["nature"]


def test_get_aspect_card_without_aspect():
    card = get_aspect_card("Солнце", "Луна")
    assert card["aspect"] == ""
    assert card["nature"] == ""


def test_get_aspect_card_missing():
    assert get_aspect_card("Луна", "Юпитер") is None


def test_planets_in_signs_from_sign():
    """Карточки собираются по полю sign."""
    chart = {"planets": {"Солнце": {"sign": "Телец"}, "Луна": {"sign": "Рыбы"}}}
    cards = planets_in_signs(chart)
    assert sorted(cards) == ["Луна_Рыбы", "Солнце_Телец"]


def test_planets_in_signs_from_longitude():
    """Если знака нет — он вычисляется из долготы."""
    chart = {"planets": {"Марс": {"longitude": 95.4}}}  # Рак
    cards = planets_in_signs(chart)
    assert list(cards) == ["Марс_Рак"]


def test_planets_in_signs_skips_unknown():
    """Планеты без текста и без долготы пропускаются молча."""
    chart = {"planets": {"Сев.узел": {"sign": "Овен"}, "Луна": {"sign": "Лев"}}}
    cards = planets_in_signs(chart)
    assert list(cards) == ["Луна_Лев"]


def test_planets_in_signs_empty():
    assert planets_in_signs({}) == {}
    assert planets_in_signs({"planets": {}}) == {}


def test_stats_shape():
    s = stats()
    assert s["planets"] == 10
    assert s["total_cards"] == 120
    assert s["angle_cards"] == 24
    assert s["aspects"] == len(ASPECTS)
    assert set(s["per_planet"]) == set(PLANETS)


# ---------- Карточки планет в домах ----------

from app.core.cards import BY_PLANET_HOUSE, get_house_card


def test_house_cards_total():
    """По 12 домов на каждую из 10 планет."""
    assert len(BY_PLANET_HOUSE) == 10
    assert sum(len(v) for v in BY_PLANET_HOUSE.values()) == 120
    assert stats()["house_cards"] == 120
    assert stats()["grand_total"] == 279


@pytest.mark.parametrize("planet", PLANETS)
def test_house_cards_complete(planet):
    """Все 12 домов на месте и все поля заполнены."""
    cards = BY_PLANET_HOUSE[planet]
    assert sorted(cards) == list(range(1, 13))
    for house in range(1, 13):
        card = cards[house]
        for field in REQUIRED:
            assert card.get(field), f"{planet} в {house} доме: пустое {field}"


def test_house_card_returns_context():
    card = get_house_card("Венера", 7)
    assert card["key"] == "Венера_7"
    assert card["house"] == 7
    assert card["house_meaning"] and card["planet_meaning"]


def test_house_card_invalid():
    """Нет такого дома или планеты — None, без подстановки."""
    assert get_house_card("Венера", 0) is None
    assert get_house_card("Венера", 13) is None
    assert get_house_card("Сев.узел", 5) is None
    assert get_house_card("Венера", "abc") is None


def test_key_with_house_adds_house_card():
    """Ключ «Венера_Телец_7» отдаёт карточку знака плюс блок дома."""
    card = get_card_by_key("Венера_Телец_7")
    assert card["key"] == "Венера_Телец"
    assert card["house"] == 7
    assert card["house_card"]["head"]


def test_key_with_bad_house_keeps_sign_card():
    """Неверный дом не ломает карточку знака."""
    card = get_card_by_key("Венера_Телец_15")
    assert card["key"] == "Венера_Телец"
    assert "house_card" not in card


def test_planets_in_signs_with_houses():
    """Если в карте есть дом — ключ тройной и есть блок дома."""
    chart = {"planets": {"Марс": {"longitude": 342.0, "house": 8}}}
    cards = planets_in_signs(chart)
    key = "Марс_Рыбы_8"
    assert key in cards
    assert cards[key]["house"] == 8
    assert cards[key]["house_card"]["head"]


def test_planets_in_signs_without_houses():
    """Без домов (нет времени рождения) — ключи двойные."""
    chart = {"planets": {"Марс": {"longitude": 342.0}}}
    assert list(planets_in_signs(chart)) == ["Марс_Рыбы"]
