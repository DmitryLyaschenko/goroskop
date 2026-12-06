// Место рождения: поиск населённого пункта и запасные пути.
//
// Раньше поиск шёл прямо из браузера и брал первый результат, а при неудаче
// молча подставлялись координаты Москвы. Здесь поиск серверный: он знает
// область и страну, отдаёт до пяти вариантов и часовой пояс по координатам.

const API = '/goroskop/api';

/**
 * Ищет населённый пункт. Никогда не бросает «город не найден» вместо ответа:
 * пустой список — это тоже ответ, и решение принимает человек.
 */
export async function searchPlaces(query) {
  const q = (query || '').trim();
  if (q.length < 2) return { results: [], found: 0, need_timezone: false };
  try {
    const r = await fetch(`${API}/geo/search?q=${encodeURIComponent(q)}&limit=5`);
    if (!r.ok) throw new Error('Сервис поиска недоступен');
    return await r.json();
  } catch (e) {
    return { results: [], found: 0, need_timezone: false, error: e.message };
  }
}

/** Список часовых поясов с городом-представителем — для «знаю только пояс». */
export async function loadZones() {
  try {
    const r = await fetch(`${API}/geo/zones`);
    if (!r.ok) return [];
    const d = await r.json();
    return d.zones || [];
  } catch (e) {
    return [];
  }
}

/**
 * Что отправить на сервер про место рождения.
 * Возвращает либо поля запроса, либо текст ошибки для человека.
 */
export function placePayload(person) {
  const mode = person.placeMode || 'city';

  if (mode === 'unknown') {
    return {
      ok: true,
      fields: {
        place_accuracy: 'unknown',
        // Координаты не отправляем вовсе: пусть сервер не додумывает за нас.
        latitude: null,
        longitude: null,
        timezone: person.tzName || 'Europe/Moscow',
        place_city: '',
      },
    };
  }

  if (mode === 'timezone') {
    // Пояс не подставляем: человек должен выбрать его сам, иначе
    // предупреждение «если пояс неверный» превращается в формальность.
    if (!person.tzName) {
      return { ok: false, error: 'Выберите часовой пояс места рождения.' };
    }
    return {
      ok: true,
      fields: {
        place_accuracy: 'timezone',
        latitude: null,
        longitude: null,
        timezone: person.tzName,
        place_city: '',
      },
    };
  }

  const chosen = person.place;
  if (!chosen || chosen.lat == null) {
    return {
      ok: false,
      error: 'Выберите населённый пункт из найденных — от него зависят дома и Асцендент.',
    };
  }
  return {
    ok: true,
    fields: {
      place_accuracy: 'exact',
      latitude: chosen.lat,
      longitude: chosen.lon,
      timezone: chosen.timezone || person.tzName || 'Europe/Moscow',
      place_city: [chosen.name, chosen.region, chosen.country]
        .filter(Boolean).join(', '),
    },
  };
}
