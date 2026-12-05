"""
Полный разбор натальной карты: сборка текста без ИИ.

Устройство разбора:
  вступление (по стихии Солнца)
  → 14 сфер по порядку реестра SPHERES,
    в каждой: текст по главной точке, связка с другой точкой,
    сильная сторона, уязвимое место, совет
  → связки между сферами (переходы по паре стихий)
  → итог

Всё строится из готовых словарей в app/core/readings/. Никакого
обращения к нейросети: одинаковый вход даёт одинаковый текст.
"""

from __future__ import annotations

from app.core.readings import SPHERES

SIGNS = [
    "Овен", "Телец", "Близнецы", "Рак", "Лев", "Дева",
    "Весы", "Скорпион", "Стрелец", "Козерог", "Водолей", "Рыбы",
]

ELEMENT_OF = {
    "Овен": "огонь", "Лев": "огонь", "Стрелец": "огонь",
    "Телец": "земля", "Дева": "земля", "Козерог": "земля",
    "Близнецы": "воздух", "Весы": "воздух", "Водолей": "воздух",
    "Рак": "вода", "Скорпион": "вода", "Рыбы": "вода",
}

ELEMENT_TITLE = {
    "огонь": "огонь",
    "земля": "земля",
    "воздух": "воздух",
    "вода": "вода",
}

# Вступление: с чего начинается разбор. Ключ — стихия Солнца.
INTRO = {
    "огонь": (
        "Разбор стоит начать с главного: у вас огненное Солнце. "
        "Это значит, что ваша воля устроена прямо — вы хотите, "
        "действуете и почти не умеете ждать. Отсюда почти всё "
        "остальное в карте читается как вопрос «сколько у меня "
        "осталось сил и куда их направить».\n\n"
        "Ниже — четырнадцать сфер жизни. В каждой сначала идёт "
        "то, что определяется главной точкой сферы, потом связка "
        "с другой важной точкой вашей карты. Это не список "
        "характеристик, а описание того, как вы устроены "
        "и где у вас обычно возникает трение."
    ),
    "земля": (
        "Разбор стоит начать с главного: у вас земное Солнце. "
        "Это значит, что ваша воля устроена через дело — вы хотите "
        "того, что можно сделать, проверить и сохранить. "
        "Всё остальное в карте читается как вопрос "
        "«на что это можно опереть».\n\n"
        "Ниже — четырнадцать сфер жизни. В каждой сначала идёт "
        "то, что определяется главной точкой сферы, потом связка "
        "с другой важной точкой вашей карты. Это не список "
        "характеристик, а описание того, как вы устроены "
        "и где у вас обычно возникает трение."
    ),
    "воздух": (
        "Разбор стоит начать с главного: у вас воздушное Солнце. "
        "Это значит, что ваша воля устроена через понимание — "
        "вам нужно сначала осмыслить, обсудить и назвать, "
        "и только потом делать. Всё остальное в карте "
        "читается как вопрос «как это связано с остальным».\n\n"
        "Ниже — четырнадцать сфер жизни. В каждой сначала идёт "
        "то, что определяется главной точкой сферы, потом связка "
        "с другой важной точкой вашей карты. Это не список "
        "характеристик, а описание того, как вы устроены "
        "и где у вас обычно возникает трение."
    ),
    "вода": (
        "Разбор стоит начать с главного: у вас водное Солнце. "
        "Это значит, что ваша воля устроена через чувство — "
        "вы редко делаете то, к чему не лежит душа, "
        "и почти всегда знаете, что происходит с людьми, "
        "даже когда вам не говорят. Всё остальное в карте "
        "читается как вопрос «что это для меня значит».\n\n"
        "Ниже — четырнадцать сфер жизни. В каждой сначала идёт "
        "то, что определяется главной точкой сферы, потом связка "
        "с другой важной точкой вашей карты. Это не список "
        "характеристик, а описание того, как вы устроены "
        "и где у вас обычно возникает трение."
    ),
}

