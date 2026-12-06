import React from 'react';
import { maskDate, maskTime } from '../lib/utils';
import PlaceFields from './PlaceFields';

// Виды ответа на вопрос о времени рождения.
// Раньше здесь была галочка «не помню время», и при ней сайт молча считал
// полдень. Теперь человек выбирает вид неизвестности, и сайт говорит,
// что именно из-за этого потеряно.
const ACCURACY_OPTIONS = [
  {
    id: 'exact',
    title: 'Знаю точное время',
    sub: 'Есть в свидетельстве о рождении, медкарте или записях родителей. Даёт полный разбор.',
  },
  {
    id: 'approx',
    title: 'Знаю приблизительно',
    sub: 'Помню час, но не минуты. Посчитаем по середине диапазона и предупредим, если ошибка может что-то изменить.',
  },
  {
    id: 'part_of_day',
    title: 'Знаю только время суток',
    sub: 'Разбор будет без описания впечатления, которое вы производите на других: при таком разбросе оно меняется всегда.',
  },
  {
    id: 'unknown',
    title: 'Не знаю совсем',
    sub: 'Остальные тринадцать тем от времени не зависят и считаются полностью.',
  },
];

const RANGE_OPTIONS = [
  { value: 30, title: '± 30 минут' },
  { value: 60, title: '± 1 час' },
  { value: 120, title: '± 2 часа' },
];

const DAY_PARTS = [
  { id: 'night', title: 'Ночь', sub: '0–6' },
  { id: 'morning', title: 'Утро', sub: '6–12' },
  { id: 'day', title: 'День', sub: '12–18' },
  { id: 'evening', title: 'Вечер', sub: '18–24' },
];

// Поля ввода данных человека: имя, дата, время, место.
function PersonFields({ person, onChange, label }) {
  const set = (name, value) => onChange({ ...person, [name]: value });
  const accuracy = person.timeAccuracy || 'exact';

  return (
    <div className="person-block">
      {label && <div className="person-label">{label}</div>}

      <div className="inline-fields">
        <div className="field-col">
          <div className="field-label">Дата рождения</div>
          <input type="text" inputMode="numeric" placeholder="ДД.ММ.ГГГГ"
            value={person.date || ''} onChange={(e) => set('date', maskDate(e.target.value))} />
        </div>
      </div>

      <div className="field-label time-block-label">Время рождения</div>
      <div className="hint-note time-block-note">
        От времени зависят не все темы. Ниже видно, что изменится.
      </div>

      <div className="accuracy-group">
        {ACCURACY_OPTIONS.map((o) => (
          <label key={o.id} className={accuracy === o.id ? 'accuracy-card selected' : 'accuracy-card'}>
            <input type="radio" checked={accuracy === o.id}
              onChange={() => set('timeAccuracy', o.id)} />
            <span className="accuracy-text">
              <span className="accuracy-title">{o.title}</span>
              <span className="accuracy-sub">{o.sub}</span>
            </span>
          </label>
        ))}
      </div>

      {(accuracy === 'exact' || accuracy === 'approx') && (
        <div className="inline-fields" style={{ marginTop: '1rem' }}>
          <div className="field-col field-col-narrow">
            <div className="field-label">
              {accuracy === 'approx' ? 'Время, которое помните' : 'Время'}
            </div>
            <input type="text" inputMode="numeric" placeholder="ЧЧ.ММ"
              value={person.time || ''}
              onChange={(e) => set('time', maskTime(e.target.value))} />
          </div>
        </div>
      )}

      {accuracy === 'approx' && (
        <>
          <div className="field-label" style={{ marginTop: '1rem' }}>Насколько приблизительно?</div>
          <div className="mode-group">
            {RANGE_OPTIONS.map((r) => (
              <label key={r.value} className={(person.timeRange || 60) === r.value ? 'selected' : ''}>
                <input type="radio" checked={(person.timeRange || 60) === r.value}
                  onChange={() => set('timeRange', r.value)} />
                {r.title}
              </label>
            ))}
          </div>
          <div className="hint-note">
            Разбор посчитаем на указанное время. Если ошиблись — предупредим в разборе.
          </div>
        </>
      )}

      {accuracy === 'part_of_day' && (
        <>
          <div className="field-label" style={{ marginTop: '1rem' }}>Какая часть суток?</div>
          <div className="mode-group">
            {DAY_PARTS.map((d) => (
              <label key={d.id} className={(person.dayPart || 'morning') === d.id ? 'selected' : ''}>
                <input type="radio" checked={(person.dayPart || 'morning') === d.id}
                  onChange={() => set('dayPart', d.id)} />
                {d.title} <span className="daypart-hours">{d.sub}</span>
              </label>
            ))}
          </div>
        </>
      )}

      <details className="accuracy-hint">
        <summary>Где посмотреть точное время рождения</summary>
        <ul>
          <li><b>Свидетельство о рождении.</b> Иногда время вписано рядом с датой.</li>
          <li><b>Медицинская карта или история родов.</b> Там время указывают почти всегда.</li>
          <li><b>Обменная карта беременной.</b> Если сохранилась — время родов обычно есть.</li>
          <li><b>Записи родителей.</b> Многие записывали час на обратной стороне фотографии или в дневнике.</li>
          <li><b>Архив роддома.</b> Хранится долго, запрос подаётся в роддоме или в архиве города.</li>
        </ul>
        <div className="hint-note">
          Если найдёте точное время — вернитесь и выберите первый вариант. Разбор станет полнее.
        </div>
      </details>

      <PlaceFields person={person} onChange={onChange} />
    </div>
  );
}


export default PersonFields;
