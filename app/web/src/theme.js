/**
 * Дизайн-токены — единственный источник правды для цветов и размеров.
 *
 * В CSS те же значения живут как переменные (см. index.css :root).
 * Здесь они нужны для мест, где цвет задаётся из JS: SVG-схемы,
 * canvas при экспорте PNG, инлайн-стили.
 *
 * Правило: новый цвет добавлять сначала сюда и в :root, потом использовать.
 * Не писать hex прямо в компонентах.
 */

export const COLORS = {
  // Основа
  bg: '#0f1412',
  surface: '#161d19',
  surface2: '#1b231f',
  line: 'rgba(232, 228, 216, 0.09)',

  // Текст
  text: '#e8e4d8',
  textDim: '#9aa39c',
  textMuted: '#6b746e',

  // Акцент (золото)
  accent: '#d4af37',
  accentSoft: '#e3c355',
  accentDim: 'rgba(212, 175, 55, 0.55)',

  // Смысловые
  cream: '#e8dcc0',
  good: '#4caf50',
  bad: '#e05555',
  warn: '#e3c355',
  neutral: '#8a7fb5',
};

/** Цвета аспектов на колесе — по названию аспекта. */
export const ASPECT_COLORS = {
  'соединение': COLORS.accent,
  'трин': COLORS.good,
  'секстиль': COLORS.good,
  'квадрат': COLORS.bad,
  'оппозиция': COLORS.bad,
  'квиконс': COLORS.neutral,
};

/** Шкала «благоприятности» дня: используется в прогнозах. */
export const DAY_SCALE = {
  good: COLORS.good,
  neutral: COLORS.textDim,
  cautious: COLORS.warn,
  hard: COLORS.bad,
};

export const SPACING = { xs: 4, sm: 8, md: 16, lg: 24, xl: 32, xxl: 48 };

export const RADIUS = { sm: 8, md: 14, lg: 20, pill: 999 };

/**
 * Типографика.
 * Читаемость: основной текст не меньше 17px, строка не длиннее 70 символов
 * (при 17px это примерно 620px ширины), межстрочный 1.55.
 */
export const TYPE = {
  body: { size: 17, lineHeight: 1.55, maxLineChars: 70 },
  small: { size: 15, lineHeight: 1.5 },
  h1: { size: 32, lineHeight: 1.2 },
  h2: { size: 24, lineHeight: 1.25 },
  h3: { size: 19, lineHeight: 1.3 },
  /** Минимальный кегль подписи внутри SVG как доля ширины схемы. */
  svgMinFontRatio: 0.019,
};

/** Светлая тема — для экспорта и печати. */
export const LIGHT_COLORS = {
  bg: '#ffffff',
  surface: '#f7f5f0',
  surface2: '#efece4',
  line: 'rgba(0, 0, 0, 0.12)',
  text: '#1a1a1a',
  textDim: '#555555',
  textMuted: '#777777',
  accent: '#8a6d1f',
  accentSoft: '#a8842a',
  accentDim: 'rgba(138, 109, 31, 0.5)',
  cream: '#3a3a3a',
  good: '#2e7d32',
  bad: '#c62828',
  warn: '#b26a00',
  neutral: '#5b4b8a',
};
