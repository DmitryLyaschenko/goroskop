# app/bot/bot.py
"""Telegram-бот сервиса «Гороскоп» (aiogram 2.25.2, webhook).

Режимы: прогнозы (сегодня/завтра/неделя/месяц), натальная карта (+PDF),
«Небо сегодня», совместимость, история за 7 дней.
"""
import asyncio
import html
import io
import logging
import os
import re
import tempfile

from aiogram import Bot, Dispatcher, types
from aiogram.contrib.fsm_storage.memory import MemoryStorage
from aiogram.contrib.middlewares.logging import LoggingMiddleware
from aiogram.dispatcher import FSMContext
from aiogram.dispatcher.filters.state import State, StatesGroup
from aiogram.utils.executor import start_webhook

import requests
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
API_BASE_URL = os.getenv("API_BASE_URL", "http://api:8000/api")  # internal docker network
WEBHOOK_HOST = os.getenv("WEBHOOK_HOST", "https://pigmus.online")
WEBHOOK_PATH = f"/bot/{BOT_TOKEN}"
WEBHOOK_URL = f"{WEBHOOK_HOST}{WEBHOOK_PATH}"
WEB_URL = "https://pigmus.online/goroskop/"

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("goroskop-bot")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(bot, storage=MemoryStorage())
dp.middleware.setup(LoggingMiddleware())

# --- Фоновые задачи (тяжёлые вызовы API не держим в webhook-ответе) ---------
TASKS: set = set()


def spawn(coro):
    task = asyncio.create_task(_guard(coro))
    TASKS.add(task)
    task.add_done_callback(TASKS.discard)
    return task


async def _guard(coro):
    try:
        await coro
    except Exception:
        log.exception("Фоновая задача завершилась ошибкой")


async def ack(callback: types.CallbackQuery, text: str = None, show_alert: bool = False):
    """Мягкое подтверждение callback: просроченный или невалидный query не роняет хендлер."""
    try:
        await bot.answer_callback_query(callback.id, text=text, show_alert=show_alert)
    except Exception as e:
        log.warning(f"answer_callback_query failed: {e}")


# --- Тексты ----------------------------------------------------------------
START_TEXT = (
    "🌌 <b>Гороскоп</b>\n\n"
    "Астрологические расчёты на реальных положениях планет – простым языком.\n\n"
    "<b>Как это работает:</b>\n"
    "• Выберите вид гороскопа\n"
    "• Укажите дату, время и место рождения\n"
    "• Получите расчёт и толкование\n\n"
    "/history – история запросов\n"
    "/help – подробная справка\n"
    "/donate – поддержать проект"
)

HELP_TEXT = (
    "❓ <b>Справка</b>\n\n"
    "<b>Как пользоваться:</b>\n"
    "• Выберите вид гороскопа на экране /start\n"
    "• Укажите дату, время и место рождения\n"
    "• Получите расчёт и толкование\n\n"
    "<b>Виды гороскопов:</b>\n"
    "• 🌅 На сегодня, 🌇 На завтра – прогноз на день\n"
    "• 📅 На неделю, 🗓 На месяц – прогноз на период\n"
    "• 🔮 Натальная карта – карта рождения (SVG + PDF)\n"
    "• 🌠 Небо сегодня – текущее положение планет\n"
    "• 💞 Совместимость – разбор пары\n\n"
    "<b>Типы прогнозов:</b> общий, любовный, деловой, здоровье.\n\n"
    "<b>Время рождения:</b>\n"
    "• Знаете время – карта точнее (дома и Асцендент)\n"
    "• Не знаете – выберите «Не знаю», расчёт пойдёт без домов\n\n"
    "<b>Часовой пояс:</b>\n"
    "• Город определяется автоматически\n"
    "• Если город не распознан – выберите часовой пояс вручную\n"
    "• Москва = GMT+3\n\n"
    "<b>Команды:</b>\n"
    "/start – приветствие и меню\n"
    "/history – история запросов за 7 дней\n"
    "/help – эта справка\n"
    "/donate – поддержать проект\n\n"
    "Веб-версия: " + WEB_URL
)

DONATE_TEXT = (
    "❤️ <b>Поддержать проект</b>\n\n"
    "«Гороскоп» бесплатный, но серверы и API стоят денег.\n"
    "Будем рады любой поддержке информационной, рекламной и, конечно, денежной.\n"
    "Если хотите сказать спасибо в денежной форме:\n"
    "💳 Карта Сбербанка: <code>2202 2081 8304 6029</code>\n"
    "👛 Кошелёк ЮMoney: <code>4100 1810 4096 276</code>\n\n"
    "Спасибо за поддержку! 🙏"
)

UNKNOWN_CITY_TEXT = (
    "Место рождения не распознано, выберите часовой пояс места рождения."
)

GMT_OFFSETS = [2, 3, 4, 5, 6, 7]

# --- API -------------------------------------------------------------------
def api_post(endpoint: str, json_data: dict):
    url = f"{API_BASE_URL}{endpoint}"
    try:
        resp = requests.post(url, json=json_data, timeout=180)
        if resp.status_code >= 400:
            log.error(f"API {endpoint} → HTTP {resp.status_code}: {resp.text[:400]}")
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        log.error(f"API call to {endpoint} failed: {e}")
        return None


def api_get(endpoint: str, params: dict):
    url = f"{API_BASE_URL}{endpoint}"
    try:
        resp = requests.get(url, params=params, timeout=30)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        log.error(f"API GET {endpoint} failed: {e}")
        return None


async def api_post_async(endpoint: str, json_data: dict):
    """Неблокирующая обёртка – не замораживает event loop бота."""
    return await asyncio.to_thread(api_post, endpoint, json_data)


