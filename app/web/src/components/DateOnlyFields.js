import React from 'react';
import { maskDate } from '../lib/utils';

/**
 * Мини-форма для режимов, которым нужна только дата рождения.
 *
 * Числам и матрице не нужны время и место — они считаются от даты.
 * Показывать лишние поля значит заставлять заполнять то, что не влияет
 * на результат. Для чисел дополнительно принимаем имя.
 */
export default function DateOnlyFields({ person, onChange, withName = false }) {
  return (
    <div className="person-block">
      <div className="field-label">Дата рождения</div>
      <input
        type="text"
        inputMode="numeric"
        placeholder="ДД.ММ.ГГГГ"
        value={person.date || ''}
        onChange={(e) => onChange({ ...person, date: maskDate(e.target.value) })}
        maxLength={10}
        aria-label="Дата рождения"
      />

      {withName && (
        <>
          <div className="field-label" style={{ marginTop: '1rem' }}>
            Имя <span className="hint-optional">(необязательно)</span>
          </div>
          <input
            type="text"
            placeholder="Как вас зовут"
            value={person.fio || ''}
            onChange={(e) => onChange({ ...person, fio: e.target.value })}
            aria-label="Имя"
          />
          <p className="field-hint">
            Нужно для числа имени. «Ъ» и «Ь» в расчёт не входят.
          </p>
        </>
      )}
    </div>
  );
}
