import React from 'react';

/**
 * Полный разбор натальной карты: 14 сфер сплошным текстом.
 *
 * Текст приходит с сервера готовым — здесь только раскладка.
 * Никаких вычислений в браузере: то, что показано, ровно то,
 * что отдал сервер (разбор без ИИ обязан быть воспроизводимым).
 */
export default function ReadingView({ data }) {
  if (!data || !data.sections) return null;

  const signs = data.signs || {};
  const placeNote = data.place_note;
  const note = data.time_note;

  return (
    <div className="reading-view">
      {placeNote && (
        <div className={placeNote.kind === 'timezone' ? 'time-note time-note-soft' : 'time-note'}>
          <div className="time-note-head">{placeNote.headline}</div>
          {(placeNote.lines || []).map((l, i) => (
            <p key={i}>{l}</p>
          ))}
        </div>
      )}
      {note && (
        <div className={note.kind === 'approx' ? 'time-note time-note-soft' : 'time-note'}>
          <div className="time-note-head">{note.headline}</div>
          {(note.lines || []).map((l, i) => (
            <p key={i}>{l}</p>
          ))}
        </div>
      )}

      <div className="reading-signs">
        {signs.sun && (
          <span className="reading-badge">
            <b>Солнце</b> {signs.sun}
          </span>
        )}
        {signs.moon && (
          <span className="reading-badge">
            <b>Луна</b> {signs.moon}
          </span>
        )}
        {signs.asc && data.asc_reliable !== false && (
          <span className="reading-badge">
            <b>Асцендент</b> {signs.asc}
          </span>
        )}
        {data.time_resolved && (
          <span className="reading-badge reading-badge-muted">
            расчёт на {data.time_resolved}
          </span>
        )}
        <span className="reading-badge reading-badge-muted">
          {data.sections_count} сфер · {Math.round((data.chars || 0) / 1000)} тыс. знаков
        </span>
      </div>

      {data.intro && (
        <div className="result-text reading-intro">
          {String(data.intro).split(/\n{2,}/).map((p, i) => (
            <p key={i}>{p}</p>
          ))}
        </div>
      )}

      {data.sections.map((s, i) => (
        <section key={s.key} className="reading-section">
          {i > 0 && s.transition && (
            <p className="reading-transition">{s.transition}</p>
          )}

          <h3 className="reading-title">{s.title}</h3>
          <p className="reading-sub">
            {s.main}: {s.sign}
          </p>

          <p className="reading-head">
            <b>{s.head}.</b> {s.lead}.
          </p>

          <div className="result-text">
            {String(s.body).split(/\n{2,}/).map((p, k) => (
              <p key={k}>{p}</p>
            ))}
          </div>

          {s.link_text && (
            <p className="reading-link">
              <b>Как это сочетается:</b> {s.link_point} в {s.link_sign}.{' '}
              {s.link_text}
            </p>
          )}

          {!s.link_text && s.link_suppressed && (
            <p className="reading-link reading-link-off">
              Связка с точкой «{s.link_suppressed}» не приводится: для неё нужно
              точное время рождения.
            </p>
          )}

          <dl className="reading-facts">
            <div>
              <dt>Сильная сторона</dt>
              <dd>{s.strength}</dd>
            </div>
            <div>
              <dt>Уязвимое место</dt>
              <dd>{s.risk}</dd>
            </div>
            <div>
              <dt>Совет</dt>
              <dd>{s.advice}</dd>
            </div>
          </dl>
        </section>
      ))}
    </div>
  );
}
