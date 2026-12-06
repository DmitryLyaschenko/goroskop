// Вспомогательные функции: ключ пользователя, маски ввода.
//
// Распознавание города отсюда убрано: оно шло прямо из браузера, без страны,
// и любой город мира получал московский часовой пояс. Теперь поиск делает
// сервер (app/core/geocode.py), а здесь остались только чистые функции.

function getUserKey() {
  let k = localStorage.getItem('goroskop_user_key');
  if (!k) {
    k = 'web:' + (crypto.randomUUID ? crypto.randomUUID() : Date.now() + '-' + Math.random().toString(16).slice(2));
    localStorage.setItem('goroskop_user_key', k);
  }
  return k;
}

function emptyPerson() {
  return {
    date: '',
    time: '',
    // exact | approx | part_of_day | unknown
    timeAccuracy: 'exact',
    timeRange: 60,   // разброс в минутах для approx: 30 | 60 | 120
    dayPart: 'morning',
    // Место рождения: три вида ответа.
    // city   — человек ищет населённый пункт (place хранит выбранный вариант);
    // timezone — помнит только часовой пояс;
    // unknown  — не знает совсем (карта без домов и Асцендента).
    city: '',
    placeMode: 'city',
    place: null,
    tzName: 'Europe/Moscow',
    personalize: false,
  };
}

// Маска даты: ДД.ММ.ГГГГ (пользователь вводит только цифры)
function maskDate(raw) {
  const d = (raw || '').replace(/\D/g, '').slice(0, 8);
  if (d.length <= 2) return d;
  if (d.length <= 4) return d.slice(0, 2) + '.' + d.slice(2);
  return d.slice(0, 2) + '.' + d.slice(2, 4) + '.' + d.slice(4);
}

// Маска времени: ЧЧ.ММ
function maskTime(raw) {
  const d = (raw || '').replace(/\D/g, '').slice(0, 4);
  if (d.length <= 2) return d;
  return d.slice(0, 2) + '.' + d.slice(2);
}


export { getUserKey, emptyPerson, maskDate, maskTime };
