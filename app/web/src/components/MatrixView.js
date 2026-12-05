import React from 'react';

/**
 * Отображение матрицы судьбы: четыре ключевые точки с арканами.
 *
 * У каждой точки — номер аркана, название, смысл и «как получено».
 * Методик много, поэтому поле `how` показываем всегда: пользователь
 * видит именно тот расчёт, который сделала программа.
 */

export default function MatrixView({ data }) {
  if (!data) return null;

  const order = ['personal', 'relationship', 'money', 'karma'];

  return (
    <div className="matrix-view">
      <div className="matrix-grid">
        {order.map((key) => {
          const p = data.points[key];
          if (!p) return null;
          return (
            <div key={key} className="matrix-point">
              <div className="matrix-arcana">{p.value}</div>
              <div className="matrix-body">
                <div className="matrix-label">{p.title}</div>
                <div className="matrix-name">{p.meaning.name}</div>
                <p className="matrix-text">{p.meaning.text}</p>
                <p className="how-note">{p.how}</p>
              </div>
            </div>
          );
        })}
      </div>

      <div className="matrix-triple">
        <div className="triple-title">Три исходных аркана</div>
        <div className="triple-row">
          <span>День · {data.three_numbers.day}</span>
          <span>Месяц · {data.three_numbers.month}</span>
          <span>Год · {data.three_numbers.year}</span>
        </div>
        <p className="how-note">{data.three_numbers.how}</p>
      </div>

      <div className="method-note">{data.method_note}</div>
    </div>
  );
}
