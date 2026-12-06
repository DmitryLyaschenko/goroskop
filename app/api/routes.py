# app/api/routes.py
import os
import sqlite3
import time
from pathlib import Path
from datetime import date
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field, field_validator, model_validator
from typing import Optional, Dict, Any
from app.core.calculations import (
    calculate_natal_chart,
    calculate_transits,
    calculate_compatibility,
    calculate_sky_today,
    calculate_period_forecast,
    generate_chart_svg
)
from app.core.numbers import calculate_numbers, meaning_for
from app.core.matrix import calculate_matrix, arcana_meaning
from app.core.biorhythm import calculate_biorhythm
from app.core.reading import (
    build_reading,
    strip_markdown,
    build_now,
    build_transit_reading,
    build_period_reading,
)
from app.core.cards import (
    get_card_by_key,
    get_angle_card,
    get_aspect_card,
    planets_in_signs,
    stats as cards_stats,
)
from app.core.llm import (
    generate_horoscope_text,
    generate_compatibility_text,
    generate_transit_text,
    generate_period_forecast_text,
    generate_sky_today_text
)

router = APIRouter()

# ---- Учёт пользователей (cookie-профили + задел под регистрацию) ----
# Персональные данные на сервере не хранятся, пока AUTH_ENABLED=false.
from app.db.accounts import init_accounts_db, AUTH_ENABLED

# ---- История запросов (SQLite) ----
HISTORY_DB = Path(__file__).resolve().parent.parent / "data" / "history.db"


