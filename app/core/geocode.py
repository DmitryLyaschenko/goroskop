"""Поиск населённого пункта и определение часового пояса по координатам.

Раньше это делал браузер: запрос уходил без страны, страна не определялась,
и любой город мира получал московский пояс. Здесь тот же справочник, но
с областью и страной, до пяти вариантов, и пояс считается по координатам.

Правила справочника (Nominatim): один запрос в секунду, свой User-Agent,
кэш на сутки. Без этого нас заблокируют, и поиск перестанет работать всем.
"""

import threading
import time
from typing import Optional

import requests

USER_AGENT = "goroskop-service/1.0 (birth place search; contact: pigmus.online)"
NOMINATIM = "https://nominatim.openstreetmap.org/search"

# Не больше одного запроса в секунду — требование справочника.
_MIN_INTERVAL = 1.1
_last_call = 0.0
_lock = threading.Lock()

# Кэш: запрос → (время, результат). Живёт сутки.
_CACHE_TTL = 24 * 3600
_cache: dict[str, tuple[float, list]] = {}

_tf = None
_tf_lock = threading.Lock()


def _timezone_finder():
    """Справочник координат → часовой пояс. Грузится один раз, весит немало."""
    global _tf
    if _tf is None:
        with _tf_lock:
            if _tf is None:
                try:
                    from timezonefinder import TimezoneFinder
                    _tf = TimezoneFinder()
                except Exception:
                    _tf = False
    return _tf or None


def tz_at(lat: float, lon: float) -> Optional[str]:
    tf = _timezone_finder()
    if not tf:
        return None
    try:
        return tf.timezone_at(lat=lat, lng=lon)
    except Exception:
        return None


def _throttle():
    global _last_call
    with _lock:
        wait = _MIN_INTERVAL - (time.time() - _last_call)
        if wait > 0:
            time.sleep(wait)
        _last_call = time.time()


def _label(item: dict) -> tuple[str, str, str]:
    """Разбирает ответ справочника на (название, область, страна)."""
    addr = item.get("address") or {}
    name = item.get("name") or (item.get("display_name") or "").split(",")[0]
    region = (
        addr.get("state")
        or addr.get("region")
        or addr.get("province")
        or addr.get("county")
        or ""
    )
    country = addr.get("country") or ""
    return name.strip(), region.strip(), country.strip()


# Слова, по которым видно административную единицу, а не сам населённый пункт.
_ADMIN_WORDS = (
    "городской округ", "городское поселение", "муниципальный район",
    "сельское поселение", "муниципальное образование", "поселение",
)

_PLACE_TYPES = ("city", "town", "village", "hamlet", "locality", "municipality")


def _rank(item: dict) -> tuple[int, int]:
    """Чем меньше число, тем больше это похоже на город, а не на округ.

    Справочник иногда ставит первым «городской округ Омск» — человеку нужен
    Омск. Поэтому административные единицы уходят вниз списка, а не исчезают:
    если другого варианта нет, показать всё равно лучше, чем ничего.
    """
    name = (item.get("name") or "").lower()
    admin = 1 if any(w in name for w in _ADMIN_WORDS) else 0
    kind = (item.get("addresstype") or item.get("type") or "").lower()
    not_place = 0 if kind in _PLACE_TYPES else 1
    return (admin + not_place, int(item.get("place_rank") or 30))


def search(query: str, limit: int = 5) -> list[dict]:
    """Ищет населённые пункты. Возвращает список вариантов — может быть пустым.

    Пустой список здесь не ошибка: ошибка — это когда из пустого результата
    потом молча делают Москву. Решение принимает вызывающий код.
    """
    q = (query or "").strip()
    if len(q) < 2:
        return []

    key = f"{q.lower()}|{limit}"
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < _CACHE_TTL:
        return hit[1]

    _throttle()
    try:
        resp = requests.get(
            NOMINATIM,
            params={
                "q": q,
                "format": "jsonv2",
                # Без этого параметра страна не приходит — из-за этого
                # раньше всем городам доставался московский пояс.
                "addressdetails": 1,
                "limit": max(1, min(limit, 10)),
                "accept-language": "ru",
                # Нам нужны города и посёлки, а не улицы и кафе.
                "featureType": "city",
            },
            headers={"User-Agent": USER_AGENT, "Accept-Language": "ru"},
            timeout=10,
        )
        resp.raise_for_status()
        raw = resp.json()
    except Exception:
        # Сеть недоступна — отдаём пусто, но не выдумываем координаты.
        return []

    out = []
    seen = {}
    for item in sorted(raw, key=_rank):
        try:
            lat = float(item["lat"])
            lon = float(item["lon"])
        except (KeyError, TypeError, ValueError):
            continue
        name, region, country = _label(item)
        # Один и тот же город приходит дважды: сам город и его округ
        # («Омск» и «городской округ Омск»). Склеиваем по месту на карте.
        dedup = (round(lat, 2), round(lon, 2))
        if dedup in seen:
            continue
        seen[dedup] = True
        out.append({
            "name": name,
            "region": region,
            "country": country,
            "display_name": item.get("display_name", ""),
            "lat": lat,
            "lon": lon,
            "timezone": tz_at(lat, lon),
        })

    _cache[key] = (time.time(), out)
    return out


def clear_cache() -> None:
    """Для тестов: не тащить состояние между проверками."""
    _cache.clear()
