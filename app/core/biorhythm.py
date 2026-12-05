"""
Биоритмы: физический, эмоциональный и интеллектуальный циклы.

Расчёт строгий, без LLM. Три синусоиды от даты рождения:
  • физический   — 23 дня
  • эмоциональный — 28 дней
  • интеллектуальный — 33 дня

День рождения — начало всех трёх циклов (нулевая фаза, значение 0).
Дальше значение = sin(2π · дни / период), в процентах от −100 до +100.

Что важно понимать и что честно сказано в ответе:
  • Это не «прогноз событий», а распределение условных подъёмов и спадов.
  • Научных подтверждений у биоритмов нет — есть привычная методика
    и её арифметика. Мы показываем именно арифметику.
  • Критические дни (переход через ноль) считаются отдельно: в них
    цикл меняет знак, и в методике их считают «днями перелома».

Считаем на локальную дату пользователя, а не на UTC: человек живёт
по своим суткам, и «сегодня» у него своё.
"""

import math
from datetime import date, timedelta
from typing import Dict, List, Optional

# Циклы: ключ, название, период в днях
CYCLES = [
    ("physical", "Физический", 23),
    ("emotional", "Эмоциональный", 28),
    ("intellectual", "Интеллектуальный", 33),
]

# Трактовки по уровням. Границы подобраны так, чтобы «высокий» был
# заметным, а не размазанным: |v| ≥ 70 это верхняя треть синусоиды.
LEVEL_TEXT = {
    "high": {
        "physical": "Силы в запасе: тело охотно идёт на нагрузку, восстановление идёт быстро.",
        "emotional": "Настроение ровное и приподнятое, контакт с людьми даётся легко.",
        "intellectual": "Голова работает ясно: хорошо для решений, разбора и учёбы.",
    },
    "mid": {
        "physical": "Обычное состояние: нагрузки переносятся нормально, без запаса и без провала.",
        "emotional": "Фон ровный: и радость, и раздражение требуют внешнего повода.",
        "intellectual": "Внимание держится, но требует пауз: длинные задачи лучше дробить.",
    },
    "low": {
        "physical": "Запас ниже обычного: тяжёлые нагрузки даются дороже, восстановление дольше.",
        "emotional": "Чувствительность повышена: мелочи задевают сильнее, чем обычно.",
        "intellectual": "Сосредоточиться труднее: решения лучше отложить, если есть выбор.",
    },
    "critical": {
        "physical": "Критический день цикла: значение проходит через ноль, тело может «врать» — и в подъём, и в спад.",
        "emotional": "Критический день цикла: настроение менее устойчиво, чем показывают цифры.",
        "intellectual": "Критический день цикла: возможны сбои внимания на ровном месте.",
    },
}


def days_alive(birth: date, target: date) -> int:
    """Сколько дней прошло от рождения до целевой даты."""
    return (target - birth).days


def value_for(days: int, period: int) -> float:
    """
    Значение цикла в процентах, от −100 до +100.

    День рождения — ноль (начало цикла). Через четверть периода — максимум.
    """
    return round(100.0 * math.sin(2 * math.pi * days / period), 1)


def is_critical(days: int, period: int) -> bool:
    """
    Критический день: цикл переходит через ноль.

    В методике это дни смены знака — день деления периода пополам и дни
    около начала цикла. Допуск ±0,5 дня, чтобы не пропустить границу
    из-за округления при счёте в целых днях.
    """
    phase = days % period
    half = period / 2
    return abs(phase) <= 0.5 or abs(phase - half) <= 0.5


def level_for(value: float, critical: bool = False) -> str:
    """Уровень цикла: критический важнее значения."""
    if critical:
        return "critical"
    if value >= 70:
        return "high"
    if value <= -70:
        return "low"
    return "mid"