async def api_get_async(endpoint: str, params: dict):
    return await asyncio.to_thread(api_get, endpoint, params)


def send_long(chat_id, text: str, limit: int = 3900, reply_markup=None):
    """Отправляет длинный текст частями (лимит Telegram ~4096)."""
    text = (text or '').strip()
    if not text:
        return
    parts = []
    while len(text) > limit:
        cut = text.rfind('\n', 0, limit)
        if cut < limit // 2:
            cut = limit
        parts.append(text[:cut].rstrip())
        text = text[cut:].lstrip('\n')
    if text:
        parts.append(text)
    for i, p in enumerate(parts):
        payload = {'chat_id': chat_id, 'text': p}
        if reply_markup is not None and i == len(parts) - 1:
            payload['reply_markup'] = reply_markup
        try:
            requests.post(
                f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                json=payload,
                timeout=30,
            )
        except Exception as e:
            log.error(f"send_long failed: {e}")
            break
    log.info(f"send_long: отправлено {len(parts)} частей, всего {sum(len(p) for p in parts)} симв")


# Справочник крупных городов (для стабильного распознавания без ключей)
CITY_CACHE = {
    'москва': (55.7558, 37.6176, 'Europe/Moscow', 'Москва'),
    'санкт-петербург': (59.939, 30.316, 'Europe/Moscow', 'Санкт-Петербург'),
    'спб': (59.939, 30.316, 'Europe/Moscow', 'Санкт-Петербург'),
    'питер': (59.939, 30.316, 'Europe/Moscow', 'Санкт-Петербург'),
    'ленинград': (59.939, 30.316, 'Europe/Moscow', 'Ленинград'),
    'новосибирск': (55.0084, 82.9357, 'Asia/Novosibirsk', 'Новосибирск'),
    'екатеринбург': (56.8389, 60.6057, 'Asia/Yekaterinburg', 'Екатеринбург'),
    'казань': (55.7963, 49.1088, 'Europe/Moscow', 'Казань'),
    'нижний новгород': (56.3269, 44.0059, 'Europe/Moscow', 'Нижний Новгород'),
    'челябинск': (55.1644, 61.4368, 'Asia/Yekaterinburg', 'Челябинск'),
    'самара': (53.1959, 50.1002, 'Europe/Samara', 'Самара'),
    'омск': (54.9885, 73.3242, 'Asia/Omsk', 'Омск'),
    'ростов-на-дону': (47.2225, 39.7187, 'Europe/Moscow', 'Ростов-на-Дону'),
    'уфа': (54.7388, 55.9721, 'Asia/Yekaterinburg', 'Уфа'),
    'красноярск': (56.0153, 92.8932, 'Asia/Krasnoyarsk', 'Красноярск'),
    'воронеж': (51.6720, 39.1843, 'Europe/Moscow', 'Воронеж'),
    'пермь': (58.0105, 56.2502, 'Asia/Yekaterinburg', 'Пермь'),
    'волгоград': (48.7080, 44.5133, 'Europe/Volgograd', 'Волгоград'),
    'краснодар': (45.0355, 38.9753, 'Europe/Moscow', 'Краснодар'),
    'саратов': (51.5336, 46.0343, 'Europe/Saratov', 'Саратов'),
    'тюмень': (57.1522, 65.5272, 'Asia/Yekaterinburg', 'Тюмень'),
    'иркутск': (52.2870, 104.3050, 'Asia/Irkutsk', 'Иркутск'),
    'владивосток': (43.1155, 131.8855, 'Asia/Vladivostok', 'Владивосток'),
    'хабаровск': (48.4827, 135.0838, 'Asia/Vladivostok', 'Хабаровск'),
    'минск': (53.9006, 27.5590, 'Europe/Minsk', 'Минск'),
    'киев': (50.4501, 30.5234, 'Europe/Kiev', 'Киев'),
    'алматы': (43.2220, 76.8512, 'Asia/Almaty', 'Алматы'),
    'ташкент': (41.2995, 69.2401, 'Asia/Tashkent', 'Ташкент'),
    'тбилиси': (41.7151, 44.8271, 'Asia/Tbilisi', 'Тбилиси'),
    'ереван': (40.1872, 44.5152, 'Asia/Yerevan', 'Ереван'),
    'баку': (40.4093, 49.8671, 'Asia/Baku', 'Баку'),
    'бирск': (55.4159, 55.5364, 'Asia/Yekaterinburg', 'Бирск'),
}

# Сопоставление страны/региона Nominatim → IANA-зона (упрощённо)
_COUNTRY_TZ = {
    'ru': 'Europe/Moscow', 'by': 'Europe/Minsk', 'ua': 'Europe/Kiev',
    'kz': 'Asia/Almaty', 'uz': 'Asia/Tashkent', 'ge': 'Asia/Tbilisi',
    'am': 'Asia/Yerevan', 'az': 'Asia/Baku', 'de': 'Europe/Berlin',
    'fr': 'Europe/Paris', 'us': 'America/New_York', 'gb': 'Europe/London',
    'il': 'Asia/Jerusalem', 'tr': 'Europe/Istanbul', 'ae': 'Asia/Dubai',
    'th': 'Asia/Bangkok', 'cn': 'Asia/Shanghai', 'jp': 'Asia/Tokyo',
}


