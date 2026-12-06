// Адреса разделов и состояние между перезагрузками.
//
// Сайт одностраничный, поэтому всё держим в адресе после решётки:
//   #/              — список вариантов
//   #/history       — история расчётов
//   #/natal         — форма раздела
//   #/natal/result  — результат раздела
// Решётка, а не путь: так работают кнопки «назад/вперёд», F5 не сбрасывает
// страницу, а серверу не нужны новые правила раздачи файлов.

const PERSON_KEY = 'goroskop:person';

/** Разбирает адрес в вид: home | history | form | result. */
function parseRoute(hash) {
  const raw = String(hash || window.location.hash || '').replace(/^#\/?/, '');
  if (!raw) return { view: 'home', section: null };
  const [head, tail] = raw.split('/');
  if (head === 'history') return { view: 'history', section: null };
  if (!head) return { view: 'home', section: null };
  return { view: tail === 'result' ? 'result' : 'form', section: head };
}

/** Собирает адрес из вида. */
function routeHash({ view, section }) {
  if (view === 'history') return '#/history';
  if (!section) return '#/';
  return view === 'result' ? `#/${section}/result` : `#/${section}`;
}

/**
 * Переход. push — новая запись в истории браузера (кнопка «назад» вернёт
 * на прежнее место), replace — замена текущей записи (когда адрес надо
 * поправить, не плодя шагов).
 */
function go(route, { replace = false } = {}) {
  const hash = routeHash(route);
  if (window.location.hash === hash) return;
  if (replace) {
    window.history.replaceState(null, '', hash);
    window.dispatchEvent(new HashChangeEvent('hashchange'));
  } else {
    window.location.hash = hash;
  }
}

// --- Состояние, которое переживает перезагрузку ---

function savePerson(state) {
  try {
    sessionStorage.setItem(PERSON_KEY, JSON.stringify(state));
  } catch (e) { /* приватный режим — просто не запоминаем */ }
}

function loadPerson(fallback) {
  try {
    const raw = sessionStorage.getItem(PERSON_KEY);
    if (!raw) return fallback;
    return { ...fallback, ...JSON.parse(raw) };
  } catch (e) {
    return fallback;
  }
}

function saveResult(section, result) {
  try {
    sessionStorage.setItem(`goroskop:result:${section}`, JSON.stringify(result));
  } catch (e) { /* не влезло — значит, покажем форму */ }
}

function loadResult(section) {
  try {
    const raw = sessionStorage.getItem(`goroskop:result:${section}`);
    return raw ? JSON.parse(raw) : null;
  } catch (e) {
    return null;
  }
}

export { parseRoute, routeHash, go, savePerson, loadPerson, saveResult, loadResult };
