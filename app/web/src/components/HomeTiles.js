import React, { useState } from 'react';
import { OPTIONS } from '../lib/cities';

/**
 * Главная страница: все виды расчётов, сгруппированные по смыслу.
 *
 * Группы не случайны: человек приходит либо за «что меня ждёт»
 * (прогнозы), либо за «кто я» (разбор личности). Смешивать их
 * в одну сетку — значит заставлять выбирать наугад.
 */

const GROUPS = [
  {
    id: 'person',
    title: 'Разбор личности',
    note: 'Нужны дата, время и место рождения — чем точнее, тем вернее расчёт',
    ids: ['natal', 'reading', 'transit_reading', 'period_reading', 'compat', 'numbers', 'matrix'],
  },
  {
    id: 'period',
    title: 'Прогноз на период',
    note: 'Достаточно даты рождения; время уточняет, но не обязательно',
    ids: ['today', 'tomorrow', 'week', 'month'],
  },
  {
    id: 'sky',
    title: 'Без личных данных',
    note: 'Общий астрологический фон — без указания даты рождения',
    ids: ['sky', 'now'],
  },
];

export default function HomeTiles({ onSelect, onHistory }) {
  // Раскрытая группа. По умолчанию открыта первая — «зачем я пришёл».
  const [open, setOpen] = useState('person');

  const byId = (id) => OPTIONS.find((o) => o.id === id);

  return (
    <div className="home-groups">
      {GROUPS.map((g) => {
        const items = g.ids.map(byId).filter(Boolean);
        if (!items.length) return null;
        const isOpen = open === g.id;

        return (
          <section key={g.id} className={`group ${isOpen ? 'group-open' : ''}`}>
            <button
              type="button"
              className="group-head"
              aria-expanded={isOpen}
              onClick={() => setOpen(isOpen ? null : g.id)}
            >
              <span className="group-head-text">
                <span className="group-title">{g.title}</span>
                <span className="group-note">{g.note}</span>
              </span>
              <span className="group-count">{items.length}</span>
              <span className="group-chevron" aria-hidden="true">{isOpen ? '−' : '+'}</span>
            </button>

            {isOpen && (
              <div className="tiles group-tiles">
                {items.map((o) => (
                  <button
                    key={o.id}
                    type="button"
                    className="tile"
                    onClick={() => onSelect(o.id)}
                  >
                    <span className="tile-title">{o.title}</span>
                    <span className="tile-desc">{o.desc}</span>
                  </button>
                ))}
              </div>
            )}
          </section>
        );
      })}

      <button type="button" className="history-link" onClick={onHistory}>
        История запросов за 7 дней →
      </button>
    </div>
  );
}
