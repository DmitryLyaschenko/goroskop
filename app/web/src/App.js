import React, { useState, useEffect } from 'react';
import './index.css';

import {
  CITY_CACHE, TZ_BY_CC, OPTIONS, KINDS, API,
} from './lib/cities';
import {
  getUserKey, gmtToTz, resolveCity, emptyPerson, maskDate, maskTime,
} from './lib/utils';
import { tidy } from './lib/text';
import { svgToPng, savePdf } from './lib/export';
import PersonFields from './components/PersonFields';
import ResultCard from './components/ResultCard';

function App() {
  const [selected, setSelected] = useState(null); // id варианта
  const [kind, setKind] = useState('общий');
  const [person, setPerson] = useState(emptyPerson());
  const [person2, setPerson2] = useState(emptyPerson());
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [history, setHistory] = useState([]);
  const [showHistory, setShowHistory] = useState(false);

  const option = OPTIONS.find((o) => o.id === selected);

  async function personPayload(p) {
    const m = /^(\d{2})\.(\d{2})\.(\d{4})$/.exec(p.date || '');
    if (!m) throw new Error('Укажите дату рождения в формате ДД.ММ.ГГГГ.');
    const day = parseInt(m[1]), month = parseInt(m[2]), year = parseInt(m[3]);
    if (day < 1 || day > 31 || month < 1 || month > 12) throw new Error('Проверьте дату рождения.');

    let hour = null, minute = null;
    if (p.timeKnown) {
      const t = /^(\d{2})\.(\d{2})$/.exec(p.time || '');
      if (t) { hour = parseInt(t[1]); minute = parseInt(t[2]); }
    }

    // Город и часовой пояс
    let lat = 55.7558, lon = 37.6176, tz = null;
    let cityResolved = false;
    if (!p.noCity && p.city.trim()) {
      try {
        const r = await resolveCity(p.city);
        lat = r.lat; lon = r.lon; tz = r.tz; cityResolved = true;
      } catch (e) { cityResolved = false; }
    }
    // Если город не распознан (и не стоит «Не помню») → требуем явно указать GMT
    if (!cityResolved) {
      const explicit = p.gmtChosen || p.noCity;
      if (!explicit || p.gmt === '' || p.gmt === undefined || p.gmt === null) {
        throw new Error('Место рождения не распознано, выберите часовой пояс места рождения.');
      }
      tz = gmtToTz(p.gmt);
      if (!tz) throw new Error('Место рождения не распознано, выберите часовой пояс места рождения.');
    }

    return {
      year, month, day, hour, minute,
      timezone: tz, latitude: lat, longitude: lon,
      user_key: getUserKey(),
    };
  }

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(''); setResult(null); setLoading(true);
    try {
      let response;
      if (selected === 'sky') {
        const body = { user_key: getUserKey(), latitude: 55.7558, longitude: 37.6176 };
        if (person.personalize) {
          body.birth_data = await personPayload(person);
        }
        response = await fetch(`${API}/sky_today`, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
        });
      } else if (selected === 'compat') {
        const p1 = await personPayload(person);
        const p2 = await personPayload(person2);
        response = await fetch(`${API}/compatibility`, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ person1: p1, person2: p2 }),
        });
      } else if (selected === 'natal') {
        response = await fetch(`${API}/natal`, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(await personPayload(person)),
        });
      } else {
        // период: day / week / month
        response = await fetch(`${API}/forecast`, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ birth_data: await personPayload(person), period: selected, kind, user_key: getUserKey() }),
        });
      }
      if (!response.ok) throw new Error(`Ошибка сервера (${response.status})`);
      setResult(await response.json());
    } catch (err) {
      setError(err.message);
      if (err.message && err.message.indexOf('Место рождения не распознано') === 0) {
        setPerson((p) => ({ ...p, noCity: true, showGmt: true }));
        setPerson2((p) => ({ ...p, noCity: true, showGmt: true }));
      }
    } finally {
      setLoading(false);
    }
  };

  async function loadHistory() {
    try {
      const r = await fetch(`${API}/history?user_key=${encodeURIComponent(getUserKey())}&days=7`);
      const d = await r.json();
      setHistory(d.items || []);
    } catch (e) { /* ignore */ }
  }

  useEffect(() => { loadHistory(); }, []);

  return (
    <div className="App">
      <header className="site-header">
        <div className="site-header-inner">
          <div className="brand">Гороскоп <span className="accent">· Web</span></div>
          <nav className="site-nav">
            <a href="/">↑ На сайт</a>
            <a href="/projects">← В проекты</a>
          </nav>
        </div>
      </header>

      <main>
        <div className="App-header">
          <h1>Гороскоп</h1>
          <p>Астрологические расчёты на реальных положениях планет – простым языком.</p>
        </div>
        {!selected && !showHistory && (
          <div className="tiles-wrap">
            <div className="tiles">
              {OPTIONS.filter((o) => o.group === 'period').map((o) => (
                <button key={o.id} type="button" className="tile" onClick={() => { setSelected(o.id); setShowHistory(false); setResult(null); setError(''); }}>
                  <span className="tile-title">{o.title}</span>
                  <span className="tile-desc">{o.desc}</span>
                </button>
              ))}
            </div>

            <div className="tiles tiles-gap">
              {OPTIONS.filter((o) => o.id === 'sky' || o.id === 'compat').map((o) => (
                <button key={o.id} type="button" className="tile" onClick={() => { setSelected(o.id); setShowHistory(false); setResult(null); setError(''); }}>
                  <span className="tile-title">{o.title}</span>
                  <span className="tile-desc">{o.desc}</span>
                </button>
              ))}
              {OPTIONS.filter((o) => o.id === 'natal').map((o) => (
                <button key={o.id} type="button" className="tile" onClick={() => { setSelected(o.id); setShowHistory(false); setResult(null); setError(''); }}>
                  <span className="tile-title">{o.title}</span>
                  <span className="tile-desc">{o.desc}</span>
                </button>
              ))}
              <button type="button" className="tile tile-history" onClick={() => { setShowHistory(true); loadHistory(); }}>
                <span className="tile-title">История</span>
                <span className="tile-desc">Ваши запросы за 7 дней</span>
              </button>
            </div>
          </div>
        )}

        {selected && (
          <form onSubmit={handleSubmit} className="card">
            <div className="back-row">
              <button type="button" className="link-btn" onClick={() => { setSelected(null); setShowHistory(false); setResult(null); setError(''); }}>
                ← Все варианты
              </button>
              <span className="mode-title">{option && option.title}</span>
            </div>

            {option && option.hasKind && (
              <>
                <div className="field-label" style={{ marginTop: '1rem' }}>Тип гороскопа</div>
                <div className="mode-group">
                  {KINDS.map((k) => (
                    <label key={k.id} className={kind === k.id ? 'selected' : ''}>
                      <input type="radio" checked={kind === k.id} onChange={() => setKind(k.id)} />
                      {k.title}
                    </label>
                  ))}
                </div>
              </>
            )}

            {option && option.needs === 'sky' && (
              <>
                <div className="field-label" style={{ marginTop: '1rem' }}>Тип расчёта</div>
                <div className="mode-group">
                  <label className={!person.personalize ? 'selected' : ''}>
                    <input type="radio" checked={!person.personalize}
                      onChange={() => setPerson({ ...person, personalize: false })} />
                    Общий астрологический расчёт по положению планет
                  </label>
                  <label className={person.personalize ? 'selected' : ''}>
                    <input type="radio" checked={person.personalize}
                      onChange={() => setPerson({ ...person, personalize: true })} />
                    Расчёт с учётом даты и места рождения
                  </label>
                </div>
                {person.personalize && <PersonFields person={person} onChange={setPerson} />}
              </>
            )}

            {option && (option.needs === 'period' || option.needs === 'full') && (
              <PersonFields person={person} onChange={setPerson} />
            )}

            {option && option.needs === 'two' && (
              <>
                <PersonFields person={person} onChange={setPerson} label="Ваши данные" />
                <PersonFields person={person2} onChange={setPerson2} label="Данные Вашего партнёра" />
              </>
            )}

            <button type="submit" disabled={loading}>
              {loading ? 'Считаю…' : 'Получить гороскоп'}
            </button>
          </form>
        )}

        {error && <div className="error">{error}</div>}
        {loading && <div className="spinner-note">Обращаюсь к звёздам – это может занять некоторое время…</div>}

        {result && result.description && (
          <div className="result">
            <div className="description"><p>{tidy(result.description)}</p></div>
            {result.svg && (
              <div className="svg-chart">
                {String(result.svg).trim().startsWith('<svg') ? (
                  <img src={`data:image/svg+xml;utf8,${encodeURIComponent(result.svg)}`} alt="Натальная карта" />
                ) : (
                  <img src={`data:image/svg+xml;base64,${result.svg}`} alt="Натальная карта" />
                )}
              </div>
            )}
            <button type="button" className="pdf-btn"
              onClick={() => savePdf({ svg: result.svg, text: tidy(result.description), title: option ? option.title : 'Гороскоп' })}>
              Сохранить в PDF
            </button>
          </div>
        )}

        {showHistory && !selected && (
          <div className="card">
            <div className="back-row">
              <button type="button" className="link-btn" onClick={() => setShowHistory(false)}>← Все варианты</button>
              <span className="mode-title">История за 7 дней</span>
            </div>
            {history.length === 0 && <p style={{ color: 'var(--text-secondary)' }}>Записей пока нет.</p>}
            {history.map((h) => (
              <details key={h.id} className="history-item">
                <summary>
                  {new Date(h.created_at * 1000).toLocaleString('ru-RU', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })} · {h.title}
                </summary>
                <div className="description" style={{ marginTop: '0.75rem' }}>
                  <p>{tidy(h.result_text)}</p>
                </div>
                {h.svg && (
                  <div className="svg-chart">
                    {String(h.svg).trim().startsWith('<svg') ? (
                      <img src={`data:image/svg+xml;utf8,${encodeURIComponent(h.svg)}`} alt="Натальная карта" />
                    ) : (
                      <img src={`data:image/svg+xml;base64,${h.svg}`} alt="Натальная карта" />
                    )}
                  </div>
                )}
                {h.svg && (
                  <button type="button" className="pdf-btn"
                    onClick={() => savePdf({ svg: h.svg, text: tidy(h.result_text), title: h.title })}>
                    Сохранить в PDF
                  </button>
                )}
              </details>
            ))}
          </div>
        )}
      </main>

      <footer className="site-footer">
        <div className="site-footer-inner">
          <div>
            <div>Гороскоп · web-версия</div>
            <div className="footer-note">Пет-проект · толкование носит развлекательный характер</div>
          </div>
          <a href="/">pigmus.online</a>
        </div>
      </footer>
    </div>
  );
}

export default App;