def init_history_db() -> None:
    HISTORY_DB.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(HISTORY_DB) as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at REAL NOT NULL,
                user_key TEXT NOT NULL DEFAULT '',
                mode TEXT NOT NULL,
                kind TEXT DEFAULT '',
                title TEXT NOT NULL,
                result_text TEXT,
                svg TEXT
            )"""
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_hist_user ON history(user_key, created_at)")
        # Миграция: добавить колонку svg в существующую таблицу
        cols = [r[1] for r in conn.execute("PRAGMA table_info(history)").fetchall()]
        if "svg" not in cols:
            conn.execute("ALTER TABLE history ADD COLUMN svg TEXT")


def save_history(user_key: str, mode: str, kind: str, title: str, result_text: str, svg: str = "") -> None:
    try:
        with sqlite3.connect(HISTORY_DB) as conn:
            conn.execute(
                "INSERT INTO history (created_at, user_key, mode, kind, title, result_text, svg) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (time.time(), user_key or '', mode, kind or '', title, result_text, svg or ''),
            )
    except Exception:
        pass


init_history_db()

# ---- Models ----
class BirthData(BaseModel):
    year: int = Field(..., ge=1900, le=2100)
    month: int = Field(..., ge=1, le=12)
    day: int = Field(..., ge=1, le=31)
    hour: Optional[int] = Field(None, ge=0, le=23)
    minute: Optional[int] = Field(None, ge=0, le=59)
    timezone: str = Field("Europe/Moscow", description="IANA timezone name, e.g. Europe/Moscow")
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)
    # Насколько известно время рождения:
    # exact — точное, approx — приблизительное,
    # part_of_day — только часть суток, unknown — не известно совсем.
    time_accuracy: str = Field("exact", max_length=16)
    time_range_minutes: Optional[int] = Field(None)
    day_part: Optional[str] = Field(None, max_length=16)
    # Насколько известно место рождения:
    # exact — выбран конкретный населённый пункт,
    # timezone — известен только часовой пояс,
    # unknown — не известно совсем.
    place_accuracy: str = Field("exact", max_length=16)
    place_city: str = Field("", max_length=200)
    user_key: str = Field("", max_length=100)

    @model_validator(mode="after")
    def _check_real_date(self):
        """31 февраля и прочие несуществующие даты — 422, а не 500 из datetime()."""
        try:
            date(self.year, self.month, self.day)
        except ValueError:
            raise ValueError(f"несуществующая дата: {self.day:02d}.{self.month:02d}.{self.year}")
        return self

    @field_validator("timezone")
    @classmethod
    def _check_timezone(cls, v: str) -> str:
        """Неизвестная зона — 422. Молчаливый откат в UTC давал карту, сдвинутую на часы."""
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError, TypeError):
            raise ValueError(f"неизвестный часовой пояс: {v!r}")
        return v

    @field_validator("time_accuracy")
    @classmethod
    def _check_accuracy(cls, v: str) -> str:
        """Неизвестный вид точности — 422, а не тихое «считаем точным»."""
        from app.core.time_input import ACCURACIES
        if v not in ACCURACIES:
            raise ValueError(f"неизвестный вид точности времени: {v!r}")
        return v

    @field_validator("place_accuracy")
    @classmethod
    def _check_place_accuracy(cls, v: str) -> str:
        """Неизвестный вид места — 422. Иначе можно случайно вернуть Москву."""
        from app.core.place_input import PLACE_ACCURACIES
        if v not in PLACE_ACCURACIES:
            raise ValueError(f"неизвестный вид места рождения: {v!r}")
        return v

    @field_validator("time_range_minutes")
    @classmethod
    def _check_range(cls, v):
        """Разброс времени — только из оговорённого набора (30, 60, 120 минут)."""
        from app.core.time_input import RANGES
        if v is None:
            return v
        if v not in RANGES:
            raise ValueError(f"разброс времени должен быть одним из {RANGES}, получено {v!r}")
        return v

    @field_validator("day_part")
    @classmethod
    def _check_day_part(cls, v):
        """Часть суток — только из известного набора."""
        from app.core.time_input import DAY_PARTS
        if v is None:
            return v
        if v not in DAY_PARTS:
            raise ValueError(f"неизвестная часть суток: {v!r}")
        return v

class CompatibilityRequest(BaseModel):
    person1: BirthData
    person2: BirthData

class TransitRequest(BaseModel):
    birth_data: BirthData
    target_year: int = Field(..., ge=1900, le=2100)
    target_month: int = Field(..., ge=1, le=12)
    target_day: int = Field(..., ge=1, le=31)
    target_hour: Optional[int] = Field(None, ge=0, le=23)
    target_minute: Optional[int] = Field(None, ge=0, le=59)

class SkyTodayRequest(BaseModel):
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)

class NumbersRequest(BaseModel):
    """Числа: нужна только дата рождения и, по желанию, имя."""
    day: int = Field(..., ge=1, le=31)
    month: int = Field(..., ge=1, le=12)
    year: int = Field(..., ge=1900, le=2100)
    name: Optional[str] = Field(None, max_length=100, description="Имя для расчёта числа имени")
    user_key: str = Field("", max_length=100)

    @model_validator(mode="after")
    def _check_real_date(self):
        try:
            date(self.year, self.month, self.day)
        except ValueError:
            raise ValueError(f"несуществующая дата: {self.day:02d}.{self.month:02d}.{self.year}")
        return self


class MatrixRequest(BaseModel):
    """Матрица судьбы: только дата рождения."""
    day: int = Field(..., ge=1, le=31)
    month: int = Field(..., ge=1, le=12)
    year: int = Field(..., ge=1900, le=2100)
    user_key: str = Field("", max_length=100)

    @model_validator(mode="after")
    def _check_real_date(self):
        try:
            date(self.year, self.month, self.day)
        except ValueError:
            raise ValueError(f"несуществующая дата: {self.day:02d}.{self.month:02d}.{self.year}")
        return self


class BiorhythmRequest(BaseModel):
    """
    Биоритмы: дата рождения и дата, на которую считать.

    target_day/month/year необязательны — без них берётся сегодняшняя дата
    по часовому поясу пользователя (timezone), а не по времени сервера.
    """
    day: int = Field(..., ge=1, le=31)
    month: int = Field(..., ge=1, le=12)
    year: int = Field(..., ge=1900, le=2100)
    target_day: Optional[int] = Field(None, ge=1, le=31)
    target_month: Optional[int] = Field(None, ge=1, le=12)
    target_year: Optional[int] = Field(None, ge=1900, le=2200)
    timezone: str = Field("Europe/Moscow", max_length=64)
    days_ahead: int = Field(14, ge=0, le=90)
    user_key: str = Field("", max_length=100)

    @model_validator(mode="after")
    def _check_dates(self):
        try:
            self._birth()
        except ValueError:
            raise ValueError(f"несуществующая дата рождения: {self.day:02d}.{self.month:02d}.{self.year}")
        if self.target_day is not None:
            if self.target_month is None or self.target_year is None:
                raise ValueError("для целевой даты нужны день, месяц и год")
            try:
                self._target()
            except ValueError:
                raise ValueError(
                    f"несуществующая целевая дата: "
                    f"{self.target_day:02d}.{self.target_month:02d}.{self.target_year}"
                )
        return self

    @field_validator("timezone")
    @classmethod
    def _check_timezone(cls, v: str) -> str:
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError(f"неизвестный часовой пояс: {v}")
        return v

    def _birth(self) -> date:
        return date(self.year, self.month, self.day)

    def _target(self) -> date:
        if self.target_day is None:
            # «Сегодня» по поясу пользователя
            from datetime import datetime
            return datetime.now(ZoneInfo(self.timezone)).date()
        return date(self.target_year, self.target_month, self.target_day)


# Helper to fill missing lat/lon from timezone? We'll keep simple: use defaults if not provided.
def _get_coords(data: BirthData) -> tuple[float, float]:
    """Координаты места рождения с учётом того, насколько место известно.

    Раньше здесь молча подставлялась Москва. Теперь подстановки нет:
    если место неизвестно, вызывающий код обязан решить, что делать.
    Для старых эндпоинтов, где место не спрашивается (общий фон дня),
    оставлен явный центр пояса пользователя.
    """
    place = _place_of(data)
    if place["lat"] is None or place["lon"] is None:
        from app.core.place_input import TZ_HINTS
        hint = TZ_HINTS.get(data.timezone)
        if hint:
            return hint[1], hint[2]
        return 0.0, 0.0
    return place["lat"], place["lon"]


def _place_of(data: BirthData) -> dict:
    """Вид места рождения и координаты для расчёта (см. app/core/place_input.py)."""
    from app.core.place_input import normalize_place
    return normalize_place(
        data.place_accuracy, data.latitude, data.longitude, data.timezone
    )


def _note_text(note: Optional[dict]) -> str:
    """Плашка в виде обычного текста — для ответов, где нет отдельного поля."""
    if not note:
        return ""
    return "\n".join([f"{note['headline']}."] + list(note.get("lines") or []))


def _sign_of(chart: dict, point: str = "asc") -> Optional[str]:
    """Знак угловой точки карты (Асцендент или MC) — или None, если времени нет."""
    node = chart.get("ascendant" if point == "asc" else "mc")
    if not node:
        return None
    parts = str(node.get("longitude_str", "")).split()
    return parts[-1] if parts else None


def _moon_sign_of(chart: dict) -> Optional[str]:
    """Знак Луны. Нужен, чтобы честно сказать, могла ли она уехать в соседний знак."""
    node = (chart.get("planets") or {}).get("Луна")
    if not node:
        return None
    parts = str(node.get("longitude_str", "")).split()
    return parts[-1] if parts else None


def _reading_with_time(data: BirthData) -> dict:
    """Разбор с учётом того, насколько известно время рождения.

    Возвращает готовый ответ build_reading: с предупреждением о качестве
    входных данных и без связки по Асценденту, если время недостоверно.
    Место рождения учитывается так же: если оно неизвестно, дома и Асцендент
    не считаются вовсе, а в ответе появляется place_note.
    """
    from app.core.time_input import (
        normalize_accuracy, time_for_calc, asc_is_reliable,
        edges, build_time_note, DAY_PARTS,
    )
    from app.core.place_input import build_place_note, houses_are_reliable

    place = _place_of(data)
    place_note = build_place_note(place)
    houses_ok = houses_are_reliable(place)

    lat, lon = place["lat"], place["lon"]

    accuracy = normalize_accuracy(data.time_accuracy, data.hour)
    hour, minute = time_for_calc(data.hour, data.minute, accuracy, data.day_part)

    if place["kind"] == "unknown":
        # Без места время не к чему привязать: «девять утра» — девять утра где?
        # Поэтому карта считается по дате, без домов. Это не потеря данных,
        # а отказ выдумывать широту и долготу.
        hour, minute = None, None
        accuracy = "unknown"

    asc_reliable = asc_is_reliable(accuracy) and place["kind"] != "unknown"

    if place["kind"] == "timezone":
        # Дома считаем, но честно помечаем: пояс — не место.
        houses_ok = False

    chart = calculate_natal_chart(
        year=data.year, month=data.month, day=data.day,
        hour=hour, minute=minute,
        tz_name=data.timezone, lat=lat, lon=lon,
    )

    asc_before = asc_after = None
    moon_before = moon_after = None

    def chart_at(h, m):
        return calculate_natal_chart(
            year=data.year, month=data.month, day=data.day,
            hour=h, minute=m, tz_name=data.timezone, lat=lat, lon=lon,
        )

    if accuracy == "approx":
        span = data.time_range_minutes or 60
        (hb, mb, lb), (ha, ma, la) = edges(hour, minute or 0, span)
        cb, ca = chart_at(hb, mb), chart_at(ha, ma)
        asc_before = {"time": lb, "sign": _sign_of(cb)}
        asc_after = {"time": la, "sign": _sign_of(ca)}
        moon_before, moon_after = _moon_sign_of(cb), _moon_sign_of(ca)
    elif accuracy == "part_of_day":
        part = DAY_PARTS.get(data.day_part or "morning") or DAY_PARTS["morning"]
        cb = chart_at(part["h_from"], 0)
        ca = chart_at(part["h_to"] % 24, 0)
        moon_before, moon_after = _moon_sign_of(cb), _moon_sign_of(ca)
    elif accuracy == "unknown":
        cb = chart_at(0, 0)
        ca = chart_at(23, 0)
        moon_before, moon_after = _moon_sign_of(cb), _moon_sign_of(ca)

    if place["kind"] == "unknown":
        # Плашка про место уже объясняет, почему время не использовано.
        # Две плашки подряд читались бы как два разных признания.
        time_note = None
    else:
        time_note = build_time_note(
            accuracy=accuracy,
            calc_hour=hour,
            calc_minute=minute,
            range_minutes=data.time_range_minutes,
            day_part=data.day_part,
            asc_before=asc_before,
            asc_after=asc_after,
            moon_before=moon_before,
            moon_after=moon_after,
        )

    result = build_reading(chart, asc_reliable=asc_reliable,
                           time_note=time_note, place_note=place_note)
    result["time_accuracy"] = accuracy
    result["time_resolved"] = (
        f"{hour:02d}:{(minute or 0):02d}" if hour is not None else None
    )
    result["place_accuracy"] = place["kind"]
    result["place_note"] = place_note
    result["houses_reliable"] = houses_ok
    result["place_city"] = data.place_city or None
    return result

# ---- Endpoints ----
@router.post("/natal")
async def natal(data: BirthData):
    """Личная натальная карта: колесо, карточки и разбор без нейросети.

    Текст собирается из готовых словарей (app/core/readings) — тот же, что
    в «Полном разборе». Модель здесь не участвует: одинаковый вход даёт
    одинаковый текст, и это можно проверить.
    """
    from app.core.place_input import build_place_note, houses_are_reliable
    from app.core.time_input import (
        normalize_accuracy, time_for_calc, asc_is_reliable, build_time_note,
        edges, DAY_PARTS,
    )
    from app.core.reading import build_reading

    place = _place_of(data)
    place_note = build_place_note(place, for_chart=True)
    lat, lon = place["lat"], place["lon"]

    # Время разбирается так же, как в разборе: «утро» — это 09:00,
    # «приблизительно» — указанное время. Раньше карта брала часы напрямую,
    # поэтому «не знаю время» игнорировалось, а «утро» молча становилось полднем.
    accuracy = normalize_accuracy(data.time_accuracy, data.hour)
    hour, minute = time_for_calc(data.hour, data.minute, accuracy, data.day_part)

    if place["kind"] == "unknown":
        # Без места часам неоткуда взяться: пояс неизвестен.
        hour, minute = None, None
        lat, lon = 0.0, 0.0
        accuracy = "unknown"

    chart = calculate_natal_chart(
        year=data.year,
        month=data.month,
        day=data.day,
        hour=hour,
        minute=minute,
        tz_name=data.timezone,
        lat=lat,
        lon=lon
    )
    # Признак нужен карте: по нему она объясняет, чего на ней нет.
    chart["place_known"] = place["kind"] != "unknown"

    asc_reliable = asc_is_reliable(accuracy) and place["kind"] != "unknown"

    # Что сказать под колесом, если домов нет или они посчитаны по догадке.
    captions = []
    if place["kind"] == "unknown":
        captions.append("Дома и Асцендент не показаны: неизвестно место рождения")
    elif accuracy == "unknown":
        captions.append("Дома и Асцендент не показаны: неизвестно время рождения")
    elif accuracy == "part_of_day":
        captions.append(
            f"Дома и Асцендент посчитаны на {hour:02d}:{minute or 0:02d}: "
            f"известно только время суток"
        )
    elif accuracy == "approx":
        captions.append(
            f"Дома и Асцендент посчитаны на {hour:02d}:{minute or 0:02d}: "
            f"время рождения приблизительное"
        )

    # Разброс времени нужен, чтобы честно сказать про Асцендент и Луну.
    asc_before = asc_after = moon_before = moon_after = None

    def chart_at(h, m):
        return calculate_natal_chart(
            year=data.year, month=data.month, day=data.day,
            hour=h, minute=m, tz_name=data.timezone, lat=lat, lon=lon,
        )

    if accuracy == "approx" and hour is not None:
        (hb, mb, lb), (ha, ma, la) = edges(hour, minute or 0, data.time_range_minutes or 60)
        cb, ca = chart_at(hb, mb), chart_at(ha, ma)
        asc_before = {"time": lb, "sign": _sign_of(cb)}
        asc_after = {"time": la, "sign": _sign_of(ca)}
        moon_before, moon_after = _moon_sign_of(cb), _moon_sign_of(ca)
    elif accuracy == "part_of_day":
        part = DAY_PARTS.get(data.day_part or "morning") or DAY_PARTS["morning"]
        cb, ca = chart_at(part["h_from"], 0), chart_at(part["h_to"] % 24, 0)
        moon_before, moon_after = _moon_sign_of(cb), _moon_sign_of(ca)
    elif accuracy == "unknown":
        cb, ca = chart_at(0, 0), chart_at(23, 0)
        moon_before, moon_after = _moon_sign_of(cb), _moon_sign_of(ca)

    time_note = build_time_note(
        accuracy=accuracy, calc_hour=hour, calc_minute=minute,
        range_minutes=data.time_range_minutes, day_part=data.day_part,
        asc_before=asc_before, asc_after=asc_after,
        moon_before=moon_before, moon_after=moon_after,
        for_chart=True,
    )
    if place["kind"] == "unknown":
        # Плашка места уже объясняет, почему время не использовано. Две
        # оговорки подряд читались бы как два разных признания, причём
        # вторая валила бы вину на время, которого и так нет.
        time_note = None

    # Текст — из готовых словарей. Никакой модели.
    result = build_reading(chart, asc_reliable=asc_reliable,
                           time_note=time_note, place_note=place_note)
    result["title"] = "Личная натальная карта"

    svg = generate_chart_svg(chart, captions=captions)
    # В историю кладём текст без разметки: её показывают и сайт, и бот,
    # а звёздочки в готовом тексте выглядят как мусор.
    plain_text = strip_markdown(result["text"])
    save_history(data.user_key, "natal", "", "Личная натальная карта",
                 plain_text, svg)

    result.update({
        "chart_data": chart,
        "svg": svg,
        "cards": planets_in_signs(chart),
        # Бот и старые клиенты читают поле description. Telegram шлёт текст
        # без разметки, поэтому выделения-звёздочки там только мешают —
        # отдаём тот же текст, но чистыми абзацами.
        "description": plain_text,
        "place_note": place_note,
        "houses_reliable": houses_are_reliable(place),
        "asc_reliable": asc_reliable,
        "time_accuracy": accuracy,
        "time_resolved": f"{hour:02d}:{(minute or 0):02d}" if hour is not None else None,
    })
    return result


@router.get("/card")
async def card(key: str = "", planet: str = "", sign: str = "", aspect: str = ""):
    """
    Карточка-подсказка по ключу.

    Форматы key:
      «Венера_Телец»      — планета в знаке (третий сегмент-дом пока отбрасывается)
      «ASC_Овен» / «MC_Овен» — угол в знаке
      «Солнце-Луна»      — аспект между планетами (порядок любой)
      «Солнце-Луна|трин» — то же плюс тип угла, добавляет пояснение nature

    Либо те же данные через параметры planet+sign или a+b в aspect.
    Если текста нет — 404 с пояснением, а не пустая заглушка.
    """
    if key:
        if "-" in key:
            # Ключ аспекта с карты: «Солнце-Луна|трин» — тип угла идёт после «|».
            # Порядок планет при этом любой.
            pair, _, aspect_kind = key.partition("|")
            a, _, b = pair.partition("-")
            card_data = get_aspect_card(a.strip(), b.strip(), aspect_kind.strip() or None)
        elif "_" in key:
            head, _, rest = key.partition("_")
            if head in ("ASC", "MC"):
                card_data = get_angle_card(head, rest)
            else:
                card_data = get_card_by_key(key)
        else:
            card_data = None
    elif planet and sign:
        card_data = get_card_by_key(f"{planet}_{sign}")
    elif aspect and "-" in aspect:
        a, _, b = aspect.partition("-")
        card_data = get_aspect_card(a.strip(), b.strip())
    else:
        raise HTTPException(status_code=422, detail="Нужен key или planet+sign, либо aspect")

    if not card_data:
        raise HTTPException(status_code=404, detail=f"Подсказки нет: {key or planet + ' ' + sign or aspect}")
    return card_data



@router.post("/reading")
async def reading(data: BirthData):
    """
    Полный разбор натальной карты без нейросети.

    Текст собирается из готовых словарей сфер: вступление, 14 сфер
    по порядку, связки между точками, переходы и итог. Одинаковый
    вход даёт одинаковый текст — это важно для проверки и для
    повторных запросов.

    Если время рождения известно только приблизительно или неизвестно,
    в ответе будет time_note — честное предупреждение о том, что именно
    из-за этого потеряно (см. app/core/time_input.py).
    """
    result = _reading_with_time(data)
    save_history(data.user_key, "reading", "", result["title"], result["text"])
    return result


@router.post("/reading/plain")
async def reading_plain(data: BirthData):
    """
    Тот же разбор, но только текстом — без markdown-пометок.

    Нужен для копирования в буфер и для вставки в письмо: заголовки
    сфере идут отдельной строкой, звёздочек в тексте нет.
    """
    result = _reading_with_time(data)
    return {
        "text": result["text"].replace("**", ""),
        "chars": result["chars"],
        "sections_count": result["sections_count"],
        "time_note": result.get("time_note"),
        "place_note": result.get("place_note"),
    }


@router.get("/geo/search")
async def geo_search(q: str = "", limit: int = 5):
    """Поиск населённого пункта для места рождения.

    Возвращает до пяти вариантов с областью, страной, координатами
    и часовым поясом. Пустой список — нормальный ответ: решение, что делать
    дальше, принимает человек, а не сервер. Раньше браузер брал первый
    результат и подставлял московский пояс, из-за чего Омск считался
    по Москве, а Токио — тоже.
    """
    from app.core.geocode import search
    results = search(q, limit=limit)
    return {
        "query": q,
        "found": len(results),
        "results": results,
        # Если пояс не определился, фронтенд обязан спросить его отдельно.
        "need_timezone": bool(results) and any(r["timezone"] is None for r in results),
    }


@router.get("/geo/zones")
async def geo_zones():
    """Список часовых поясов с городом-представителем — для случая «место неизвестно»."""
    from app.core.place_input import ZONE_CHOICES
    return {"zones": ZONE_CHOICES}


@router.get("/reading/sections")
async def reading_sections():
    """Список сфер разбора в порядке вывода — для интерфейса."""
    from app.core.readings import SPHERES
    return {
        "count": len(SPHERES),
        "items": [
            {"key": k, "title": v["title"], "main": v["main"]}
            for k, v in SPHERES.items()
        ],
    }

@router.get("/cards/stats")
async def cards_stat():
    """Сколько карточек написано — для проверки полноты."""
    return cards_stats()


@router.post("/biorhythm")
async def biorhythm(req: BiorhythmRequest):
    """
    Биоритмы на дату: три цикла, график и критические дни.

    Считается кодом, без LLM: повторный запрос даёт тот же ответ.
    """
    birth = req._birth()
    target = req._target()
    if birth > target:
        raise HTTPException(
            status_code=422,
            detail="Дата рождения позже даты расчёта — биоритмы считаются только вперёд",
        )
    data = calculate_biorhythm(birth, target, req.days_ahead)
    save_history(
        req.user_key,
        "biorhythm",
        "",
        f"Биоритмы на {target.isoformat()}",
        data["summary"],
    )
    return data

@router.post("/numbers")
async def numbers(req: NumbersRequest):
    """
    Числа: жизненный путь, число дня рождения, личный год,
    квадрат Пифагора и (если передано имя) число имени.

    Все значения считаются кодом, не LLM. У каждого — поле `how`
    с расшифровкой, как получено.
    """
    raw = calculate_numbers(
        day=req.day, month=req.month, year=req.year, name=req.name
    )

    # Дополняем смысловыми расшифровками — справочник отдельно от расчёта
    lp = raw["life_path"]
    lp["meaning"] = meaning_for(lp["value"])

    if "name_number" in raw and raw["name_number"]["value"] is not None:
        raw["name_number"]["meaning"] = meaning_for(raw["name_number"]["value"])

    raw["birthday_number"]["meaning"] = meaning_for(raw["birthday_number"]["value"])

    save_history(
        req.user_key, "numbers", "", "Числа",
        f"Жизненный путь: {lp['value']} — {lp['meaning']['title']}", "",
    )

    return raw


@router.post("/matrix")
async def matrix(req: MatrixRequest):
    """
    Матрица судьбы: 22 аркана, четыре ключевые точки.

    У каждой точки — поле `how` (как получено) и `meaning`
    (расшифровка аркана). Методик много, расхождения видны сразу.
    """
    raw = calculate_matrix(day=req.day, month=req.month, year=req.year)

    for key, point in raw["points"].items():
        point["meaning"] = arcana_meaning(point["value"])

    save_history(
        req.user_key, "matrix", "", "Матрица судьбы",
        f"Кто я: аркан {raw['points']['personal']['value']} — "
        f"{raw['points']['personal']['meaning']['name']}", "",
    )

    return raw


@router.post("/compatibility")
async def compatibility(req: CompatibilityRequest):
    lat1, lon1 = _get_coords(req.person1)
    lat2, lon2 = _get_coords(req.person2)
    chart1 = calculate_natal_chart(
        year=req.person1.year,
        month=req.person1.month,
        day=req.person1.day,
        hour=req.person1.hour,
        minute=req.person1.minute,
        tz_name=req.person1.timezone,
        lat=lat1,
        lon=lon1
    )
    chart2 = calculate_natal_chart(
        year=req.person2.year,
        month=req.person2.month,
        day=req.person2.day,
        hour=req.person2.hour,
        minute=req.person2.minute,
        tz_name=req.person2.timezone,
        lat=lat2,
        lon=lon2
    )
    comp = calculate_compatibility(chart1, chart2)
    # Build textual descriptions for LLM
    def chart_to_text(chart):
        lines = []
        for p, d in chart["planets"].items():
            lines.append(f"{p}: {d['longitude_str']} {'(R)' if d['retrograde'] else ''}")
        if chart.get("ascendant"):
            lines.append(f"Асцендент: {chart['ascendant']['longitude_str']}")
            lines.append(f"MC: {chart['mc']['longitude_str']}")
        return "\n".join(lines)
    text1 = chart_to_text(chart1)
    text2 = chart_to_text(chart2)
    # Aspects summary
    asp_lines = []
    for asp in comp.get("planet_aspects", []):
        asp_lines.append(f"{asp['planet1']} {asp['aspect_name']} {asp['planet2']} (угол {asp['exact_angle']:.1f}°)")
    aspects_summary = "\n".join(asp_lines) if asp_lines else "Не найдено значимых аспектов."
    compatibility_text = generate_compatibility_text(text1, text2, aspects_summary)
    # Место рождения у каждого своё: если оно известно неточно, говорим об этом
    # прямо в тексте — иначе человек прочитает разбор, не зная оговорки.
    from app.core.place_input import build_place_note
    notes = []
    for who, person in (("Первый человек", req.person1), ("Второй человек", req.person2)):
        n = build_place_note(_place_of(person))
        if n:
            # Без пометки «чей это» две оговорки подряд читаются как одна.
            n = dict(n, headline=f"{who}: {n['headline'][0].lower()}{n['headline'][1:]}")
            notes.append(n)
    for n in reversed(notes):
        compatibility_text = _note_text(n) + "\n\n" + compatibility_text
    save_history(req.person1.user_key, "compatibility", "", "Совместимость", compatibility_text)
    return {
        "chart1": chart1,
        "chart2": chart2,
        "compatibility_data": comp,
        "description": compatibility_text,
        "place_notes": notes,
    }


class TransitReadingRequest(BaseModel):
    """Разбор по транзитам без ИИ: натальная карта + дата."""
    birth_data: BirthData
    target_year: Optional[int] = Field(None, ge=1800, le=2200)
    target_month: Optional[int] = Field(None, ge=1, le=12)
    target_day: Optional[int] = Field(None, ge=1, le=31)


@router.post("/transit/reading")
async def transit_reading(req: TransitReadingRequest):
    """
    Что происходит у вас сегодня — по готовым текстам, без нейросети.

    Читает аспекты транзитных планет к натальным и называет темы дня.
    Отличие от /transit: там текст пишет модель, здесь он собирается
    из словарей и одинаков на один и тот же день.
    """
    from datetime import datetime as _dt
    lat, lon = _get_coords(req.birth_data)
    natal = calculate_natal_chart(
        year=req.birth_data.year, month=req.birth_data.month, day=req.birth_data.day,
        hour=req.birth_data.hour, minute=req.birth_data.minute,
        tz_name=req.birth_data.timezone, lat=lat, lon=lon,
    )
    now = _dt.now(ZoneInfo(req.birth_data.timezone))
    trans = calculate_transits(
        natal_data=natal,
        target_year=req.target_year or now.year,
        target_month=req.target_month or now.month,
        target_day=req.target_day or now.day,
        target_hour=now.hour, target_minute=now.minute,
    )
    result = build_transit_reading(trans, natal)
    if result.get("text"):
        save_history(req.birth_data.user_key, "transit", "", result["head"], result["text"])
    return result


@router.post("/transit")
async def transit(req: TransitRequest):
    lat, lon = _get_coords(req.birth_data)
    natal = calculate_natal_chart(
        year=req.birth_data.year,
        month=req.birth_data.month,
        day=req.birth_data.day,
        hour=req.birth_data.hour,
        minute=req.birth_data.minute,
        tz_name=req.birth_data.timezone,
        lat=lat,
        lon=lon
    )
    trans = calculate_transits(
        natal_data=natal,
        target_year=req.target_year,
        target_month=req.target_month,
        target_day=req.target_day,
        target_hour=req.target_hour,
        target_minute=req.target_minute
    )
    # Build descriptions
    def chart_to_text(chart):
        lines = []
        planets = chart.get("planets") or chart.get("transit_planets") or {}
        for p, d in planets.items():
            lines.append(f"{p}: {d['longitude_str']} {'(R)' if d['retrograde'] else ''}")
        return "\n".join(lines)
    natal_text = chart_to_text(natal)
    transit_text = chart_to_text(trans)
    # Aspects summary
    asp_lines = []
    for asp in trans.get("aspects_to_natal", []):
        asp_lines.append(f"{asp['transit_planet']} {asp['aspect_name']} натал.{asp['natal_planet']} (угол {asp['exact_angle']:.1f}°)")
    aspects_summary = "\n".join(asp_lines) if asp_lines else "Не найдено значимых аспектов транзитов."
    forecast_text = generate_transit_text(natal_text, transit_text, aspects_summary)
    return {
        "natal_chart": natal,
        "transit_data": trans,
        "description": forecast_text
    }

class SkyTodayRequest(BaseModel):
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)
    user_key: str = Field("", max_length=100)
    # Опционально: данные рождения для персонализации «как это влияет на Вас»
    birth_data: Optional[BirthData] = None



@router.post("/now")
async def now(req: SkyTodayRequest):
    """
    Текущий фон дня без нейросети: знак Солнца, знак Луны, фаза,
    положения планет и описание того, какой день по устройству.

    Отличие от /sky_today: там текст пишет модель, здесь он собран
    из готовых словарей — одинаковый день даёт одинаковый результат.
    """
    lat = req.latitude if req.latitude is not None else 55.7558
    lon = req.longitude if req.longitude is not None else 37.6176
    sky = calculate_sky_today(lat=lat, lon=lon)
    result = build_now(sky)
    if result.get("text"):
        save_history(req.user_key, "now", "", "Сегодня", result["text"])
    return result


@router.post("/sky_today")
async def sky_today(req: SkyTodayRequest):
    lat = req.latitude if req.latitude is not None else 55.7558
    lon = req.longitude if req.longitude is not None else 37.6176
    sky = calculate_sky_today(lat=lat, lon=lon)
    # Build description
    lines = []
    for p, d in sky["planets"].items():
        lines.append(f"{p}: {d['longitude_str']} {'(R)' if d['retrograde'] else ''}")
    lines.append(f"Фаза Луны: {sky['moon_phase']['name']} (освещённость {sky['moon_phase']['illumination']:.0f}%)")

    # Персонализация: если переданы данные рождения — добавляем транзиты к карте
    natal_desc = ""
    if req.birth_data is not None:
        bd = req.birth_data
        blat = bd.latitude if bd.latitude is not None else lat
        blon = bd.longitude if bd.longitude is not None else lon
        natal = calculate_natal_chart(
            year=bd.year, month=bd.month, day=bd.day,
            hour=bd.hour, minute=bd.minute,
            tz_name=bd.timezone, lat=blat, lon=blon,
        )
        from datetime import datetime as _dt
        now = _dt.now()
        trans = calculate_transits(
            natal_data=natal,
            target_year=now.year, target_month=now.month, target_day=now.day,
            target_hour=now.hour, target_minute=now.minute,
        )
        asp = [
            f"{a['transit_planet']} {a['aspect_name']} натал.{a['natal_planet']}"
            for a in trans.get("aspects_to_natal", [])
        ]
        natal_lines = "\n".join(
            f"{p}: {d['longitude_str']}" for p, d in natal.get("planets", {}).items()
        )
        natal_desc = (
            "\n\nНатальная карта:" + "\n" + natal_lines +
            "\n\nТранзиты к натальной карте:\n" + ("\n".join(asp) if asp else "значимых аспектов нет")
        )

    sky_text = "\n".join(lines) + natal_desc
    interpretation = generate_sky_today_text(sky_text)
    save_history(req.user_key, "sky", "персональное" if natal_desc else "", "Небо сегодня", interpretation)
    return {
        "sky_data": sky,
        "description": interpretation
    }


class ForecastRequest(BaseModel):
    birth_data: BirthData
    period: str = Field("today", pattern="^(today|tomorrow|week|month)$", description="Период: today/tomorrow/week/month")
    kind: str = Field("общий", description="Тип: общий/любовный/деловой/здоровье")
    user_key: str = Field("", max_length=100)



@router.post("/period/reading")
async def period_reading(req: ForecastRequest):
    """
    Разбор недели или месяца готовыми текстами, без нейросети.

    Период описывается по транзитам: какие ваши точки задеты
    и какими планетами. Одинаковый период — одинаковый текст.
    """
    from datetime import datetime as _dt, timedelta as _td
    lat, lon = _get_coords(req.birth_data)
    natal = calculate_natal_chart(
        year=req.birth_data.year, month=req.birth_data.month, day=req.birth_data.day,
        hour=req.birth_data.hour, minute=req.birth_data.minute,
        tz_name=req.birth_data.timezone, lat=lat, lon=lon,
    )
    now = _dt.now(ZoneInfo(req.birth_data.timezone))
    offset = 1 if req.period == "tomorrow" else 0
    start = now + _td(days=offset)
    days = {"today": 1, "tomorrow": 1, "week": 7, "month": 30}[req.period]
    period = calculate_period_forecast(
        natal_data=natal,
        start_year=start.year, start_month=start.month, start_day=start.day,
        days=days,
    )
    label = {"today": "Сегодня", "tomorrow": "Завтра",
             "week": "Неделя", "month": "Месяц"}[req.period]
    result = build_period_reading(period, natal, label)
    if result.get("text"):
        save_history(req.user_key, "period", req.period, result["label"], result["text"])
    return result


@router.post("/forecast")
async def forecast(req: ForecastRequest):
    """Прогноз на период (сегодня/завтра/неделю/месяц) с типом (общий/любовный/деловой/здоровье)."""
    from datetime import datetime as _dt, timedelta as _td
    lat, lon = _get_coords(req.birth_data)
    natal = calculate_natal_chart(
        year=req.birth_data.year, month=req.birth_data.month, day=req.birth_data.day,
        hour=req.birth_data.hour, minute=req.birth_data.minute,
        tz_name=req.birth_data.timezone, lat=lat, lon=lon,
    )
    now = _dt.now()
    # Сдвиг начала периода: сегодня / завтра
    offset = 1 if req.period == "tomorrow" else 0
    start = now + _td(days=offset)
    days = {"today": 1, "tomorrow": 1, "week": 7, "month": 30}[req.period]
    period = calculate_period_forecast(
        natal_data=natal,
        start_year=start.year, start_month=start.month, start_day=start.day,
        days=days,
    )

    def chart_to_text(chart):
        planets = chart.get("planets") or chart.get("transit_planets") or {}
        return "\n".join(
            f"{p}: {d['longitude_str']} {'(R)' if d['retrograde'] else ''}"
            for p, d in planets.items()
        )

    # Собираем компактное описание периода
    def fmt_positions(pos):
        return ", ".join(f"{p} {d['longitude_str']}{'(R)' if d['retrograde'] else ''}" for p, d in pos.items())

    aspect_lines = [
        f"{a['date']}: {a['transit_planet']} {a['aspect_name']} натал.{a['natal_planet']}"
        for a in period["aspects"]
    ]
    period_desc = (
        f"Период: {period['start']} — {period['end']} ({days} дн.)\n"
        f"Натальная карта:\n{chart_to_text(natal)}\n\n"
        f"Транзиты на начало: {fmt_positions(period['planets_start'])}\n"
        f"Транзиты на конец: {fmt_positions(period['planets_end'])}\n\n"
        f"Ключевые аспекты периода:\n" + ("\n".join(aspect_lines) if aspect_lines else "значимых аспектов не найдено")
    )
    label = {"today": "сегодня", "tomorrow": "завтра", "week": "неделю", "month": "месяц"}[req.period]
    text = generate_period_forecast_text(period_desc, req.kind, label)
    save_history(req.user_key, f"forecast_{req.period}", req.kind, f"Гороскоп на {label} ({req.kind})", text)
    return {
        "period": period,
        "kind": req.kind,
        "description": text,
    }


@router.get("/history")
async def history(user_key: str = "", days: int = 7, limit: int = 50):
    """История запросов пользователя за N дней (свежие сверху)."""
    cutoff = time.time() - days * 86400
    with sqlite3.connect(HISTORY_DB) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT id, created_at, mode, kind, title, result_text, svg FROM history "
            "WHERE (? = '' OR user_key = ?) AND created_at >= ? "
            "ORDER BY created_at DESC LIMIT ?",
            (user_key, user_key, cutoff, limit),
        ).fetchall()
    return {
        "items": [
            {
                "id": r["id"],
                "created_at": r["created_at"],
                "mode": r["mode"],
                "kind": r["kind"],
                "title": r["title"],
                "result_text": r["result_text"],
                "svg": r["svg"] if "svg" in r.keys() else "",
            }
            for r in rows
        ]
    }


@router.get("/health")
async def health():
    return {
        "status": "ok",
        # Регистрация выключена → ПДн на сервере не хранятся (152-ФЗ).
        "auth_enabled": AUTH_ENABLED,
        "profile_storage": "cookie",
    }