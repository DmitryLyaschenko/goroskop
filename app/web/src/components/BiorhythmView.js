import React from 'react';

/**
 * Биоритмы: три цикла на дату плюс график на две недели.
 *
 * Данные приходят строгим расчётом с сервера (не LLM), поэтому
 * всё, что здесь есть — отрисовка. График рисуем SVG вручную:
 * три синусоиды, ноль, «сегодня» и критические дни.
 */

const CYCLE_COLORS = {
  physical: '#d4af37',      // золото — тело
  emotional: '#6aa9d8',     // голубой — чувства
  intellectual: '#7fc98a',  // зелёный — ум
};

const LEVEL_LABEL = {
  high: 'Подъём',
  mid: 'Ровно',
  low: 'Спад',
  critical: 'Перелом',
};

function levelClass(level) {
  if (level === 'high') return 'up';
  if (level === 'low') return 'down';
  if (level === 'critical') return 'crit';
  return 'flat';
}

/** График: ось дней по горизонтали, от −100 до +100 по вертикали. */
function BiorhythmChart({ chart, targetDate }) {
  if (!chart) return null;
  const keys = Object.keys(chart);
  const first = chart[keys[0]] || [];
  const n = first.length;
  if (!n) return null;

  const W = 640;
  const H = 220;
  const padL = 34;
  const padR = 14;
  const padT = 14;
  const padB = 28;
  const innerW = W - padL - padR;
  const innerH = H - padT - padB;

  const xFor = (i) => padL + (innerW * i) / Math.max(1, n - 1);
  const yFor = (v) => padT + innerH * ((100 - v) / 200);

  const ticks = [-100, -50, 0, 50, 100];

  return (
    <svg className="bio-chart" viewBox={`0 0 ${W} ${H}`} role="img"
      aria-label="График биоритмов на две недели">
      <rect x="0" y="0" width={W} height={H} fill="none" />

      {ticks.map((t) => (
        <g key={t}>
          <line x1={padL} x2={W - padR} y1={yFor(t)} y2={yFor(t)}
            stroke={t === 0 ? '#3a4a44' : '#222c28'}
            strokeWidth={t === 0 ? 1.2 : 0.7} />
          <text x={padL - 6} y={yFor(t) + 3} fill="#6a6660" fontSize="9"
            textAnchor="end">{t > 0 ? `+${t}` : t}</text>
        </g>
      ))}

      {keys.map((key) => {
        const row = chart[key];
        const d = row
          .map((p, i) => `${i === 0 ? 'M' : 'L'}${xFor(i).toFixed(1)},${yFor(p.value).toFixed(1)}`)
          .join(' ');
        return (
          <path key={key} d={d} fill="none"
            stroke={CYCLE_COLORS[key] || '#d4af37'}
            strokeWidth="1.8" strokeLinejoin="round" />
        );
      })}

      {/* отметка «сегодня» — первая точка */}
      <line x1={xFor(0)} x2={xFor(0)} y1={padT} y2={padT + innerH}
        stroke="#e8e4dc" strokeWidth="0.8" strokeDasharray="3 3" opacity="0.5" />
      <text x={xFor(0) + 4} y={padT + 10} fill="#e8e4dc" fontSize="9" opacity="0.7">
        сегодня
      </text>

      {/* подписи дат: первая, середина, последняя */}
      {[0, Math.floor(n / 2), n - 1].map((i) => (
        <text key={i} x={xFor(i)} y={H - 8} fill="#6a6660" fontSize="9"
          textAnchor={i === 0 ? 'start' : i === n - 1 ? 'end' : 'middle'}>
          {(chart[keys[0]][i].date || '').slice(5)}
        </text>
      ))}
    </svg>
  );
}

export default function BiorhythmView({ data }) {
  if (!data) return null;
  const cycles = data.cycles || [];

  return (
    <div className="bio-view">
      <p className="bio-date">
        Расчёт на <strong>{data.target_date}</strong> · от дня рождения прошло{' '}
        <strong>{data.days_alive}</strong> дней
      </p>

      <div className="bio-cards">
        {cycles.map((c) => (
          <div key={c.key} className={`bio-card ${levelClass(c.level)}`}>
            <div className="bio-card-head">
              <span className="bio-dot" style={{ background: CYCLE_COLORS[c.key] }} />
              <span className="bio-name">{c.name}</span>
              <span className="bio-value">{c.value > 0 ? `+${c.value}` : c.value}%</span>
            </div>
            <div className="bio-bar">
              <span className="bio-bar-mid" />
              <span
                className="bio-bar-fill"
                style={{
                  left: c.value >= 0 ? '50%' : `${50 + c.value / 2}%`,
                  width: `${Math.abs(c.value) / 2}%`,
                  background: CYCLE_COLORS[c.key],
                }}
              />
            </div>
            <p className="bio-level">{LEVEL_LABEL[c.level] || ''} · день {c.day_in_cycle} из {c.period}</p>
            <p className="bio-text">{c.text}</p>
          </div>
        ))}
      </div>

      <p className="bio-summary">{data.summary}</p>

      <div className="bio-graph">
        <BiorhythmChart chart={data.chart} targetDate={data.target_date} />
        <div className="bio-legend">
          {cycles.map((c) => (
            <span key={c.key} className="bio-legend-item">
              <span className="bio-dot" style={{ background: CYCLE_COLORS[c.key] }} />
              {c.name}
            </span>
          ))}
        </div>
      </div>

      {data.critical_days && data.critical_days.length > 0 && (
        <div className="bio-critical">
          <p className="bio-critical-title">Критические дни в ближайшие две недели</p>
          <ul>
            {data.critical_days.map((d) => (
              <li key={d.date}>
                <strong>{d.date}</strong> — {d.cycles.join(', ')}
              </li>
            ))}
          </ul>
        </div>
      )}

      {data.method_note && <p className="bio-note">{data.method_note}</p>}
    </div>
  );
}
