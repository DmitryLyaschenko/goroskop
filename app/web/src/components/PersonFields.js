import React from 'react';
import { GMT_CITIES, GMT_OPTIONS } from '../lib/cities';
import { maskDate, maskTime } from '../lib/utils';

// Поля ввода данных человека: имя, дата, время, город.
function PersonFields({ person, onChange, label }) {
  const set = (name, value) => onChange({ ...person, [name]: value });
  return (
    <div className="person-block">
      {label && <div className="person-label">{label}</div>}

      <div className="inline-fields">
        <div className="field-col">
          <div className="field-label">Дата рождения</div>
          <input type="text" inputMode="numeric" placeholder="ДД.ММ.ГГГГ"
            value={person.date || ''} onChange={(e) => set('date', maskDate(e.target.value))} />
        </div>
        <div className="field-col">
          <div className="field-label">Время рождения</div>
          <input type="text" inputMode="numeric" placeholder="ЧЧ.ММ"
            value={person.time || ''} disabled={!person.timeKnown}
            onChange={(e) => set('time', maskTime(e.target.value))} />
        </div>
        <label className="checkbox-option">
          <input type="checkbox" checked={!person.timeKnown}
            onChange={(e) => set('timeKnown', !e.target.checked)} />
          Не помню время рождения
        </label>
      </div>

      <div className="field-label" style={{ marginTop: '1.25rem' }}>
        В каком населённом пункте Вы родились?
      </div>
      <div className="city-row">
        <input type="text" placeholder="Например, Санкт-Петербург"
          value={person.city} disabled={person.noCity}
          onChange={(e) => set('city', e.target.value)} />
        <label className="checkbox-option checkbox-inline">
          <input type="checkbox" checked={person.noCity}
            onChange={(e) => set('noCity', e.target.checked)} />
          Не помню
        </label>
      </div>

      {(person.noCity || person.showGmt) && (
        <>
          <div className="inline-fields" style={{ marginTop: '1rem' }}>
            <div className="field-col field-col-wide">
              <div className="field-label">Часовой пояс предполагаемого места рождения</div>
              <select value={person.gmt === undefined ? '3' : person.gmt}
                onChange={(e) => { set('gmt', e.target.value); set('gmtChosen', true); }}>
                {GMT_OPTIONS.map((v) => (
                  <option key={v} value={v}>
                    GMT {v >= 0 ? '+' + v : v}{(GMT_CITIES[String(v)]) ? ' – ' + GMT_CITIES[String(v)] : ''}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <div className="hint-note">
            Если не помните где родились, укажите часовой пояс предполагаемого места рождения
          </div>
        </>
      )}
    </div>
  );
}


export default PersonFields;