def geocode_city(city: str):
    """Город → (lat, lon, IANA tz, нормализованное имя).
    Сначала локальный справочник, потом Nominatim (OSM).
    При неудаче имя = None (молчаливый фолбэк на Москву запрещён)."""
    c = (city or '').strip().lower().replace('ё', 'е')
    if c in CITY_CACHE:
        return CITY_CACHE[c]
    try:
        resp = requests.get(
            'https://nominatim.openstreetmap.org/search',
            params={'q': city, 'format': 'json', 'limit': 1, 'accept-language': 'ru'},
            headers={'User-Agent': 'goroskop-bot/1.0 (pigmus.online)'},
            timeout=15,
        )
        arr = resp.json()
        if arr:
            lat = float(arr[0]['lat'])
            lon = float(arr[0]['lon'])
            name = arr[0].get('display_name', city).split(',')[0].strip()
            cc = (arr[0].get('address', {}).get('country_code') or 'ru').lower()
            import time as _t
            try:
                from timezonefinder import TimezoneFinder
                tz = TimezoneFinder().timezone_at(lat=lat, lng=lon) or _COUNTRY_TZ.get(cc, 'Europe/Moscow')
            except Exception:
                tz = _COUNTRY_TZ.get(cc, 'Europe/Moscow')
            _t.sleep(1)  # вежливость к Nominatim (1 запрос/сек)
            return lat, lon, tz, name
    except Exception as e:
        log.warning(f"geocode failed for {city}: {e}")
    return None, None, None, None


def gmt_to_tz(offset: int) -> str:
    """GMT+3 → Etc/GMT-3 (у зон Etc/GMT знак инвертирован)."""
    if offset == 0:
        return 'Etc/GMT'
    sign = '+' if offset < 0 else '-'
    return f"Etc/GMT{sign}{abs(offset)}"


def parse_gmt_text(text: str):
    """'+9' / 'GMT+9' / 'гмт -5' → 9 / -5. None, если не разобрали."""
    m = re.search(r'([+-]?\d{1,2})', (text or '').replace(',', '.'))
    if not m:
        return None
    try:
        return int(m.group(1))
    except ValueError:
        return None


# --- Состояния и клавиатуры ------------------------------------------------
class Flow(StatesGroup):
    kind = State()          # выбор типа прогноза
    birthdate = State()
    time_known = State()
    time_input = State()
    city = State()
    gmt_choice = State()
    gmt_input = State()
    sky_kind = State()


MENU_CALLBACKS = {
    "f_today": ("today", "🌅 На сегодня"),
    "f_tomorrow": ("tomorrow", "🌇 На завтра"),
    "f_week": ("week", "📅 На неделю"),
    "f_month": ("month", "🗓 На месяц"),
}

KIND_CALLBACKS = {
    "kind_obshiy": "общий",
    "kind_love": "любовный",
    "kind_business": "деловой",
    "kind_health": "здоровье",
}


def get_main_menu_kb():
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(
        types.InlineKeyboardButton("🌅 На сегодня", callback_data="f_today"),
        types.InlineKeyboardButton("🌇 На завтра", callback_data="f_tomorrow"),
    )
    kb.add(
        types.InlineKeyboardButton("📅 На неделю", callback_data="f_week"),
        types.InlineKeyboardButton("🗓 На месяц", callback_data="f_month"),
    )
    kb.add(
        types.InlineKeyboardButton("🔮 Натальная карта", callback_data="natal"),
        types.InlineKeyboardButton("🌠 Небо сегодня", callback_data="sky"),
    )
    kb.add(
        types.InlineKeyboardButton("💞 Совместимость", callback_data="compat"),
        types.InlineKeyboardButton("📜 История", callback_data="history"),
    )
    return kb


def get_kind_kb():
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(
        types.InlineKeyboardButton("Общий", callback_data="kind_obshiy"),
        types.InlineKeyboardButton("Любовный", callback_data="kind_love"),
    )
    kb.add(
        types.InlineKeyboardButton("Деловой", callback_data="kind_business"),
        types.InlineKeyboardButton("Здоровье", callback_data="kind_health"),
    )
    return kb


def get_time_kb():
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(
        types.InlineKeyboardButton("Знаю", callback_data="time_yes"),
        types.InlineKeyboardButton("Не знаю", callback_data="time_no"),
    )
    return kb


def get_sky_kb():
    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(types.InlineKeyboardButton("Общий расчёт", callback_data="sky_general"))
    kb.add(types.InlineKeyboardButton("С учётом даты и места рождения", callback_data="sky_personal"))
    return kb


def get_gmt_kb():
    kb = types.InlineKeyboardMarkup(row_width=3)
    for off in GMT_OFFSETS:
        kb.insert(types.InlineKeyboardButton(f"GMT+{off}", callback_data=f"gmt_{off}"))
    kb.insert(types.InlineKeyboardButton("Другой", callback_data="gmt_other"))
    return kb


def get_menu_button_kb():
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("🏠 В меню", callback_data="menu"))
    return kb


# --- Данные пользователя (для PDF из истории и последнего расчёта) ---------
PDF_CACHE: dict = {}   # f"{chat_id}" или f"{chat_id}:h{id}" → {'svg','text','title'}


def user_key_for(chat_id) -> str:
    return f"tg:{chat_id}"


def person_payload(p: dict, user_key: str = "") -> dict:
    return {
        'year': p['year'], 'month': p['month'], 'day': p['day'],
        'hour': p.get('hour'), 'minute': p.get('minute'),
        'timezone': p.get('timezone', 'Europe/Moscow'),
        'latitude': p.get('latitude', 55.7558),
        'longitude': p.get('longitude', 37.6176),
        'user_key': user_key,
    }


def extract_svg_text(svg) -> str:
    """API отдаёт SVG строкой; поддерживаем и base64."""
    if not svg:
        return ""
    if isinstance(svg, str):
        if '<svg' in svg[:300]:
            return svg
        try:
            import base64
            return base64.b64decode(svg).decode('utf-8', 'ignore')
        except Exception:
            return svg
    return str(svg)


# --- PDF (SVG → PNG → PDF + текст) -----------------------------------------
_PDF_FONTS: dict = {}