def _cycle_row(key: str, name: str, period: int, days: int) -> Dict:
    value = value_for(days, period)
    critical = is_critical(days, period)
    level = level_for(value, critical)
    phase = days % period
    return {
        "key": key,
        "name": name,
        "period": period,
        "value": value,
        "level": level,
        "critical": critical,
        "day_in_cycle": phase if phase else period,
        "phase_degrees": round(360.0 * (days % period) / period, 1),
        "text": LEVEL_TEXT[level][key],
        "how": (
            f"{days} дней от рождения, период {period} дней, "
            f"день цикла {phase if phase else period} из {period}, "
            f"sin(2π·{days}/{period}) = {value:+.1f}%"
        ),
    }


def calculate_biorhythm(
    birth: date,
    target: Optional[date] = None,
    days_ahead: int = 14,
) -> Dict:
    """
    Биоритмы на дату плюс график на несколько дней вперёд.

    График нужен, чтобы было видно направление: сегодня −20, а через
    три дня +40 — это совсем другой разговор, чем «сегодня −20».
    """
    target = target or date.today()
    if birth > target:
        raise ValueError("Дата рождения позже целевой даты")

    total = days_alive(birth, target)
    cycles = [_cycle_row(k, n, p, total) for k, n, p in CYCLES]

    # Точки графика: равномерно по дням, без пропусков
    chart: Dict[str, List[Dict]] = {}
    for key, name, period in CYCLES:
        row = []
        for i in range(days_ahead + 1):
            d = target + timedelta(days=i)
            days = days_alive(birth, d)
            row.append({
                "date": d.isoformat(),
                "days": days,
                "value": value_for(days, period),
            })
        chart[key] = row

    critical_days = []
    for i in range(days_ahead + 1):
        d = target + timedelta(days=i)
        days = days_alive(birth, d)
        hit = [name for key, name, period in CYCLES if is_critical(days, period)]
        if hit:
            critical_days.append({"date": d.isoformat(), "cycles": hit})

    summary = _summary(cycles)

    return {
        "birth_date": birth.isoformat(),
        "target_date": target.isoformat(),
        "days_alive": total,
        "cycles": cycles,
        "chart": chart,
        "critical_days": critical_days,
        "summary": summary,
        "method_note": (
            "Биоритмы считаются по классической методике: три синусоиды "
            f"от даты рождения ({', '.join(str(p) for _, _, p in CYCLES)} дней). "
            "Это арифметика, а не прогноз событий: у методики нет научного "
            "подтверждения, и воспринимать её стоит как повод присмотреться "
            "к себе, а не как предсказание."
        ),
    }


def _summary(cycles: List[Dict]) -> str:
    """
    Сводка словами. Нужна, чтобы человеку не приходилось самому
    сопоставлять три числа.
    """
    by_key = {c["key"]: c for c in cycles}
    phys = by_key["physical"]
    emo = by_key["emotional"]
    intl = by_key["intellectual"]

    parts = []
    highs = [c["name"].lower() for c in cycles if c["level"] == "high"]
    lows = [c["name"].lower() for c in cycles if c["level"] == "low"]
    crit = [c["name"].lower() for c in cycles if c["critical"]]

    if highs:
        parts.append("На подъёме: " + ", ".join(highs))
    if lows:
        parts.append("На спаде: " + ", ".join(lows))
    if crit:
        parts.append("Критический день: " + ", ".join(crit))
    if not parts:
        parts.append("Все три цикла в средней зоне — заметных подъёмов и спадов нет")

    # Практический вывод: что делать с этим днём
    if phys["level"] == "low" and intl["level"] == "high":
        parts.append("Тело просит паузы, а голова работает: день для умственной работы, не для нагрузки")
    elif phys["level"] == "high" and emo["level"] == "low":
        parts.append("Силы есть, а настроение подводит: полезны задачи, где важен результат, а не общение")
    elif intl["level"] == "low" and phys["level"] != "low":
        parts.append("Внимание подводит: важные решения лучше проверить дважды или отложить")

    return ". ".join(parts) + "."
