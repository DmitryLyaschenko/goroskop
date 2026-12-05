// Справочник городов, часовых поясов и вариантов гороскопа.
// Данные, а не логика — вынесено из App.js.

// ===== Справочник городов (офлайн) + Nominatim =====
const CITY_CACHE = {
  'москва': [55.7558, 37.6176, 'Europe/Moscow'],
  'санкт-петербург': [59.939, 30.316, 'Europe/Moscow'],
  'спб': [59.939, 30.316, 'Europe/Moscow'],
  'питер': [59.939, 30.316, 'Europe/Moscow'],
  'ленинград': [59.939, 30.316, 'Europe/Moscow'],
  'новосибирск': [55.0084, 82.9357, 'Asia/Novosibirsk'],
  'екатеринбург': [56.8389, 60.6057, 'Asia/Yekaterinburg'],
  'казань': [55.7963, 49.1088, 'Europe/Moscow'],
  'нижний новгород': [56.3269, 44.0059, 'Europe/Moscow'],
  'бирск': [55.4159, 55.5364, 'Asia/Yekaterinburg'],
  'минск': [53.9006, 27.5590, 'Europe/Minsk'],
  'киев': [50.4501, 30.5234, 'Europe/Kiev'],
  'алматы': [43.2220, 76.8512, 'Asia/Almaty'],
  'ташкент': [41.2995, 69.2401, 'Asia/Tashkent'],
  'тбилиси': [41.7151, 44.8271, 'Asia/Tbilisi'],
  'ереван': [40.1872, 44.5152, 'Asia/Yerevan'],
};

const TZ_BY_CC = { ru: 'Europe/Moscow', by: 'Europe/Minsk', ua: 'Europe/Kiev', kz: 'Asia/Almaty', uz: 'Asia/Tashkent', ge: 'Asia/Tbilisi', am: 'Asia/Yerevan', az: 'Asia/Baku' };

// ===== Варианты гороскопа =====
const OPTIONS = [
  { id: 'today',    title: 'Гороскоп на сегодня', desc: 'Что несёт текущий день',       needs: 'period', hasKind: true, group: 'period' },
  { id: 'tomorrow', title: 'Гороскоп на завтра',  desc: 'Что готовит завтрашний день',  needs: 'period', hasKind: true, group: 'period' },
  { id: 'week',     title: 'Гороскоп на неделю',  desc: 'Темы и события недели',        needs: 'period', hasKind: true, group: 'period' },
  { id: 'month',    title: 'Гороскоп на месяц',   desc: 'Ключевые влияния месяца',      needs: 'period', hasKind: true, group: 'period' },
  { id: 'sky',      title: 'Небо сегодня',        desc: 'Общий астрологический фон дня', needs: 'sky', group: 'extra' },
  { id: 'now',      title: 'Сегодня без ИИ',      desc: 'Фон дня по готовым текстам',   needs: 'now', group: 'extra' },
  { id: 'compat',   title: 'Совместимость',       desc: 'Разбор отношений двух людей',  needs: 'two', group: 'extra' },
  { id: 'natal',    title: 'Личная натальная карта', desc: 'Разбор от ИИ по карте',     needs: 'full', group: 'extra' },
  { id: 'reading',  title: 'Полный разбор карты',  desc: 'Четырнадцать сфер без ИИ',   needs: 'full', group: 'extra' },
  { id: 'transit_reading', title: 'Транзиты на сегодня', desc: 'Темы дня к вашей карте, без ИИ', needs: 'full', group: 'extra' },
  { id: 'period_reading', title: 'Неделя и месяц без ИИ', desc: 'Период по транзитам', needs: 'period_reading', hasKind: false, group: 'extra' },
  { id: 'numbers',  title: 'Числа',              desc: 'Нумерология и квадрат Пифагора', needs: 'numbers', group: 'person' },
  { id: 'matrix',   title: 'Матрица судьбы',     desc: '22 аркана и четыре сферы',      needs: 'matrix',  group: 'person' },
  { id: 'biorhythm', title: 'Биоритмы',          desc: 'Силы, настроение и внимание по дням', needs: 'biorhythm', group: 'person' },
];

const KINDS = [
  { id: 'общий',    title: 'Общий' },
  { id: 'любовный', title: 'Любовный' },
  { id: 'деловой',  title: 'Деловой' },
  { id: 'здоровье', title: 'Здоровье' },
];

// Варианты смещения GMT (целые часы) с основным городом
const GMT_CITIES = {
  '-12': 'о. Уэйк', '-11': 'Паго-Паго', '-10': 'Гонолулу', '-9': 'Анкоридж',
  '-8': 'Лос-Анджелес', '-7': 'Денвер', '-6': 'Чикаго', '-5': 'Нью-Йорк',
  '-4': 'Каракас', '-3': 'Сан-Паулу', '-2': 'Фернанду-ди-Норонья', '-1': 'Азорские о-ва',
  '0': 'Лондон', '1': 'Берлин', '2': 'Афины', '3': 'Москва', '4': 'Дубай',
  '5': 'Ташкент', '6': 'Астана', '7': 'Бангкок', '8': 'Пекин', '9': 'Токио',
  '10': 'Сидней', '11': 'Магадан', '12': 'Окленд', '13': 'Апиа', '14': 'Кирибати',
};
const GMT_OPTIONS = [];
for (let v = -12; v <= 14; v++) GMT_OPTIONS.push(v);


const API = '/goroskop/api';

export { CITY_CACHE, TZ_BY_CC, OPTIONS, KINDS, GMT_CITIES, GMT_OPTIONS, API };