def _pdf_fonts() -> dict:
    if _PDF_FONTS:
        return _PDF_FONTS
    base = '/usr/share/fonts/truetype/dejavu'
    regular = os.path.join(base, 'DejaVuSans.ttf')
    bold = os.path.join(base, 'DejaVuSans-Bold.ttf')
    try:
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        if os.path.exists(regular):
            pdfmetrics.registerFont(TTFont('Body', regular))
            _PDF_FONTS['regular'] = 'Body'
            if os.path.exists(bold):
                pdfmetrics.registerFont(TTFont('Body-Bold', bold))
                _PDF_FONTS['bold'] = 'Body-Bold'
            else:
                _PDF_FONTS['bold'] = 'Body'
    except Exception as e:
        log.warning(f"PDF fonts: {e}")
    _PDF_FONTS.setdefault('regular', 'Helvetica')
    _PDF_FONTS.setdefault('bold', 'Helvetica-Bold')
    return _PDF_FONTS


def build_pdf(svg_text: str, text: str, title: str = "Натальная карта") -> bytes:
    """PDF: тёмный фон, картинка SVG→PNG сверху, текст ниже, A4 постранично."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfgen import canvas as pdfcanvas

    fonts = _pdf_fonts()
    width, height = A4
    margin = 40
    buf = io.BytesIO()
    c = pdfcanvas.Canvas(buf, pagesize=A4)

    def paint_bg():
        c.setFillColorRGB(0.059, 0.078, 0.071)  # #0f1412
        c.rect(0, 0, width, height, stroke=0, fill=1)

    def paint_header():
        c.setFillColorRGB(0.831, 0.686, 0.216)  # #d4af37
        c.setFont(fonts['bold'], 15)
        c.drawCentredString(width / 2, height - margin - 4, title)
        c.setStrokeColorRGB(0.831, 0.686, 0.216)
        c.setLineWidth(0.6)
        c.line(margin, height - margin - 12, width - margin, height - margin - 12)

    paint_bg()
    paint_header()
    y = height - margin - 30

    # Картинка карты
    png = None
    if svg_text:
        try:
            import cairosvg
            png = cairosvg.svg2png(
                bytestring=svg_text.encode('utf-8'),
                output_width=1120,
                background_color='#0f1412',
            )
        except Exception as e:
            log.error(f"svg2png failed: {e}")
    if png:
        img = ImageReader(io.BytesIO(png))
        iw, ih = img.getSize()
        max_w = width - 2 * margin
        max_h = height * 0.48
        scale = min(max_w / iw, max_h / ih)
        dw, dh = iw * scale, ih * scale
        c.drawImage(img, (width - dw) / 2, y - dh, dw, dh, mask=None)
        y -= dh + 22

    # Текст
    size, leading = 9.5, 13.2
    c.setFont(fonts['regular'], size)
    c.setFillColorRGB(0.909, 0.894, 0.847)  # #e8e4d8
    max_w = width - 2 * margin
    for raw_line in (text or '').split('\n'):
        words = raw_line.split(' ')
        line = ''
        chunks = []
        for word in words:
            probe = f"{line} {word}".strip()
            if pdfmetrics.stringWidth(probe, fonts['regular'], size) <= max_w:
                line = probe
            else:
                if line:
                    chunks.append(line)
                # длинное слово рубим по символам
                while pdfmetrics.stringWidth(word, fonts['regular'], size) > max_w:
                    cut = len(word)
                    while cut > 1 and pdfmetrics.stringWidth(word[:cut], fonts['regular'], size) > max_w:
                        cut -= 1
                    chunks.append(word[:cut])
                    word = word[cut:]
                line = word
        chunks.append(line)
        for chunk in chunks:
            if y < margin + leading:
                c.showPage()
                paint_bg()
                c.setFont(fonts['regular'], size)
                c.setFillColorRGB(0.909, 0.894, 0.847)
                y = height - margin
            c.drawString(margin, y, chunk)
            y -= leading

    c.showPage()
    c.save()
    return buf.getvalue()


# --- Команды (регистрируются первыми, работают в любом состоянии) ----------
async def set_commands():
    from aiogram.types import BotCommand
    await bot.set_my_commands([
        BotCommand("start", "Приветствие и меню"),
        BotCommand("history", "История запросов за 7 дней"),
        BotCommand("help", "Справка"),
        BotCommand("donate", "Поддержать проект"),
    ])


@dp.message_handler(commands=['start'], state='*')
async def cmd_start(message: types.Message, state: FSMContext):
    await state.finish()
    await message.answer(START_TEXT, reply_markup=get_main_menu_kb(), parse_mode='HTML')


@dp.message_handler(commands=['help'], state='*')
async def cmd_help(message: types.Message, state: FSMContext):
    await state.finish()
    await message.answer(HELP_TEXT, parse_mode='HTML')


@dp.message_handler(commands=['donate'], state='*')
async def cmd_donate(message: types.Message, state: FSMContext):
    await message.answer(DONATE_TEXT, parse_mode='HTML')


@dp.message_handler(commands=['history'], state='*')
async def cmd_history(message: types.Message, state: FSMContext):
    await state.finish()
    await send_history_page(message.chat.id, 0)


# --- Меню (callbacks) ------------------------------------------------------
@dp.callback_query_handler(lambda c: c.data == 'menu', state='*')
async def cb_menu(callback: types.CallbackQuery, state: FSMContext):
    await state.finish()
    await ack(callback)
    await bot.send_message(callback.from_user.id, START_TEXT,
                           reply_markup=get_main_menu_kb(), parse_mode='HTML')


@dp.callback_query_handler(lambda c: c.data in MENU_CALLBACKS, state='*')
async def cb_forecast_period(callback: types.CallbackQuery, state: FSMContext):
    await ack(callback)
    period, label = MENU_CALLBACKS[callback.data]
    await state.finish()
    await state.update_data(flow='forecast', period=period, person_no=1, p1={}, p2={})
    await bot.send_message(
        callback.from_user.id,
        f"<b>Гороскоп {label}</b>\n\nВыберите тип прогноза:",
        reply_markup=get_kind_kb(), parse_mode='HTML',
    )
    await state.set_state(Flow.kind)


@dp.callback_query_handler(lambda c: c.data in KIND_CALLBACKS, state=Flow.kind)
async def cb_kind(callback: types.CallbackQuery, state: FSMContext):
    await ack(callback)
    kind = KIND_CALLBACKS[callback.data]
    await state.update_data(kind=kind)
    await bot.send_message(callback.from_user.id,
                           f"Тип: <b>{kind}</b>.\n\n📅 Укажите дату рождения в формате ДД.ММ.ГГГГ "
                           f"(например, 05.06.1980):", parse_mode='HTML')
    await state.set_state(Flow.birthdate)


@dp.callback_query_handler(lambda c: c.data == 'natal', state='*')
async def cb_natal(callback: types.CallbackQuery, state: FSMContext):
    await ack(callback)
    await state.finish()
    await state.update_data(flow='natal', period='', person_no=1, p1={}, p2={})
    await bot.send_message(callback.from_user.id,
                           "🔮 <b>Натальная карта</b>\n\n📅 Укажите дату рождения в формате "
                           "ДД.ММ.ГГГГ (например, 05.06.1980):", parse_mode='HTML')
    await state.set_state(Flow.birthdate)


@dp.callback_query_handler(lambda c: c.data == 'sky', state='*')
async def cb_sky(callback: types.CallbackQuery, state: FSMContext):
    await ack(callback)
    await state.finish()
    await state.update_data(flow='sky', person_no=1, p1={}, p2={})
    await bot.send_message(callback.from_user.id,
                           "🌠 <b>Небо сегодня</b>\n\nВыберите вариант расчёта:",
                           reply_markup=get_sky_kb(), parse_mode='HTML')
    await state.set_state(Flow.sky_kind)


@dp.callback_query_handler(lambda c: c.data == 'sky_general', state=Flow.sky_kind)
async def cb_sky_general(callback: types.CallbackQuery, state: FSMContext):
    await ack(callback)
    await state.finish()
    spawn(run_sky_general(callback.from_user.id))


@dp.callback_query_handler(lambda c: c.data == 'sky_personal', state=Flow.sky_kind)
async def cb_sky_personal(callback: types.CallbackQuery, state: FSMContext):
    await ack(callback)
    await state.update_data(flow='sky', person_no=1, p1={}, p2={})
    await bot.send_message(callback.from_user.id,
                           "📅 Укажите дату рождения в формате ДД.ММ.ГГГГ (например, 05.06.1980):")
    await state.set_state(Flow.birthdate)


@dp.callback_query_handler(lambda c: c.data == 'compat', state='*')
async def cb_compat(callback: types.CallbackQuery, state: FSMContext):
    await ack(callback)
    await state.finish()
    await state.update_data(flow='compat', period='', person_no=1, p1={}, p2={})
    await bot.send_message(callback.from_user.id,
                           "💞 <b>Совместимость</b>\n\nДанные первого человека (Вы).\n\n"
                           "📅 Укажите дату рождения в формате ДД.ММ.ГГГГ:", parse_mode='HTML')
    await state.set_state(Flow.birthdate)


@dp.callback_query_handler(lambda c: c.data == 'history', state='*')
async def cb_history(callback: types.CallbackQuery, state: FSMContext):
    await ack(callback)
    await state.finish()
    await send_history_page(callback.from_user.id, 0)


# --- Ввод данных -----------------------------------------------------------
@dp.message_handler(state=Flow.birthdate)
async def input_birthdate(message: types.Message, state: FSMContext):
    text = (message.text or '').strip()
    m = re.match(r'^(\d{1,2})[.\-/](\d{1,2})[.\-/](\d{4})$', text)
    if not m:
        await message.answer("Неверный формат даты. Введите дату как ДД.ММ.ГГГГ, например 05.06.1980.")
        return
    day, month, year = map(int, m.groups())
    if not (1 <= day <= 31 and 1 <= month <= 12 and 1900 <= year <= 2100):
        await message.answer("Проверьте дату: день 1–31, месяц 1–12, год 1900–2100.")
        return
    try:
        from datetime import date
        date(year, month, day)
    except ValueError:
        await message.answer("Такой даты не существует. Введите дату ещё раз.")
        return

    data = await state.get_data()
    person_no = data.get('person_no', 1)
    person = {'year': year, 'month': month, 'day': day, 'hour': None, 'minute': None}
    key = 'p1' if person_no == 1 else 'p2'
    await state.update_data(**{key: person})
    await message.answer(
        f"Дата: {day:02d}.{month:02d}.{year}.\n\nЗнаете ли Вы время рождения?",
        reply_markup=get_time_kb(),
    )
    await state.set_state(Flow.time_known)


@dp.callback_query_handler(lambda c: c.data in ('time_yes', 'time_no'), state=Flow.time_known)
async def cb_time_known(callback: types.CallbackQuery, state: FSMContext):
    await ack(callback)
    data = await state.get_data()
    person_no = data.get('person_no', 1)
    key = 'p1' if person_no == 1 else 'p2'
    if callback.data == 'time_yes':
        await bot.send_message(callback.from_user.id,
                               "Введите время рождения в формате ЧЧ.ММ (например, 09.30):")
        await state.set_state(Flow.time_input)
        return
    person = dict(data.get(key) or {})
    person['hour'] = None
    person['minute'] = None
    await state.update_data(**{key: person})
    await ask_city(callback.from_user.id, state)


@dp.message_handler(state=Flow.time_input)
async def input_time(message: types.Message, state: FSMContext):
    text = (message.text or '').strip()
    m = re.match(r'^(\d{1,2})[:.\s](\d{2})$', text)
    if not m:
        await message.answer("Неверный формат времени. Введите как ЧЧ.ММ, например 09.30.")
        return
    hour, minute = map(int, m.groups())
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        await message.answer("Проверьте время: часы 0–23, минуты 0–59.")
        return
    data = await state.get_data()
    person_no = data.get('person_no', 1)
    key = 'p1' if person_no == 1 else 'p2'
    person = dict(data.get(key) or {})
    person['hour'] = hour
    person['minute'] = minute
    await state.update_data(**{key: person})
    await ask_city(message.chat.id, state)


async def ask_city(chat_id, state: FSMContext):
    data = await state.get_data()
    person_no = data.get('person_no', 1)
    prefix = "место рождения" if person_no == 1 else "место рождения партнёра"
    await bot.send_message(chat_id, f"🏙 Укажите {prefix} (название города):")
    await state.set_state(Flow.city)


@dp.message_handler(state=Flow.city)
async def input_city(message: types.Message, state: FSMContext):
    city = (message.text or '').strip()
    if not city:
        await message.answer("Напишите название города текстом.")
        return
    lat, lon, tz, resolved = await asyncio.to_thread(geocode_city, city)
    if resolved is None:
        await message.answer(UNKNOWN_CITY_TEXT, reply_markup=get_gmt_kb())
        await state.set_state(Flow.gmt_choice)
        return
    data = await state.get_data()
    person_no = data.get('person_no', 1)
    key = 'p1' if person_no == 1 else 'p2'
    person = dict(data.get(key) or {})
    person.update({'city': city, 'latitude': lat, 'longitude': lon, 'timezone': tz})
    await state.update_data(**{key: person})
    await after_person_ready(message.chat.id, state, resolved)


@dp.callback_query_handler(lambda c: c.data.startswith('gmt_'), state=Flow.gmt_choice)
async def cb_gmt_choice(callback: types.CallbackQuery, state: FSMContext):
    await ack(callback)
    if callback.data == 'gmt_other':
        await bot.send_message(
            callback.from_user.id,
            "Введите часовой пояс места рождения числом, например +3 или -5:",
        )
        await state.set_state(Flow.gmt_input)
        return
    try:
        offset = int(callback.data.split('_', 1)[1])
    except (IndexError, ValueError):
        await bot.send_message(callback.from_user.id, "Не понял часовой пояс, попробуйте ещё раз.")
        return
    await apply_gmt(callback.from_user.id, state, offset)


@dp.message_handler(state=Flow.gmt_input)
async def input_gmt(message: types.Message, state: FSMContext):
    offset = parse_gmt_text(message.text)
    if offset is None or not (-12 <= offset <= 14):
        await message.answer("Не понял. Введите целое число часов, например +3 или -5.")
        return
    await apply_gmt(message.chat.id, state, offset)


async def apply_gmt(chat_id, state: FSMContext, offset: int):
    data = await state.get_data()
    person_no = data.get('person_no', 1)
    key = 'p1' if person_no == 1 else 'p2'
    person = dict(data.get(key) or {})
    person.update({
        'timezone': gmt_to_tz(offset),
        'latitude': person.get('latitude') or 55.7558,
        'longitude': person.get('longitude') or 37.6176,
    })
    await state.update_data(**{key: person})
    await bot.send_message(chat_id, f"Часовой пояс: GMT{'+' if offset >= 0 else ''}{offset}.")
    await after_person_ready(chat_id, state, f"GMT{'+' if offset >= 0 else ''}{offset}")


async def after_person_ready(chat_id, state: FSMContext, place_label: str):
    """Данные человека собраны: либо спрашиваем партнёра, либо считаем."""
    data = await state.get_data()
    flow = data.get('flow')
    person_no = data.get('person_no', 1)
    if flow == 'compat' and person_no == 1:
        await state.update_data(person_no=2)
        await bot.send_message(
            chat_id,
            "Данные первого человека сохранены.\n\nТеперь данные партнёра.\n\n"
            "📅 Укажите дату рождения в формате ДД.ММ.ГГГГ:",
        )
        await state.set_state(Flow.birthdate)
        return

    # Считаем
    key = user_key_for(chat_id)
    p1 = dict(data.get('p1') or {})
    p2 = dict(data.get('p2') or {})
    await state.finish()
    if flow == 'forecast':
        spawn(run_forecast(chat_id, person_payload(p1, key), data.get('period', 'today'),
                           data.get('kind', 'общий')))
    elif flow == 'natal':
        spawn(run_natal(chat_id, person_payload(p1, key)))
    elif flow == 'sky':
        spawn(run_sky_personal(chat_id, person_payload(p1, key)))
    elif flow == 'compat':
        spawn(run_compat(chat_id, person_payload(p1, key), person_payload(p2, key)))


# --- Расчёты ---------------------------------------------------------------
WORKING_TEXT = "Обращаюсь к звёздам – это может занять некоторое время…"
FAIL_TEXT = "😔 Не удалось получить расчёт. Попробуйте позже."


async def run_forecast(chat_id, payload: dict, period: str, kind: str):
    await bot.send_message(chat_id, "🔮 " + WORKING_TEXT)
    body = {'birth_data': dict(payload), 'period': period, 'kind': kind,
            'user_key': payload.get('user_key', '')}
    result = await api_post_async("/forecast", body)
    if not result:
        await bot.send_message(chat_id, FAIL_TEXT, reply_markup=get_menu_button_kb())
        return
    log.info(f"forecast ok: chat={chat_id} period={period} kind={kind}")
    await asyncio.to_thread(send_long, chat_id,
                            result.get('description', FAIL_TEXT),
                            reply_markup=get_menu_button_kb().as_json())


async def run_natal(chat_id, payload: dict):
    await bot.send_message(chat_id, "🔮 " + WORKING_TEXT)
    result = await api_post_async("/natal", payload)
    if not result:
        await bot.send_message(chat_id, FAIL_TEXT, reply_markup=get_menu_button_kb())
        return
    text = result.get('description') or FAIL_TEXT
    svg_text = extract_svg_text(result.get('svg'))
    log.info(f"natal ok: chat={chat_id} svg={len(svg_text)} симв")
    PDF_CACHE[str(chat_id)] = {'svg': svg_text, 'text': text, 'title': 'Натальная карта'}
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("📄 Сохранить в PDF", callback_data="pdf_last"))
    kb.add(types.InlineKeyboardButton("🏠 В меню", callback_data="menu"))
    await asyncio.to_thread(send_long, chat_id, text)
    if svg_text:
        await send_svg_document(chat_id, svg_text, "Ваша натальная карта", kb)
    else:
        await bot.send_message(chat_id, "Карта недоступна.", reply_markup=kb)


async def send_svg_document(chat_id, svg_text: str, caption: str, kb=None):
    """SVG сохраняем во временный файл и отправляем документом."""
    path = None
    try:
        with tempfile.NamedTemporaryFile('w', suffix='.svg', delete=False,
                                         encoding='utf-8') as f:
            f.write(svg_text)
            path = f.name
        with open(path, 'rb') as f:
            await bot.send_document(chat_id, types.InputFile(f, filename="natal-chart.svg"),
                                    caption=caption, reply_markup=kb)
    except Exception as e:
        log.error(f"send_svg_document failed: {e}")
        try:
            await bot.send_message(chat_id, "Не удалось отправить карту.",
                                   reply_markup=kb)
        except Exception:
            pass
    finally:
        if path and os.path.exists(path):
            try:
                os.unlink(path)
            except OSError:
                pass


async def run_sky_general(chat_id):
    await bot.send_message(chat_id, "🌠 " + WORKING_TEXT)
    result = await api_post_async("/sky_today", {'user_key': user_key_for(chat_id)})
    if not result:
        await bot.send_message(chat_id, FAIL_TEXT, reply_markup=get_menu_button_kb())
        return
    await asyncio.to_thread(send_long, chat_id,
                            result.get('description', FAIL_TEXT),
                            reply_markup=get_menu_button_kb().as_json())


async def run_sky_personal(chat_id, payload: dict):
    await bot.send_message(chat_id, "🌠 " + WORKING_TEXT + " (с учётом Вашей карты)")
    body = {'user_key': user_key_for(chat_id), 'birth_data': payload}
    result = await api_post_async("/sky_today", body)
    if not result:
        await bot.send_message(chat_id, FAIL_TEXT, reply_markup=get_menu_button_kb())
        return
    await asyncio.to_thread(send_long, chat_id,
                            result.get('description', FAIL_TEXT),
                            reply_markup=get_menu_button_kb().as_json())


async def run_compat(chat_id, p1: dict, p2: dict):
    await bot.send_message(chat_id, "💞 " + WORKING_TEXT)
    result = await api_post_async("/compatibility", {'person1': p1, 'person2': p2})
    if not result:
        await bot.send_message(chat_id, FAIL_TEXT, reply_markup=get_menu_button_kb())
        return
    await asyncio.to_thread(send_long, chat_id,
                            result.get('description', FAIL_TEXT),
                            reply_markup=get_menu_button_kb().as_json())


# --- История ---------------------------------------------------------------
PAGE_SIZE = 5


async def fetch_history(chat_id):
    return await api_get_async("/history", {"user_key": user_key_for(chat_id), "days": 7})


def _fmt_time(ts) -> str:
    try:
        from datetime import datetime
        return datetime.fromtimestamp(float(ts)).strftime("%d.%m %H:%M")
    except Exception:
        return "–"


def history_page_markup(items: list, page: int):
    kb = types.InlineKeyboardMarkup(row_width=1)
    start = page * PAGE_SIZE
    for it in items[start:start + PAGE_SIZE]:
        label = it.get('title') or it.get('mode') or 'Запрос'
        kind = it.get('kind') or ''
        if kind and kind not in label:
            label = f"{label} · {kind}"
        if len(label) > 38:
            label = label[:38] + "…"
        kb.add(types.InlineKeyboardButton(
            f"{_fmt_time(it.get('created_at'))} · {label}",
            callback_data=f"h_item_{it['id']}",
        ))
    pages = max(1, (len(items) + PAGE_SIZE - 1) // PAGE_SIZE)
    nav = []
    if page > 0:
        nav.append(types.InlineKeyboardButton("← Назад", callback_data=f"h_page_{page - 1}"))
    nav.append(types.InlineKeyboardButton(f"• {page + 1}/{pages}", callback_data="h_none"))
    if page < pages - 1:
        nav.append(types.InlineKeyboardButton("Вперёд →", callback_data=f"h_page_{page + 1}"))
    kb.row(*nav)
    return kb


def _find_page(item_id: int, items: list) -> int:
    for i, it in enumerate(items):
        if it.get('id') == item_id:
            return i // PAGE_SIZE
    return 0


HISTORY_HEADER = "📜 <b>История запросов за 7 дней</b>\nВыберите запрос:"


async def send_history_page(chat_id, page: int, edit_message=None):
    data = await fetch_history(chat_id)
    if not data:
        text = "😔 Не удалось загрузить историю. Попробуйте позже."
        if edit_message is not None:
            await edit_message.edit_text(text)
        else:
            await bot.send_message(chat_id, text)
        return
    items = data.get('items', [])
    if not items:
        text = "История за последние 7 дней пуста."
        if edit_message is not None:
            await edit_message.edit_text(text)
        else:
            await bot.send_message(chat_id, text)
        return
    markup = history_page_markup(items, page)
    if edit_message is not None:
        try:
            await edit_message.edit_text(HISTORY_HEADER, reply_markup=markup, parse_mode='HTML')
            return
        except Exception as e:
            log.warning(f"history edit_text failed: {e}")
    await bot.send_message(chat_id, HISTORY_HEADER, reply_markup=markup, parse_mode='HTML')


@dp.callback_query_handler(lambda c: c.data.startswith('h_page_'), state='*')
async def cb_history_page(callback: types.CallbackQuery, state: FSMContext):
    await ack(callback)
    try:
        page = int(callback.data.split('_')[2])
    except (IndexError, ValueError):
        page = 0
    await send_history_page(callback.from_user.id, page, edit_message=callback.message)


@dp.callback_query_handler(lambda c: c.data == 'h_none', state='*')
async def cb_history_none(callback: types.CallbackQuery):
    await ack(callback)


@dp.callback_query_handler(lambda c: c.data.startswith('h_item_'), state='*')
async def cb_history_item(callback: types.CallbackQuery, state: FSMContext):
    await ack(callback)
    try:
        item_id = int(callback.data.split('_')[2])
    except (IndexError, ValueError):
        return
    data = await fetch_history(callback.from_user.id)
    items = (data or {}).get('items', [])
    item = next((x for x in items if x.get('id') == item_id), None)
    if not item:
        await bot.send_message(callback.from_user.id, "Запись не найдена.")
        return
    page = _find_page(item_id, items)
    text = item.get('result_text') or "Пустой результат."
    header = (f"🕐 <b>{_fmt_time(item.get('created_at'))}</b> · "
              f"{html.escape(item.get('title') or item.get('mode') or '')}")
    if item.get('kind'):
        header += f" · {html.escape(item['kind'])}"
    back_kb = types.InlineKeyboardMarkup()
    back_kb.row(types.InlineKeyboardButton("← К списку", callback_data=f"h_page_{page}"))

    svg_text = extract_svg_text(item.get('svg'))
    if svg_text and item.get('mode') == 'natal':
        PDF_CACHE[f"{callback.from_user.id}:h{item_id}"] = {
            'svg': svg_text, 'text': text, 'title': 'Натальная карта',
        }
        kb = types.InlineKeyboardMarkup(row_width=1)
        kb.add(types.InlineKeyboardButton("📄 Сохранить в PDF",
                                          callback_data=f"pdf_h{item_id}"))
        kb.add(types.InlineKeyboardButton("← К списку", callback_data=f"h_page_{page}"))
        try:
            await callback.message.edit_text(header, reply_markup=back_kb, parse_mode='HTML')
        except Exception:
            pass
        await send_svg_document(callback.from_user.id, svg_text,
                               "Ваша натальная карта", kb)
        return

    if len(text) > 3300:
        text = text[:3300] + "…"
    try:
        await callback.message.edit_text(f"{header}\n\n{html.escape(text)}",
                                         reply_markup=back_kb, parse_mode='HTML')
    except Exception as e:
        log.warning(f"history item edit failed: {e}")
        await asyncio.to_thread(send_long, callback.from_user.id,
                                f"{item.get('title') or ''}\n\n{text}",
                                reply_markup=back_kb.as_json())


# --- PDF по кнопке ---------------------------------------------------------
@dp.callback_query_handler(lambda c: c.data == 'pdf_last' or c.data.startswith('pdf_h'), state='*')
async def cb_pdf(callback: types.CallbackQuery):
    key = str(callback.from_user.id)
    if callback.data != 'pdf_last':
        key = f"{callback.from_user.id}:{callback.data[4:]}"
    cached = PDF_CACHE.get(key)
    if not cached:
        await ack(callback,
                                        "Данные устарели – откройте карту заново.",
                                        show_alert=True)
        return
    await ack(callback, "Готовлю PDF…")
    await bot.send_message(callback.from_user.id, "📄 Собираю PDF…")
    try:
        pdf_bytes = await asyncio.to_thread(build_pdf, cached.get('svg', ''),
                                            cached.get('text', ''), cached.get('title', 'Натальная карта'))
        await bot.send_document(
            callback.from_user.id,
            types.InputFile(io.BytesIO(pdf_bytes), filename="natal-chart.pdf"),
            caption="Натальная карта – PDF",
        )
    except Exception as e:
        log.exception(f"PDF generation failed: {e}")
        await bot.send_message(callback.from_user.id, "😔 Не удалось собрать PDF. Попробуйте позже.")


# --- Прочие сообщения ------------------------------------------------------
@dp.message_handler(state='*')
async def fallback(message: types.Message, state: FSMContext):
    await message.answer("Не понял запрос. Выберите пункт меню или начните заново: /start",
                         reply_markup=get_main_menu_kb())


# --- Webhook ---------------------------------------------------------------
async def on_startup(dp):
    await set_commands()
    await bot.set_webhook(WEBHOOK_URL)
    log.info(f"Webhook set for path {WEBHOOK_PATH[:8]}… (masked)")


async def on_shutdown(dp):
    await bot.delete_webhook()
    log.info("Webhook deleted")


if __name__ == '__main__':
    start_webhook(
        dispatcher=dp,
        webhook_path=WEBHOOK_PATH,
        on_startup=on_startup,
        on_shutdown=on_shutdown,
        skip_updates=True,
        host="0.0.0.0",
        port=8080,
    )
