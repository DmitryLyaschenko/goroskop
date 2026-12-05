"""
Карточки-подсказки: сборка, ключи и выдача.

Карточка собирается под конкретного человека из трёх частей:
планета → знак. Ключ: «Венера_Телец».

Тексты лежат в cards_data/ по пачкам — по одному модулю на светило.
Это позволяет править один файл, не трогая остальные, и держать
размер каждого в разумных пределах.
"""

from typing import Dict, Optional

from app.core.cards_data.sun import SUN
from app.core.cards_data.moon import MOON
from app.core.cards_data.mercury import MERCURY
from app.core.cards_data.venus import VENUS
from app.core.cards_data.mars import MARS
from app.core.cards_data.jupiter import JUPITER
from app.core.cards_data.saturn import SATURN
from app.core.cards_data.uranus import URANUS
from app.core.cards_data.neptune import NEPTUNE
from app.core.cards_data.pluto import PLUTO
from app.core.cards_data.angles import ASCENDANT, MC
from app.core.cards_data.aspects import ASPECTS, PAIR_ORDER, ASPECT_NATURE

SIGNS = [
    "Овен", "Телец", "Близнецы", "Рак", "Лев", "Дева",
    "Весы", "Скорпион", "Стрелец", "Козерог", "Водолей", "Рыбы",
]

# Планета → её карточки. Ключи совпадают с названиями в расчётах.
BY_PLANET = {
    "Солнце": SUN,
    "Луна": MOON,
    "Меркурий": MERCURY,
    "Венера": VENUS,
    "Марс": MARS,
    "Юпитер": JUPITER,
    "Сатурн": SATURN,
    "Уран": URANUS,
    "Нептун": NEPTUNE,
    "Плутон": PLUTO,
}

# Общие сведения о планетах: что вообще означает эта планета в карте.
# Нужно, чтобы карточка «Венера в Тельце» могла начинаться с контекста.
PLANET_MEANING = {
    "Солнце": "Ядро личности, воля, то, ради чего вы действуете",
    "Луна": "Чувства, потребности, то, что даёт ощущение безопасности",
    "Меркурий": "Ум, речь, способ учиться и объяснять",
    "Венера": "Ценности, притяжение, чувство красоты и способ любить",
    "Марс": "Действие, напор, способ добиваться своего и злиться",
    "Юпитер": "Рост, вера, широта и то, где приходит удача",
    "Сатурн": "Ограничения, дисциплина, то, где приходится взрослеть",
    "Уран": "Нестандартность, внезапные перемены, свобода",
    "Нептун": "Мечты, иллюзии, вера и размытые границы",
    "Плутон": "Трансформация, власть, то, что разрушается и строится заново",
}

# Дома: за что отвечает каждый. Нужно для ключей с домом.
HOUSE_MEANING = {
    1: "Вы сами: как вас видят и как вы начинаете",
    2: "Деньги, ценности, ощущение собственной ценности",
    3: "Общение, обучение, ближний круг",
    4: "Дом, семья, корни",
    5: "Творчество, любовь, дети, радость",
    6: "Работа, здоровье, повседневность",
    7: "Партнёрство, брак, открытые враги",
    8: "Чужие ресурсы, кризисы, глубина",
    9: "Мировоззрение, учёба, дальние страны",
    10: "Карьера, статус, публичность",
    11: "Друзья, сообщества, планы на будущее",
    12: "Тайное, уединение, то, что не видно снаружи",
}


def make_key(planet: str, sign: str) -> str:
    """Ключ карточки: «Венера_Телец»."""
    return f"{planet}_{sign}"


def get_card(planet: str, sign: str) -> Optional[Dict]:
    """
    Карточка по планете и знаку.

    Возвращает None, если такой комбинации нет — вызывающий код
    должен показать честное «нет подсказки», а не пустую заглушку.
    """
    cards = BY_PLANET.get(planet)
    if not cards:
        return None
    card = cards.get(sign)
    if not card:
        return None

    return {
        "key": make_key(planet, sign),
        "planet": planet,
        "sign": sign,
        "planet_meaning": PLANET_MEANING.get(planet, ""),
        **card,
    }


def get_card_by_key(key: str) -> Optional[Dict]:
    """
    Карточка по ключу вида «Венера_Телец» или «Венера_Телец_7».

    Третий компонент (дом) пока только отбрасывается: тексты для домов
    добавляются отдельным заходом. Но ключ принимается, чтобы фронтенд
    и схема могли работать с ним уже сейчас.
    """
    parts = str(key).split("_")
    if len(parts) < 2:
        return None
    return get_card(parts[0], parts[1])


def planets_in_signs(chart: Dict) -> Dict[str, Dict]:
    """
    Все карточки для натальной карты: «Солнце_Телец» → карточка.

    Планеты без карточки (например, Северный узел) пропускаются молча —
    у них нет текста, и подсказка не должна показывать заглушку.
    """
    out = {}
    for planet, data in (chart.get("planets") or {}).items():
        sign = data.get("sign")
        if not sign:
            # Знак не пришёл полем — вычисляем из долготы
            lon = data.get("longitude")
            if lon is None:
                continue
            sign = SIGNS[int(lon // 30) % 12]
        card = get_card(planet, sign)
        if card:
            out[card["key"]] = card
    return out


# Углы: ASC и MC. Ключи — «ASC_Овен» и «MC_Овен».
BY_ANGLE = {
    "ASC": ASCENDANT,
    "MC": MC,
}

ANGLE_MEANING = {
    "ASC": "Как вас видят при первой встрече и как вы начинаете дела",
    "MC": "Куда вы растёте и что для вас успех",
}


def get_angle_card(angle: str, sign: str) -> Optional[Dict]:
    """Карточка для Асцендента или Середины неба."""
    cards = BY_ANGLE.get(angle)
    if not cards:
        return None
    card = cards.get(sign)
    if not card:
        return None
    return {
        "key": f"{angle}_{sign}",
        "angle": angle,
        "sign": sign,
        "angle_meaning": ANGLE_MEANING.get(angle, ""),
        **card,
    }


def resolve_pair(a: str, b: str) -> Optional[str]:
    """
    Канонический ключ пары: «Солнце-Луна» для обоих порядков.

    Возвращает None, если планеты не из PAIR_ORDER или
    для пары нет текста.
    """
    if a not in PAIR_ORDER or b not in PAIR_ORDER:
        return None
    first, second = sorted((a, b), key=PAIR_ORDER.index)
    key = f"{first}-{second}"
    return key if key in ASPECTS else None


def get_aspect_card(a: str, b: str, aspect: Optional[str] = None) -> Optional[Dict]:
    """
    Карточка аспекта между двумя планетами.

    aspect — тип угла («трин», «квадрат» и т. п.). Он не меняет текст,
    но добавляет в ответ nature: как именно эти две силы связаны.
    """
    key = resolve_pair(a, b)
    if not key:
        return None
    card = ASPECTS[key]
    first, second = key.split("-")
    return {
        "key": key,
        "planets": [first, second],
        "aspect": aspect or "",
        "nature": ASPECT_NATURE.get(aspect or "", ""),
        **card,
    }


def stats() -> Dict[str, int]:
    """Сколько карточек есть по факту — для проверок и отчётов."""
    return {
        "planets": len(BY_PLANET),
        "total_cards": sum(len(v) for v in BY_PLANET.values()),
        "per_planet": {k: len(v) for k, v in BY_PLANET.items()},
        "angles": len(BY_ANGLE),
        "angle_cards": sum(len(v) for v in BY_ANGLE.values()),
        "aspects": len(ASPECTS),
    }
