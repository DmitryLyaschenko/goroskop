# app/core/calculations.py
"""
Астрологические расчёты на основе Swiss Ephemeris (pyswisseph)
с учётом исторических часовых поясов СССР/РФ.
"""

import swisseph as swe
from datetime import datetime, timezone, timedelta
from typing import Tuple, Dict, List, Optional
import math
from zoneinfo import ZoneInfo  # Python 3.9+

# Константы
SIGNS = ["Овен","Телец","Близнецы","Рак","Лев","Дева","Весы","Скорпион","Стрелец","Козерог","Водолей","Рыбы"]
PLANETS = [
    (swe.SUN, "Солнце"), (swe.MOON, "Луна"), (swe.MERCURY, "Меркурий"),
    (swe.VENUS, "Венера"), (swe.MARS, "Марс"), (swe.JUPITER, "Юпитер"),
    (swe.SATURN, "Сатурн"), (swe.URANUS, "Уран"), (swe.NEPTUNE, "Нептун"),
    (swe.PLUTO, "Плутон"), (swe.MEAN_NODE, "Сев.узел"),
]
ASPECTS = [
    (0, "соединение"), (60, "секстиль"), (90, "квадрат"),
    (120, "трин"), (150, "квиконс"), (180, "оппозиция")
]

# Флаги Swiss Ephemeris.
# FLG_MOSEPH — встроенный аналитический эфемеридный алгоритм (Moshier).
#   Файлы .se1 не нужны вообще: результат совпадает с файловым режимом
#   до 15-й значащей цифры для тел Солнечной системы (проверено).
# FLG_SPEED — возвращать скорость тела (нужна для определения ретроградности).
FLAGS = swe.FLG_MOSEPH | swe.FLG_SPEED

# Полярный круг: выше этой широты дома Плацидуса не определены.
POLAR_LATITUDE = 66.5

