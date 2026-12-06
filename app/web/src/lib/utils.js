// Вспомогательные функции: ключ пользователя, часовой пояс, маски ввода,
// распознавание города (офлайн-справочник + Nominatim).

import { CITY_CACHE, TZ_BY_CC } from './cities';

function getUserKey() {
  let k = localStorage.getItem('goroskop_user_key');
  if (!k) {
    k = 'web:' + (crypto.randomUUID ? crypto.randomUUID() : Date.now() + '-' + Math.random().toString(16).slice(2));
    localStorage.setItem('goroskop_user_key', k);
  }
  return k;
}

// GMT-смещение → IANA-пояс (знак в Etc/GMT инвертирован)
function gmtToTz(gmt) {
  if (gmt === '' || gmt === undefined || gmt === null) return null;
  const off = parseInt(gmt);
  if (isNaN(off)) return null;
  return 'Etc/GMT' + (off >= 0 ? '-' : '+') + Math.abs(off);
}

async function resolveCity(city) {
  const c = (city || '').trim().toLowerCase().replace('ё', 'е');
  if (CITY_CACHE[c]) return { lat: CITY_CACHE[c][0], lon: CITY_CACHE[c][1], tz: CITY_CACHE[c][2] };
  const r = await fetch(`https://nominatim.openstreetmap.org/search?format=json&limit=1&q=${encodeURIComponent(city)}`, { headers: { 'Accept-Language': 'ru' } });
  const arr = await r.json();
  if (!arr.length) throw new Error('Не удалось распознать город. Уточните название.');
  const cc = ((arr[0].address && arr[0].address.country_code) || 'ru').toLowerCase();
  return { lat: parseFloat(arr[0].lat), lon: parseFloat(arr[0].lon), tz: TZ_BY_CC[cc] || 'Europe/Moscow' };
}

function emptyPerson() {
  return {
    date: '',
    time: '',
    // exact | approx | part_of_day | unknown
    timeAccuracy: 'exact',
    timeRange: 60,   // разброс в минутах для approx: 30 | 60 | 120
    dayPart: 'morning',
    city: '',
    noCity: false,
    gmt: '3',
    gmtChosen: false,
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


export { getUserKey, gmtToTz, resolveCity, emptyPerson, maskDate, maskTime };