# Переходы между сферами: последнее предложение предыдущей темы
# подводит к следующей. Ключ — пара стихий (Солнце, главная точка).
TRANSITIONS = {
    "огонь-огонь": "Дальше — та же прямота, только в другой области.",
    "огонь-земля": "Дальше — то, где вашей скорости не хватает терпения.",
    "огонь-воздух": "Дальше — там, где скорость становится разговором.",
    "огонь-вода": "Дальше — область, где напор встречается с чувством.",
    "земля-огонь": "Дальше — то, что требует от вас движения.",
    "земля-земля": "Дальше — та же основательность в другой сфере.",
    "земля-воздух": "Дальше — то, что не решается одним усилием.",
    "земля-вода": "Дальше — область, где прочность проверяется чувством.",
    "воздух-огонь": "Дальше — то, где мысль требует действия.",
    "воздух-земля": "Дальше — то, что нужно не только понять, но и построить.",
    "воздух-воздух": "Дальше — ещё одна область, где всё решается разговором.",
    "воздух-вода": "Дальше — то, что не объясняется словами.",
    "вода-огонь": "Дальше — область, где чувство требует поступка.",
    "вода-земля": "Дальше — то, что нужно не только почувствовать, но и сделать.",
    "вода-воздух": "Дальше — то, что придётся назвать словами.",
    "вода-вода": "Дальше — ещё одна область, где главное — чувство.",
}

# Какая планета/точка нужна сфере и как её взять из карты.
# (поле в chart, ключ, роль в связке)
SPHERE_SOURCE = {
    "character": ("sun", "asc"),      # текст по Солнцу, связка Солнце–ASC
    "feelings": ("moon", "sun"),      # текст по Луне, связка Луна–Солнце
    "mind": ("mercury", "sun"),
    "love": ("venus", "moon"),        # текст по Венере, связка Венера–Луна
    "action": ("mars", "sun"),
    "work": ("saturn", "sun"),
    "home": ("moon", "sun"),
    "relations": ("venus", "sun"),
    "growth": ("jupiter", "sun"),
    "limits": ("saturn", "moon"),
    "freedom": ("uranus", "sun"),
    "depth": ("pluto", "sun"),
    "inner": ("neptune", "sun"),
    "summary": ("sun", "moon"),
}

# Названия точек для подписей связок.
POINT_TITLE = {
    "sun": "Солнце",
    "moon": "Луна",
    "mercury": "Меркурий",
    "venus": "Венера",
    "mars": "Марс",
    "jupiter": "Юпитер",
    "saturn": "Сатурн",
    "uranus": "Уран",
    "neptune": "Нептун",
    "pluto": "Плутон",
    "asc": "Асцендент",
}

# Ключи планет в карте приходят по-русски.
PLANET_RU = {
    "sun": "Солнце",
    "moon": "Луна",
    "mercury": "Меркурий",
    "venus": "Венера",
    "mars": "Марс",
    "jupiter": "Юпитер",
    "saturn": "Сатурн",
    "uranus": "Уран",
    "neptune": "Нептун",
    "pluto": "Плутон",
}


def sign_from_longitude_str(s: str) -> str | None:
    """«24°20' Телец» → «Телец»."""
    if not s:
        return None
    tail = s.strip().split()[-1]
    return tail if tail in SIGNS else None


def _point_sign(chart: dict, point: str) -> str | None:
    """Знак любой точки: планеты (по-русски в карте) или угла."""
    if point in ("asc", "mc"):
        node = chart.get("ascendant" if point == "asc" else "mc")
        if not node:
            return None
        return sign_from_longitude_str(node.get("longitude_str", ""))
    ru = PLANET_RU.get(point, point)
    node = (chart.get("planets") or {}).get(ru)
    if not node:
        return None
    return sign_from_longitude_str(node.get("longitude_str", ""))


def _transition(prev_key: str | None, key: str, chart: dict) -> str:
    """Переход между сферами по стихии Солнца и главной точки новой сферы."""
    if not prev_key:
        return ""
    sun_sign = _point_sign(chart, "sun")
    main_point = SPHERE_SOURCE[key][0]
    main_sign = _point_sign(chart, main_point)
    a = ELEMENT_OF.get(sun_sign or "")
    b = ELEMENT_OF.get(main_sign or "")
    if not a or not b:
        return ""
    return TRANSITIONS.get(f"{a}-{b}", "")