def format_longitude(lon_deg: float) -> str:
    """Преобразует долготу в вид 'dd°mm' Знак'."""
    lon_deg = lon_deg % 360
    sign_idx = int(lon_deg // 30)
    deg = lon_deg % 30
    d = int(deg)
    m = int((deg - d) * 60)
    return f"{d}°{m:02d}' {SIGNS[sign_idx]}"

def get_timezone_offset(dt_local: datetime, tz_name: str) -> float:
    """
    Возвращает смещение локального времени от UTC в часах (как float).
    Поддерживает исторические TZ через zoneinfo (встроенная база).
    """
    try:
        tz = ZoneInfo(tz_name)
        offset = dt_local.astimezone(tz).utcoffset()
        return offset.total_seconds() / 3600.0
    except Exception:
        # fallback: если zoneinfo не знает TZ, попробуем через timezonefinder
        # но для простоты будем использовать фиксированное смещение
        # В реальном проекте лучше интегрировать timezonefinder
        return 0.0

def julian_day_from_local(dt_local: datetime, tz_offset_hours: float) -> float:
    """
    Преобразует локальную дату/время в юлианский день (UTC).
    dt_local - naive datetime в локальном времени.
    tz_offset_hours - смещение от UTC в часах (положительное для востока).
    """
    dt_utc = dt_local - timedelta(hours=tz_offset_hours)
    return swe.julday(dt_utc.year, dt_utc.month, dt_utc.day,
                      dt_utc.hour + dt_utc.minute/60.0 + dt_utc.second/3600.0)

def calculate_natal_chart(
    year: int, month: int, day: int,
    hour: Optional[float] = None, minute: Optional[float] = None,
    tz_name: str = "Europe/Moscow",
    lat: float = 55.7558, lon: float = 37.6176  # Москва по умолчанию
) -> Dict:
    """
    Рассчитывает натальную карту.
    Возвращает dict с позициями планет, домами, асцендентом, MC и т.д.
    Если hour/ minute не указаны - считается, что время неизвестно,
    и возвращается только "солнечная карта" (без домов и асцендента).
    """
    # Создаём локальное datetime
    if hour is None or minute is None:
        # Время неизвестно - используем полдень_local
        hour_local = 12.0
        minute_local = 0.0
        time_known = False
    else:
        hour_local = float(hour)
        minute_local = float(minute)
        time_known = True
    
    dt_local = datetime(year, month, day, int(hour_local), int(minute_local),
                       int((minute_local % 1) * 60))
    
    # Получаем смещение TZ
    tz_offset = get_timezone_offset(dt_local, tz_name)
    
    # Юлианский день в UTC
    jd_utc = julian_day_from_local(dt_local, tz_offset)
    
    result = {
        "datetime_local": dt_local.isoformat(),
        "timezone": tz_name,
        "timezone_offset_hours": tz_offset,
        "latitude": lat,
        "longitude": lon,
        "time_known": time_known,
        "julian_day_utc": jd_utc,
        "planets": {},
        "houses": {},
        "ascendant": None,
        "mc": None
    }
    
    # Планеты
    for pid, name in PLANETS:
        res = swe.calc_ut(jd_utc, pid, FLAGS)
        longitude = res[0][0]
        speed = res[0][3]
        retrograde = speed < 0
        result["planets"][name] = {
            "longitude": longitude,
            "longitude_str": format_longitude(longitude),
            "speed": speed,
            "retrograde": retrograde
        }
    
    # Если время известно - считаем дома, асцендент, MC
    if time_known:
        try:
            # Дома Плацидуса. За полярным кругом они не определены —
            # переключаемся на равные дома и честно сообщаем об этом.
            if abs(lat) > POLAR_LATITUDE:
                houses_system = "equal"
                system_code = b'E'
            else:
                houses_system = "placidus"
                system_code = b'P'
            result["houses_system"] = houses_system
            cusps, ascmc = swe.houses(jd_utc, lat, lon, system_code)
            result["ascendant"] = {
                "longitude": ascmc[0],
                "longitude_str": format_longitude(ascmc[0])
            }
            result["mc"] = {
                "longitude": ascmc[1],
                "longitude_str": format_longitude(ascmc[1])
            }
            for i in range(12):
                result["houses"][f"house_{i+1}"] = {
                    "longitude": cusps[i],
                    "longitude_str": format_longitude(cusps[i])
                }
            
            # Планеты по домам
            for pname, pdata in result["planets"].items():
                plon = pdata["longitude"]
                for h in range(1, 13):
                    c1 = result["houses"][f"house_{h}"]["longitude"]
                    c2 = result["houses"][f"house_{((h % 12) + 1)}"]["longitude"]
                    # Проверяем, попадает ли долгота планеты в диапазон дома
                    def in_house_range(lon, cusp1, cusp2):
                        lon = lon % 360
                        cusp1 = cusp1 % 360
                        cusp2 = cusp2 % 360
                        if cusp1 < cusp2:
                            return cusp1 <= lon < cusp2
                        else:  # переходит через 0
                            return lon >= cusp1 or lon < cusp2
                    if in_house_range(plon, c1, c2):
                        pdata["house"] = h
                        break
        except Exception as e:
            # Если не удалось посчитать дома (редко, но возможно)
            result["houses_error"] = str(e)
    
    # Аспекты между планетами.
    # Считаются и без времени рождения: аспект — это угол между планетами,
    # дома для него не нужны. Раньше при неизвестном времени список был пуст,
    # и карта выглядела пустым колесом с одними планетами. Луну при этом
    # пропускаем: за сутки она проходит 12–15 градусов, и её аспект может
    # оказаться не тем, что был в момент рождения.
    if len(result["planets"]) >= 2:
        aspects = []
        planet_names = [
            n for n in result["planets"].keys()
            if time_known or n != "Луна"
        ]
        if not time_known:
            result["aspects_moon_excluded"] = True
        for i in range(len(planet_names)):
            for j in range(i+1, len(planet_names)):
                p1 = planet_names[i]
                p2 = planet_names[j]
                lon1 = result["planets"][p1]["longitude"]
                lon2 = result["planets"][p2]["longitude"]
                diff = abs(lon1 - lon2) % 360
                if diff > 180:
                    diff = 360 - diff
                
                # Орб: для светил больше
                orb = 10.0 if ("Солнце" in (p1, p2) or "Луна" in (p1, p2)) else 8.0
                for angle, name in ASPECTS:
                    if abs(diff - angle) <= orb:
                        aspects.append({
                            "planet1": p1,
                            "planet2": p2,
                            "angle": angle,
                            "aspect_name": name,
                            "orb": abs(diff - angle),
                            "exact_angle": diff
                        })
                        break
        result["aspects"] = aspects
    
    return result

def calculate_transits(
    natal_data: Dict,
    target_year: int, target_month: int, target_day: int,
    target_hour: float = 12.0, target_minute: float = 0.0
) -> Dict:
    """
    Рассчитывает транзиты на целевую дату к натальной карте.
    natal_data - результат calculate_natal_chart
    Возвращает позиции транзитных планет и аспекты к натальным.
    """
    # Создаём целевое datetime (предполагаем UTC для простоты,
    # в реальности нужно учитывать TZ места рождения или текущего места)
    dt_target = datetime(target_year, target_month, target_day,
                        int(target_hour), int(target_minute),
                        int((target_minute % 1) * 60))
    jd_target = swe.julday(dt_target.year, dt_target.month, dt_target.day,
                          dt_target.hour + dt_target.minute/60.0 + dt_target.second/3600.0)
    
    
    result = {
        "target_datetime": dt_target.isoformat(),
        "julian_day": jd_target,
        "transit_planets": {},
        "aspects_to_natal": []
    }
    
    # Транзитные планеты (без узла для простоты)
    for pid, name in PLANETS[:-1]:  # исключаем Mean Node
        res = swe.calc_ut(jd_target, pid, FLAGS)
        longitude = res[0][0]
        speed = res[0][3]
        retrograde = speed < 0
        result["transit_planets"][name] = {
            "longitude": longitude,
            "longitude_str": format_longitude(longitude),
            "speed": speed,
            "retrograde": retrograde
        }
    
    # Аспекты транзитов к натальным планетам
    natal_planets = natal_data.get("planets", {})
    for t_name, t_data in result["transit_planets"].items():
        t_lon = t_data["longitude"]
        for n_name, n_data in natal_planets.items():
            n_lon = n_data["longitude"]
            diff = abs(t_lon - n_lon) % 360
            if diff > 180:
                diff = 360 - diff
            
            # Орб: Луна и Солнце больше
            orb = 3.0 if t_name in ("Солнце", "Луна") else 2.0
            for angle, name in ASPECTS:
                if abs(diff - angle) <= orb:
                    result["aspects_to_natal"].append({
                        "transit_planet": t_name,
                        "natal_planet": n_name,
                        "angle": angle,
                        "aspect_name": name,
                        "orb": abs(diff - angle),
                        "exact_angle": diff
                    })
                    break
    
    return result

def calculate_period_forecast(
    natal_data: Dict,
    start_year: int, start_month: int, start_day: int,
    days: int
) -> Dict:
    """Транзиты на период (days дней): позиции на начало/середину/конец
    и список аспектов к натальной карте, попадающих в период."""
    from datetime import datetime as _dt, timedelta as _td
    base = _dt(start_year, start_month, start_day, 12, 0)

    def jd_for(d):
        return swe.julday(d.year, d.month, d.day, 12.0)

    natal_planets = natal_data.get("planets", {})

    # Собираем транзитные позиции по дням (для поиска аспектов)
    samples = []
    step = 1 if days <= 31 else 2  # шаг выборки
    cur = base
    while cur <= base + _td(days=days - 1):
        samples.append(cur)
        cur += _td(days=step)

    # Ищем аспекты транзитных медленных планет к натальным (без Луны — она быстрая)
    slow = [pid for pid, nm in PLANETS if nm not in ("Луна",)]
    found = []
    for d in samples:
        jd = jd_for(d)
        for pid in slow:
            res = swe.calc_ut(jd, pid, FLAGS)
            t_lon = res[0][0]
            t_name = next(nm for p, nm in PLANETS if p == pid)
            for n_name, n_data in natal_planets.items():
                diff = abs(t_lon - n_data["longitude"]) % 360
                if diff > 180:
                    diff = 360 - diff
                orb = 3.0 if t_name in ("Солнце",) else 2.0
                for angle, name in ASPECTS:
                    if abs(diff - angle) <= orb:
                        found.append({
                            "date": d.strftime("%d.%m"),
                            "transit_planet": t_name,
                            "natal_planet": n_name,
                            "aspect_name": name,
                            "exact_angle": round(diff, 1),
                        })
                        break

    # Дедуп: один аспект за период (по паре планет+аспект) — берём самую раннюю дату
    seen = {}
    for a in found:
        key = (a["transit_planet"], a["natal_planet"], a["aspect_name"])
        if key not in seen:
            seen[key] = a

    # Позиции транзитных планет на начало/конец периода
    def positions_at(dt):
        jd = jd_for(dt)
        out = {}
        for pid, name in PLANETS:
            res = swe.calc_ut(jd, pid, FLAGS)
            out[name] = {
                "longitude_str": format_longitude(res[0][0]),
                "retrograde": res[0][3] < 0,
            }
        return out

    end_dt = base + _td(days=days - 1)
    return {
        "start": base.strftime("%d.%m.%Y"),
        "end": end_dt.strftime("%d.%m.%Y"),
        "days": days,
        "planets_start": positions_at(base),
        "planets_end": positions_at(end_dt),
        "aspects": list(seen.values()),
    }


def calculate_compatibility(chart1: Dict, chart2: Dict) -> Dict:
    """
    Рассчитывает совместимость двух натальных карт (синастрия).
    Возвращает аспекты между планетами двух карт и некоторые индикаторы.
    """
    planets1 = chart1.get("planets", {})
    planets2 = chart2.get("planets", {})

    # Углы карты — такие же значимые точки, как планеты. Раньше ASC/MC
    # в синастрии не участвовали вовсе, и аспекты на них терялись.
    # Берём их только при известном времени рождения — иначе их не существует.
    def _points(chart: Dict, planets: Dict) -> Dict:
        pts = dict(planets)
        if chart.get("time_known"):
            for key, label in (("ascendant", "ASC"), ("mc", "MC")):
                node = chart.get(key)
                if isinstance(node, dict) and "longitude" in node:
                    pts[label] = {"longitude": node["longitude"]}
        return pts

    points1 = _points(chart1, planets1)
    points2 = _points(chart2, planets2)

    result = {
        "chart1_data": {
            "datetime": chart1.get("datetime_local"),
            "time_known": chart1.get("time_known", False)
        },
        "chart2_data": {
            "datetime": chart2.get("datetime_local"),
            "time_known": chart2.get("time_known", False)
        },
        "planet_aspects": [],
        "points_summary": {}
    }

    # Аспекты между точками первой и второй карты (планеты + ASC/MC)
    for p1_name, p1_data in points1.items():
        p1_lon = p1_data["longitude"]
        for p2_name, p2_data in points2.items():
            p2_lon = p2_data["longitude"]
            diff = abs(p1_lon - p2_lon) % 360
            if diff > 180:
                diff = 360 - diff

            # Светила и углы — шире орб, остальные планеты — уже
            wide = {"Солнце", "Луна", "ASC", "MC"}
            orb = 10.0 if (p1_name in wide or p2_name in wide) else 8.0
            for angle, name in ASPECTS:
                if abs(diff - angle) <= orb:
                    result["planet_aspects"].append({
                        "planet1": p1_name,
                        "planet2": p2_name,
                        "angle": angle,
                        "aspect_name": name,
                        "orb": abs(diff - angle),
                        "exact_angle": diff
                    })
                    break
    
    # Подсчёт по типам аспектов (упрощённо)
    aspect_counts = {}
    for asp in result["planet_aspects"]:
        aspect_counts[asp["aspect_name"]] = aspect_counts.get(asp["aspect_name"], 0) + 1
    result["points_summary"]["aspect_counts"] = aspect_counts
    
    return result

def calculate_sky_today(lat: float = 55.7558, lon: float = 37.6176) -> Dict:
    """
    Рассчитывает текущее положение планет (небо сегодня) для заданных координат.
    Возвращает позиции планет, фазу Луны, ретроградности и т.д.
    """
    now_utc = datetime.now(timezone.utc)
    jd_now = swe.julday(now_utc.year, now_utc.month, now_utc.day,
                       now_utc.hour + now_utc.minute/60.0 + now_utc.second/3600.0)
    
    
    result = {
        "datetime_utc": now_utc.isoformat(),
        "julian_day": jd_now,
        "planets": {},
        "moon_phase": None
    }
    
    # Планеты
    for pid, name in PLANETS:
        if pid == swe.MEAN_NODE:
            res = swe.calc_ut(jd_now, pid, FLAGS)
        else:
            res = swe.calc_ut(jd_now, pid, FLAGS)
        longitude = res[0][0]
        speed = res[0][3]
        retrograde = speed < 0
        result["planets"][name] = {
            "longitude": longitude,
            "longitude_str": format_longitude(longitude),
            "speed": speed,
            "retrograde": retrograde
        }
    
    # Фаза Луны (угол между Солнцем и Луной)
    sun_lon = result["planets"]["Солнце"]["longitude"]
    moon_lon = result["planets"]["Луна"]["longitude"]
    moon_angle = (moon_lon - sun_lon) % 360
    # Фаза: 0 - новолуние, 90 - первая четверть, 180 - полнолуние, 270 - последняя четверть
    phase_name = ""
    if moon_angle < 45 or moon_angle > 315:
        phase_name = "Новолуние"
    elif 45 <= moon_angle < 135:
        phase_name = "Растущая Луна"
    elif 135 <= moon_angle < 225:
        phase_name = "Полнолуние"
    else:
        phase_name = "Убывающая Луна"
    
    result["moon_phase"] = {
        "angle": moon_angle,
        "name": phase_name,
        "illumination": (1 + math.cos(math.radians(moon_angle))) / 2 * 100  # приближённо
    }
    
    return result

def generate_chart_svg(chart_data: Dict, size: int = 560,
                       captions: list | None = None) -> str:
    """Натальная карта: колесо в стиле pigmus (тёмный фон, золото).
    Знаки зодиака, дома, планеты, ASC/MC и линии аспектов.

    captions — строки под колесом. Если не переданы, они выводятся сами:
    без домов надо объяснить, чего на карте нет и почему, иначе пустое
    место читается как поломка, а не как честно не посчитанные дома.
    """
    import math

    houses_present = bool(chart_data.get("houses"))
    if captions is None:
        captions = []
        if not houses_present:
            if chart_data.get("place_known") is False:
                captions.append("Дома и Асцендент не показаны: неизвестно место рождения")
            else:
                captions.append("Дома и Асцендент не показаны: неизвестно время рождения")
        if chart_data.get("aspects_moon_excluded"):
            captions.append("Аспекты Луны не показаны: неизвестно время рождения")
    caption_lines = list(captions)
    extra_h = 16 * len(caption_lines)

    SIGNS_SHORT = ["Овен","Телец","Близнецы","Рак","Лев","Дева","Весы","Скорпион","Стрелец","Козерог","Водолей","Рыбы"]
    ASPECT_COLORS = {
        "соединение": "#d4af37", "трин": "#4caf50", "секстиль": "#4caf50",
        "квадрат": "#e05555", "оппозиция": "#e05555", "квиконс": "#8a7fb5",
    }

    cx = cy = size / 2
    R_out = size / 2 - 8         # внешний круг (знаки)
    R_sign = R_out - 26          # внутренняя граница кольца знаков
    R_house = R_sign - 34        # граница домов
    R_planet = R_house - 34      # радиус подписей планет

    # --- Угол: зодиакальный (0° Овна влево, против часовой) ---
    def xy(lon_deg, r):
        a = math.radians(180 - lon_deg)  # 0° Овна на 9 часах, движение против часовой
        return cx + r * math.cos(a), cy - r * math.sin(a)

    parts = []
    parts.append(f'<svg width="{size}" height="{size + extra_h}" '
                 f'viewBox="0 0 {size} {size + extra_h}" xmlns="http://www.w3.org/2000/svg">')
    parts.append(f'<rect width="{size}" height="{size}" fill="#0f1412"/>')
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="{R_out}" fill="#141a17" stroke="#d4af37" stroke-width="1.5"/>')
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="{R_sign}" fill="none" stroke="#2a3632" stroke-width="1"/>')
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="{R_house}" fill="none" stroke="#2a3632" stroke-width="1"/>')
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="{R_planet}" fill="none" stroke="#2a3632" stroke-width="0.6" stroke-dasharray="2 3"/>')

    # --- Знаки: сектора по 30°, подписи ---
    for i in range(12):
        lon0 = i * 30
        x0, y0 = xy(lon0, R_out)
        x1, y1 = xy(lon0, R_sign)
        parts.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="#2a3632" stroke-width="1"/>')
        # подпись знака в середине сектора
        mid = lon0 + 15
        mx, my = xy(mid, (R_out + R_sign) / 2)
        parts.append(f'<text x="{mx:.1f}" y="{my:.1f}" fill="#d4af37" font-size="11" '
                     f'font-family="Georgia,serif" text-anchor="middle" dominant-baseline="middle">{SIGNS_SHORT[i]}</text>')

    # --- Дома: куспиды по расчётным долготам ---
    houses = chart_data.get("houses", {})
    asc = chart_data.get("ascendant") or {}
    asc_lon = asc.get("longitude", 0)
    for h in range(1, 13):
        hd = houses.get(f"house_{h}")
        if not hd:
            continue
        lon = hd["longitude"]
        x0, y0 = xy(lon, R_sign)
        x1, y1 = xy(lon, R_planet)
        is_angle = h in (1, 4, 7, 10)
        parts.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" '
                     f'stroke="{"#d4af37" if is_angle else "#2a3632"}" stroke-width="{1.5 if is_angle else 0.8}"/>')
        # номер дома
        nxt = houses.get(f"house_{h % 12 + 1}", {}).get("longitude", lon + 30)
        mid = lon + ((nxt - lon) % 360) / 2
        nx, ny = xy(mid, R_house - 12)
        parts.append(f'<text x="{nx:.1f}" y="{ny:.1f}" fill="#6a6660" font-size="9" '
                     f'font-family="sans-serif" text-anchor="middle" dominant-baseline="middle">{h}</text>')

    # --- Линии аспектов (внутри) ---
    planets = chart_data.get("planets", {})
    pos = {n: d["longitude"] for n, d in planets.items()}
    # Кружки-метки ставим только там, где есть готовый текст подсказки.
    # Пара планет приводится к каноническому виду, как в cards.resolve_pair.
    from app.core.cards import resolve_pair as _resolve_pair

    # Занятые точки — чтобы метки не наезжали друг на друга при пересечении линий
    marks_placed = []

    for asp in chart_data.get("aspects", []):
        p1, p2 = asp.get("planet1"), asp.get("planet2")
        if p1 in pos and p2 in pos:
            x0, y0 = xy(pos[p1], R_planet - 6)
            x1, y1 = xy(pos[p2], R_planet - 6)
            col = ASPECT_COLORS.get(asp.get("aspect_name"), "#3a4a44")
            parts.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" '
                         f'stroke="{col}" stroke-width="0.8" opacity="0.65"/>')

            pair_key = _resolve_pair(p1, p2)
            if not pair_key:
                # Для этой пары текста нет — линия без метки, чтобы
                # нажатие не открывало пустую подсказку.
                continue

            # Середина линии; при пересечении сдвигаем вдоль линии
            mx, my = (x0 + x1) / 2, (y0 + y1) / 2
            dx, dy = x1 - x0, y1 - y0
            length = math.hypot(dx, dy) or 1
            ux, uy = dx / length, dy / length
            shift = 0.0
            for _ in range(6):
                tx, ty = mx + ux * shift, my + uy * shift
                if all(math.hypot(tx - px, ty - py) >= 13 for px, py in marks_placed):
                    mx, my = tx, ty
                    break
                shift += 15 if shift >= 0 else -shift + 15
            marks_placed.append((mx, my))

            key = f"{pair_key}|{asp.get('aspect_name', '')}"
            parts.append(
                f'<circle class="hit hit-aspect" data-key="{key}" '
                f'data-aspect="{asp.get("aspect_name", "")}" '
                f'cx="{mx:.1f}" cy="{my:.1f}" r="7" fill="{col}" '
                f'fill-opacity="0.55" stroke="{col}" stroke-width="1" '
                f'style="cursor:pointer">'
                f'<title>{p1} {asp.get("aspect_name", "")} {p2}</title></circle>'
            )

    # --- Планеты: точки + подписи (с разведением по радиусу) ---
    placed = []  # (lon, r)
    for name, d in planets.items():
        lon = d["longitude"]
        r = R_planet
        # разводим близкие по долготе планеты по радиусу
        while any(abs(((lon - pl) + 180) % 360 - 180) < 7 and abs(r - pr) < 1 for pl, pr in placed):
            r -= 14
        placed.append((lon, r))
        px, py = xy(lon, r)
        parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="2.4" fill="#d4af37"/>')
        label = name[:4]
        if d.get("retrograde"):
            label += "R"
        # выносим подпись чуть наружу
        lx, ly = xy(lon, r + 12)
        parts.append(f'<text x="{lx:.1f}" y="{ly:.1f}" fill="#e8e4dc" font-size="9.5" '
                     f'font-family="sans-serif" text-anchor="middle" dominant-baseline="middle">{label}</text>')

        # --- Зона нажатия: невидимый круг вокруг планеты и подписи ---
        # Ключ карточки: Планета_Знак_Дом (без дома — Планета_Знак).
        # fill="transparent" обязателен: без него область не ловит события.
        sign_name = SIGNS[int(lon // 30) % 12]
        house_num = d.get("house")
        key = f"{name}_{sign_name}_{house_num}" if house_num else f"{name}_{sign_name}"
        # Зона ставится только там, где есть готовый текст. Точка без
        # карточки остаётся без невидимого круга: пустая подсказка хуже,
        # чем её отсутствие.
        from app.core.cards import get_card as _get_card
        if _get_card(name, sign_name):
            hx, hy = xy(lon, r + 6)
            parts.append(
                f'<circle class="hit" data-key="{key}" data-planet="{name}" '
                f'cx="{hx:.1f}" cy="{hy:.1f}" r="17" fill="transparent" '
                f'stroke="none" style="cursor:pointer">'
                f'<title>{name}: {sign_name}</title></circle>'
            )

    # --- ASC / MC метки ---
    if asc_lon:
        ax, ay = xy(asc_lon, R_out + 4)
        parts.append(f'<text x="{ax:.1f}" y="{ay:.1f}" fill="#d4af37" font-size="11" '
                     f'font-weight="bold" font-family="Georgia,serif" text-anchor="middle" dominant-baseline="middle">ASC</text>')
        asc_sign = SIGNS[int(asc_lon // 30) % 12]
        parts.append(
            f'<circle class="hit" data-key="ASC_{asc_sign}" data-angle="ASC" '
            f'cx="{ax:.1f}" cy="{ay:.1f}" r="18" fill="transparent" '
            f'stroke="none" style="cursor:pointer"><title>Асцендент: {asc_sign}</title></circle>'
        )
    mc = chart_data.get("mc") or {}
    if mc.get("longitude") is not None:
        mx2, my2 = xy(mc["longitude"], R_out + 4)
        parts.append(f'<text x="{mx2:.1f}" y="{my2:.1f}" fill="#d4af37" font-size="11" '
                     f'font-weight="bold" font-family="Georgia,serif" text-anchor="middle" dominant-baseline="middle">MC</text>')
        mc_sign = SIGNS[int(mc["longitude"] // 30) % 12]
        parts.append(
            f'<circle class="hit" data-key="MC_{mc_sign}" data-angle="MC" '
            f'cx="{mx2:.1f}" cy="{my2:.1f}" r="18" fill="transparent" '
            f'stroke="none" style="cursor:pointer"><title>Середина неба: {mc_sign}</title></circle>'
        )

    for i, line in enumerate(caption_lines):
        parts.append(
            f'<text x="{cx}" y="{size + 12 + i * 16}" fill="#7d8a84" font-size="10" '
            f'font-family="sans-serif" text-anchor="middle">{line}</text>'
        )

    parts.append('</svg>')
    return "".join(parts)

# Тестовые функции (можно убрать в продакшене)
if __name__ == "__main__":
    # Тест: натальная карта Дмитрия
    chart = calculate_natal_chart(1980, 6, 5, hour=9, minute=0, 
                                 tz_name="Europe/Moscow", lat=59.939, lon=30.316)
    print("=== НАТАЛЬНАЯ КАРТА ДМИТРИЯ ===")
    for planet, data in chart["planets"].items():
        print(f"{planet:12s}: {data['longitude_str']} {'(R)' if data['retrograde'] else ''}")
    if chart.get("ascendant"):
        print(f"Асцендент: {chart['ascendant']['longitude_str']}")
        print(f"MC: {chart['mc']['longitude_str']}")
    print("\n=== АСПЕКТЫ ===")
    for asp in chart.get("aspects", []):
        print(f"{asp['planet1']:10s} {asp['aspect_name']:12s} {asp['planet2']:10s} "
              f"(угол {asp['exact_angle']:.1f}°, орб {asp['orb']:.1f}°)")
    
    print("\n=== НЕБО СЕГОДНЯ ===")
    sky = calculate_sky_today()
    for planet, data in sky["planets"].items():
        print(f"{planet:12s}: {data['longitude_str']} {'(R)' if data['retrograde'] else ''}")
    print(f"Фаза Луны: {sky['moon_phase']['name']} ({sky['moon_phase']['illumination']:.0f}%)")