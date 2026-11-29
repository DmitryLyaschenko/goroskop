# app/core/llm.py
import os
import json
import logging
from typing import Optional, Dict, Any
import requests
from dotenv import load_dotenv

load_dotenv()  # loads from .env in the same directory or parent

logger = logging.getLogger(__name__)

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
DEEPSEEK_API_URL = "https://api.deepseek.com/v1/chat/completions"
MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-v4-flash")

def clean_text(text: str) -> str:
    """Постобработка ответа LLM: типографика и зачистка markdown.
    Длинное тире (—) → короткое (–) — правило проекта."""
    import re
    if not text:
        return text
    # Длинное тире → короткое (в т.ч. с пробелами вокруг)
    text = text.replace('\u2014', '\u2013')
    # Тире-маркеры списков в начале строк
    lines = []
    for raw in text.split('\n'):
        line = re.sub(r'^\s*[-*\u2022]\s+', '', raw.rstrip())
        line = re.sub(r'^#{1,6}\s*', '', line)
        lines.append(line)
    text = '\n'.join(lines)
    # Жирный/курсив markdown
    text = text.replace('**', '').replace('__', '')
    # Английские кавычки → ёлочки
    text = re.sub(r'"([^"\n]*)"', r'«\1»', text)
    # Много пустых строк подряд
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def _call_deepseek(messages: list, temperature: float = 0.7, max_tokens: int = 1000) -> Optional[str]:
    """
    Internal function to call DeepSeek API.
    Returns the response text or None on error.
    """
    if not DEEPSEEK_API_KEY:
        logger.error("DEEPSEEK_API_KEY not set")
        return None

    headers = {
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False
    }

    try:
        response = requests.post(DEEPSEEK_API_URL, headers=headers, json=payload, timeout=120)
        response.raise_for_status()
        data = response.json()
        # Expected format: {"choices": [{"message": {"content": "..."}}]}
        if data.get("choices") and len(data["choices"]) > 0:
            msg = data["choices"][0].get("message", {})
            content = (msg.get("content") or "").strip()
            # DeepSeek V4 — reasoning-модель: при исчерпании max_tokens весь ответ
            # может уйти в reasoning_content, а content остаться пустым.
            if not content:
                content = (msg.get("reasoning_content") or "").strip()
            return clean_text(content) or None
        else:
            logger.error(f"Unexpected response format: {data}")
            return None
    except requests.exceptions.RequestException as e:
        logger.error(f"Request to DeepSeek failed: {e}")
        return None
    except (KeyError, IndexError, json.JSONDecodeError) as e:
        logger.error(f"Failed to parse DeepSeek response: {e}")
        return None

def generate_horoscope_text(prompt: str, system_prompt: Optional[str] = None) -> str:
    """
    Generates a horoscope interpretation using DeepSeek.
    :param prompt: The user prompt containing the data to interpret.
    :param system_prompt: Optional system message to guide the model.
    :return: Generated text or a fallback message.
    """
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    result = _call_deepseek(messages, temperature=0.8, max_tokens=12000)
    if result is None:
        # Fallback: return a simple message indicating the error
        return "(Не удалось получить интерпретацию от LLM. Попробуйте позже.)"
    return result

def generate_compatibility_text(chart1_desc: str, chart2_desc: str, aspects_summary: str) -> str:
    """Specific prompt for compatibility."""
    system = "Ты — опытный астролог, специализирующийся на анализе совместимости пар. Давай понятный разбор сильных и слабых сторон отношений, зон конфликта и советов по гармонизации. Объём — примерно 350–500 слов (не больше). Без markdown-разметки (никаких #, *, нумерованных списков) — только обычный текст абзацами. Обращайся на «Вы»."
    user = f"""Натальная карта 1:
{chart1_desc}

Натальная карта 2:
{chart2_desc}

Краткое описание аспектов между картами:
{aspects_summary}

Пожалуйста, предоставь разбор совместимости в виде связного текста."""
    return generate_horoscope_text(user, system_prompt=system)

def generate_transit_text(natal_desc: str, transit_desc: str, aspects_summary: str) -> str:
    """Specific prompt for transit/forecast."""
    system = "Ты — астролог, который умеет объяснять влияние текущих транзитов на натальную карту человека. Дай практичный прогноз на период, выделив ключевые темы и рекомендации. Объём — примерно 350–500 слов (не больше). Без markdown-разметки (никаких #, *, нумерованных списков) — только обычный текст абзацами. Обращайся на «Вы»."
    user = f"""Натальная карта:
{natal_desc}

Текущие транзиты (планеты и их позиции):
{transit_desc}

Ключевые аспекты транзитов к натальным планетам:
{aspects_summary}

Составить прогноз и советы."""
    return generate_horoscope_text(user, system_prompt=system)

def generate_period_forecast_text(period_desc: str, kind: str, period_label: str) -> str:
    """Прогноз на период (день/неделю/месяц) с типом (общий/любовный/деловой/здоровье)."""
    focus = {
        'общий': ('общий астрологический фон периода', 'важные темы, энергии, возможности и предостережения'),
        'любовный': ('темы отношений и чувств', 'знакомства, притяжение, развитие или напряжение в отношениях'),
        'деловой': ('работа, деньги и дела', 'возможности для карьеры, сделок, финансовые темы и риски'),
        'здоровье': ('темы самочувствия и ресурса', 'энергия, восстановление, на что обратить внимание'),
    }
    theme, what = focus.get(kind, focus['общий'])
    system = (
        f"Ты — астролог. Дай прогноз на {period_label} с акцентом на {theme}: {what}. "
        "Пиши понятно, практично и без фатализма, с уважением к читателю (на «Вы»). "
        "Объём — 300–450 слов. Без markdown (никаких #, *, нумерованных списков), "
        "только обычный текст абзацами."
    )
    user = f"Прогноз на {period_label}, тема: {kind}.\n\nРасчёт:\n{period_desc}\n\nДай прогноз с практическими советами."
    return generate_horoscope_text(user, system_prompt=system)


def generate_sky_today_text(sky_desc: str) -> str:
    """Specific prompt for sky today."""
    system = ("Ты — астролог, который пишет краткое, но ёмкое описание текущего "
              "астрологического фона. Упомяни ретроградные планеты, фазу Луны, "
              "общую энергию дня и дай совет. Если в данных есть натальная карта и "
              "транзиты — обязательно свяжи общий фон с личной картой человека "
              "(какие именно темы и дома это затрагивает), обращаясь на «Вы». "
              "Объём — 250–350 слов. Без markdown, только обычный текст абзацами.")
    user = f"""Текущее положение планет и другие астрологические показатели:
{sky_desc}

Напиши гороскоп на сегодня."""
    return generate_horoscope_text(user, system_prompt=system)

def generate_personality_text(chart_desc: str) -> str:
    """Specific prompt for natal chart personality."""
    system = "Ты — астролог-консультант. На основе натальной карты опиши личность человека: сильные стороны, таланты, потенциальные трудности, рекомендации по развитию. Пиши понятно, без излишней мистики. Объём — примерно 350–500 слов (не больше). Без markdown-разметки (никаких #, *, нумерованных списков) — только обычный текст абзацами. Обращайся на «Вы»."
    user = f"""Натальная карта:
{chart_desc}

Опиши личность и дай рекомендации."""
    return generate_horoscope_text(user, system_prompt=system)