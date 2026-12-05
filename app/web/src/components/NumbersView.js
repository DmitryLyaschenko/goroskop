import React from 'react';

/**
 * Отображение чисел: жизненный путь, число дня, личный год,
 * квадрат Пифагора и число имени.
 *
 * Все значения приходят с полем `how` — как получено. Показываем его
 * под каждым числом мелким шрифтом: пользователь должен видеть логику,
 * а не верить на слово.
 */

function How({ text }) {
  if (!text) return null;
  return <p className="how-note">{text}</p>;
}

function NumberBlock({ label, value, meaning, how, isMaster }) {
  return (
    <div className={`number-block${isMaster ? ' number-master' : ''}`}>
      <div className="number-head">
        <span className="number-label">{label}</span>
        <span className="number-value">{value}</span>
      </div>
      {meaning && (
        <>
          <div className="number-title">{meaning.title}</div>
          <p className="number-text">{meaning.text}</p>
        </>
      )}
      <How text={how} />
    </div>
  );
}

export default function NumbersView({ data }) {
  if (!data) return null;

  const square = data.pythagoras;
  const cellTitles = {
    1: 'характер', 2: 'энергия', 3: 'интерес', 4: 'здоровье', 5: 'логика',
    6: 'труд', 7: 'удача', 8: 'долг', 9: 'память',
  };

  return (
    <div className="numbers-view">
      <div className="numbers-grid">
        <NumberBlock
          label="Жизненный путь"
          value={data.life_path.value}
          meaning={data.life_path.meaning}
          how={data.life_path.how}
          isMaster={data.life_path.is_master}
        />
        <NumberBlock
          label="Число дня рождения"
          value={data.birthday_number.value}
          meaning={data.birthday_number.meaning}
          how={data.birthday_number.how}
          isMaster={data.birthday_number.is_master}
        />
        <NumberBlock
          label={`Личный год ${data.personal_year.year}`}
          value={data.personal_year.value}
          how={data.personal_year.how}
        />
        {data.name_number && data.name_number.value !== null && (
          <NumberBlock
            label="Число имени"
            value={data.name_number.value}
            meaning={data.name_number.meaning}
            how={data.name_number.how}
            isMaster={data.name_number.is_master}
          />
        )}
      </div>

      <div className="square-section">
        <h3 className="section-title">Квадрат Пифагора</h3>

        <div className="pyth-square" role="table" aria-label="Квадрат Пифагора">
          {[1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => (
            <div
              key={n}
              className={`pyth-cell${square.cells[String(n)] === 0 ? ' pyth-empty' : ''}`}
              role="cell"
            >
              <span className="pyth-count">{square.cells[String(n)] || '—'}</span>
              <span className="pyth-label">{n} · {cellTitles[n]}</span>
            </div>
          ))}
        </div>

        <div className="workers">
          <div className="workers-title">Рабочие числа</div>
          {['first', 'second', 'third', 'fourth'].map((k, i) => (
            <div key={k} className="worker-row">
              <span className="worker-num">{square.workers[k].value}</span>
              <span className="worker-how">
                {i + 1}-е: {square.workers[k].how}
              </span>
            </div>
          ))}
        </div>
        <How text={square.how} />
      </div>
    </div>
  );
}
