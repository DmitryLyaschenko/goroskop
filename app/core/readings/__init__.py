"""
Разбор натальной карты без ИИ: сферы.

Слой устроен так: у каждой сферы есть 12 текстов по знаку главной планеты
сферы и функция-связка, которая по стихиям двух знаков объясняет, как
одна часть карты сочетается с другой.

Зачем отдельный слой: карточки-подсказки отвечают на вопрос
«что означает эта точка». Разбор отвечает на вопрос «какой вы» —
и для этого нужно связывать точки между собой, а не перечислять их.
"""

from app.core.readings.action import ACTION, action_link
from app.core.readings.character import CHARACTER, character_link
from app.core.readings.feelings import FEELINGS, feelings_link
from app.core.readings.depth import DEPTH, depth_link
from app.core.readings.freedom import FREEDOM, freedom_link
from app.core.readings.growth import GROWTH, growth_link
from app.core.readings.inner import INNER, inner_link
from app.core.readings.limits import LIMITS, limits_link
from app.core.readings.home import HOME, home_link
from app.core.readings.relations import RELATIONS, relations_link
from app.core.readings.summary import SUMMARY, summary_link
from app.core.readings.work import WORK, work_link
from app.core.readings.love import LOVE, love_link
from app.core.readings.mind import MIND, mind_link

# Реестр сфер: имя → тексты, связка, главная точка, за что отвечает.
# Порядок важен: в нём сферы идут в разборе друг за другом.
SPHERES = {
    "character": {
        "title": "Характер и внешнее впечатление",
        "main": "Солнце + Асцендент",
        "texts": CHARACTER,
        "link": character_link,
    },
    "feelings": {
        "title": "Чувства и внутренняя опора",
        "main": "Луна",
        "texts": FEELINGS,
        "link": feelings_link,
    },
    "mind": {
        "title": "Ум и речь",
        "main": "Меркурий",
        "texts": MIND,
        "link": mind_link,
    },
    "love": {
        "title": "Любовь и ценности",
        "main": "Венера",
        "texts": LOVE,
        "link": love_link,
    },
    "action": {
        "title": "Действие и воля",
        "main": "Марс",
        "texts": ACTION,
        "link": action_link,
    },
    "work": {
        "title": "Работа и деньги",
        "main": "Сатурн + 2/6 дома",
        "texts": WORK,
        "link": work_link,
    },
    "home": {
        "title": "Дом и корни",
        "main": "4 дом + Луна",
        "texts": HOME,
        "link": home_link,
    },
    "relations": {
        "title": "Отношения и партнёрство",
        "main": "7 дом + Венера",
        "texts": RELATIONS,
        "link": relations_link,
    },
    "growth": {
        "title": "Рост и вера",
        "main": "Юпитер + 9 дом",
        "texts": GROWTH,
        "link": growth_link,
    },
    "limits": {
        "title": "Ограничения и дисциплина",
        "main": "Сатурн",
        "texts": LIMITS,
        "link": limits_link,
    },
    "freedom": {
        "title": "Свобода и перемены",
        "main": "Уран",
        "texts": FREEDOM,
        "link": freedom_link,
    },
    "depth": {
        "title": "Глубина и кризисы",
        "main": "Плутон + 8 дом",
        "texts": DEPTH,
        "link": depth_link,
    },
    "inner": {
        "title": "Внутренняя жизнь",
        "main": "Нептун + 12 дом",
        "texts": INNER,
        "link": inner_link,
    },
    "summary": {
        "title": "Итог",
        "main": "Солнце + Луна",
        "texts": SUMMARY,
        "link": summary_link,
    },
}

__all__ = [
    "SPHERES",
    "CHARACTER", "FEELINGS", "MIND", "LOVE", "ACTION",
    "WORK", "HOME", "RELATIONS", "GROWTH",
    "LIMITS", "FREEDOM", "DEPTH", "INNER", "SUMMARY",
    "character_link", "feelings_link", "mind_link", "love_link",
    "action_link", "work_link", "home_link",
    "relations_link", "growth_link",
    "limits_link", "freedom_link", "depth_link", "inner_link", "summary_link",
]
