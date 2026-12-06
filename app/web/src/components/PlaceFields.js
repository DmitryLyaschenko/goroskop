import React, { useState, useEffect } from 'react';
import { searchPlaces, loadZones } from '../lib/place';

// Тексты подобраны так, чтобы человек понимал, что именно он теряет.
// Ни один вариант не подставляется молча: пока место не выбрано, расчёт не идёт.

const UNKNOWN_OPTIONS = [
  {
    id: 'timezone',
    title: 'Знаю только часовой пояс',
    sub: [
      'Посчитаем по центру пояса. Планеты в знаках будут верны,',
      'если пояс указан правильно. Дома и Асцендент — приблизительны.',
    ],
  },
  {
    id: 'unknown',
    title: 'Совсем не знаю, где родился(ась)',
    sub: [
      'Карта будет без домов и Асцендента: без места их не определить.',
      'Планеты в знаках верны, но Луна может оказаться в соседнем знаке.',
    ],
  },
];

function placeLabel(p) {
  return [p.name, p.region, p.country].filter(Boolean).join(', ');
}

export default function PlaceFields({ person, onChange }) {
  const set = (name, value) => onChange({ ...person, [name]: value });
  const mode = person.placeMode || 'city';
  const [state, setState] = useState('idle'); // idle | searching | found | empty
  const [candidates, setCandidates] = useState([]);
  const [zones, setZones] = useState([]);
  const [zoneChoice, setZoneChoice] = useState(person.tzName || '');

  useEffect(() => {
    if (mode !== 'unknown' && mode !== 'timezone') return;
    if (zones.length) return;
    let alive = true;
    loadZones().then((z) => { if (alive && z.length) setZones(z); });
    return () => { alive = false; };
  }, [mode, zones.length]);

  async function find() {
    const q = (person.city || '').trim();
    if (q.length < 2) {
      setState('empty');
      setCandidates([]);
      return;
    }
    setState('searching');
    const d = await searchPlaces(q);
    const results = d.results || [];
    setCandidates(results);
    if (results.length === 1) {
      // Один вариант — не двусмысленность: сразу подставляем и показываем.
      choose(results[0]);
      setState('found');
      return;
    }
    setState(results.length ? 'found' : 'empty');
    // Выбор человека сбрасывается: старое место к новому запросу не относится.
    if (person.place) set('place', null);
  }

  function choose(candidate) {
    const tz = candidate.timezone || zoneChoice;
    onChange({
      ...person,
      placeMode: 'city',
      place: { ...candidate, timezone: tz },
      tzName: tz,
    });
  }

  function startUnknown(kind) {
    setState('idle');
    setCandidates([]);
    onChange({ ...person, placeMode: kind, place: null, tzName: zoneChoice || '' });
  }

  const chosen = person.place;

  return (
    <div className="place-block">
      <div className="field-label time-block-label">Место рождения</div>
      <div className="hint-note time-block-note">
        От места зависят дома и Асцендент, а также перевод времени в мировое.
      </div>

      {mode === 'city' && (
        <>
          <div className="city-row">
            <input
              type="text"
              placeholder="Например, Санкт-Петербург"
              value={person.city || ''}
              onChange={(e) => { set('city', e.target.value); setState('idle'); }}
              onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); find(); } }}
            />
            <button type="button" className="btn-lite" onClick={find}>
              {state === 'searching' ? 'Ищу…' : 'Найти'}
            </button>
          </div>

          {chosen && (
            <div className="place-chosen">
              <b>{placeLabel(chosen)}</b>
              {chosen.timezone && <span className="place-chosen-tz"> · {chosen.timezone}</span>}
              <button type="button" className="link-btn"
                onClick={() => { set('place', null); setState('found'); }}>
                изменить
              </button>
            </div>
          )}

          {state === 'empty' && (
            <div className="place-error">
              <div className="place-error-head">Город не найден</div>
              <div className="place-error-text">
                По запросу «{person.city}» ничего не нашлось. Проверьте написание —
                возможно, в названии опечатка. Или укажите, что известно о месте.
              </div>
            </div>
          )}

          {state === 'found' && candidates.length > 1 && (
            <div className="place-candidates">
              <div className="field-label">Найдено несколько мест с таким названием</div>
              <div className="hint-note">
                Уточните, какое из них ваше. От места зависят дома и Асцендент,
                поэтому угадывать здесь нельзя.
              </div>
              {candidates.map((c, i) => (
                <button type="button" key={i} className="place-candidate"
                  onClick={() => choose(c)}>
                  <span className="place-candidate-name">{c.name}</span>
                  <span className="place-candidate-sub">
                    {[c.region, c.country].filter(Boolean).join(', ')}
                    {c.timezone ? ` · ${c.timezone}` : ' · пояс не определён'}
                  </span>
                </button>
              ))}
            </div>
          )}

          {state === 'found' && candidates.length === 1 && chosen && (
            <div className="hint-note">
              Если это не тот населённый пункт — измените название и найдите снова.
            </div>
          )}

          {!chosen && (
            <button type="button" className="link-btn place-unknown-link"
              onClick={() => startUnknown('timezone')}>
              Не помню, где родился(ась)
            </button>
          )}
        </>
      )}

      {mode !== 'city' && (
        <>
          <div className="accuracy-group">
            {UNKNOWN_OPTIONS.map((o) => (
              <label key={o.id}
                className={mode === o.id ? 'accuracy-card selected' : 'accuracy-card'}>
                <input type="radio" checked={mode === o.id}
                  onChange={() => startUnknown(o.id)} />
                <span className="accuracy-text">
                  <span className="accuracy-title">{o.title}</span>
                  {o.sub.map((s, i) => (
                    <span className="accuracy-sub" key={i}>{s}</span>
                  ))}
                </span>
              </label>
            ))}
          </div>

          {mode === 'timezone' && (
            <>
              <div className="field-label" style={{ marginTop: '1rem' }}>
                Часовой пояс места рождения
              </div>
              <select
                value={zoneChoice}
                onChange={(e) => {
                  setZoneChoice(e.target.value);
                  set('tzName', e.target.value);
                }}>
                <option value="">Выберите часовой пояс</option>
                {(zones.length ? zones : [{ tz: 'Europe/Moscow', city: 'Москва', offset: '+3' }])
                  .map((z) => (
                    <option key={z.tz} value={z.tz}>
                      UTC{z.offset} — {z.city}
                    </option>
                  ))}
              </select>
              <div className="hint-note place-warning">
                Если пояс указан неверно, ошибка сдвинет всю карту: не только дома
                и Асцендент, но и положение планет по знакам. Дома и Асцендент
                в этом случае всё равно приблизительны.
              </div>
            </>
          )}

          <button type="button" className="link-btn place-unknown-link"
            onClick={() => startUnknown('city')}>
            Указать город
          </button>
        </>
      )}
    </div>
  );
}