def build_reading(chart: dict) -> dict:
    """
    Собирает полный разбор из карты.

    Возвращает:
      title, intro, sections[] (заголовок, текст, связка, advice),
      text — сплошной текст для копирования,
      chars — объём.
    """
    sections = []
    prev_key = None

    sun_sign = _point_sign(chart, "sun")
    sun_element = ELEMENT_OF.get(sun_sign or "", "")
    intro = INTRO.get(sun_element, "")

    for key, sphere in SPHERES.items():
        main_point, link_point = SPHERE_SOURCE.get(key, ("sun", "moon"))
        main_sign = _point_sign(chart, main_point)
        link_sign = _point_sign(chart, link_point)

        # Без времени рождения углы и часть связок недоступны — сфера
        # строится по главной точке, а связка опускается.
        if not main_sign:
            continue

        card = sphere["texts"].get(main_sign)
        if not card:
            continue

        link_text = None
        if link_sign:
            try:
                link_text = sphere["link"](main_sign, link_sign)
            except TypeError:
                link_text = None

        sections.append({
            "key": key,
            "title": sphere["title"],
            "main": sphere["main"],
            "sign": main_sign,
            "head": card["head"],
            "lead": card["lead"],
            "body": card["body"],
            "strength": card["strength"],
            "risk": card["risk"],
            "advice": card["advice"],
            "link_point": POINT_TITLE.get(link_point, link_point),
            "link_sign": link_sign,
            "link_text": link_text,
            "transition": _transition(prev_key, key, chart),
        })
        prev_key = key

    # Сплошной текст: то, что можно скопировать и читать подряд.
    parts = []
    if intro:
        parts.append(intro)
    for i, s in enumerate(sections):
        block = []
        if i > 0 and s["transition"]:
            block.append(s["transition"])
        block.append(f"**{s['title']}**.")
        block.append(f"{s['head']}. {s['lead']}.")
        block.append(s["body"])
        if s["link_text"]:
            block.append(
                f"Как это сочетается: {s['link_point']} в {s['link_sign']}. "
                f"{s['link_text']}"
            )
        block.append(f"Сильная сторона: {s['strength']}.")
        block.append(f"Уязвимое место: {s['risk']}.")
        block.append(f"Совет: {s['advice']}.")
        parts.append("\n\n".join(block))

    text = "\n\n".join(parts)

    return {
        "title": "Полный разбор натальной карты",
        "signs": {
            "sun": sun_sign,
            "moon": _point_sign(chart, "moon"),
            "asc": _point_sign(chart, "asc"),
        },
        "intro": intro,
        "sections": sections,
        "sections_count": len(sections),
        "text": text,
        "chars": len(text),
    }


# ---------------------------------------------------------------------------
# Сфера «Сейчас» — единственная, которая зависит не от карты, а от даты.
# ---------------------------------------------------------------------------

def build_now(sky: dict) -> dict:
    """
    Собирает описание текущего фона из готовых текстов.

    sky — результат calculate_sky_today(): положения планет на сейчас
    и фаза Луны. Тексты — по знаку Солнца и связке Солнце/Луна.
    Ничего не генерируется: одинаковый день даёт одинаковый текст.
    """
    from app.core.readings.now import NOW, now_link

    planets = sky.get("planets") or {}
    sun_sign = sign_from_longitude_str(
        (planets.get("Солнце") or {}).get("longitude_str", "")
    )
    moon_sign = sign_from_longitude_str(
        (planets.get("Луна") or {}).get("longitude_str", "")
    )

    card = NOW.get(sun_sign or "")
    if not card:
        return {"error": "Не удалось определить знак Солнца", "planets": planets}

    link_text = now_link(sun_sign, moon_sign) if moon_sign else None
    phase = sky.get("moon_phase") or {}

    positions = []
    for name, data in planets.items():
        positions.append({
            "name": name,
            "position": data.get("longitude_str", ""),
            "retrograde": bool(data.get("retrograde")),
        })

    parts = [
        f"{card['head']}. {card['lead']}.",
        card["body"],
    ]
    if link_text:
        parts.append(f"Солнце и Луна: {link_text}")
    parts.append(f"Сильная сторона дня: {card['strength']}.")
    parts.append(f"Что мешает: {card['risk']}.")
    parts.append(f"Совет: {card['advice']}.")
    text = "\n\n".join(parts)

    return {
        "date": sky.get("datetime_local") or sky.get("date", ""),
        "sun_sign": sun_sign,
        "moon_sign": moon_sign,
        "head": card["head"],
        "lead": card["lead"],
        "body": card["body"],
        "link_text": link_text,
        "strength": card["strength"],
        "risk": card["risk"],
        "advice": card["advice"],
        "moon_phase": phase,
        "planets": positions,
        "text": text,
        "chars": len(text),
    }
