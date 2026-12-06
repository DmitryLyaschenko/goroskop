import React, { useState, useEffect } from 'react';
import './index.css';

import { OPTIONS, KINDS, API } from './lib/cities';
import { getUserKey, emptyPerson } from './lib/utils';
import { placePayload } from './lib/place';
import { tidy } from './lib/text';
import { savePdf } from './lib/export';
import PersonFields from './components/PersonFields';
import ResultCard, { ResultText } from './components/ResultCard';
import ChartHotspots from './components/ChartHotspots';
import BiorhythmView from './components/BiorhythmView';
import HomeTiles from './components/HomeTiles';
import DateOnlyFields from './components/DateOnlyFields';
import NumbersView from './components/NumbersView';
import MatrixView from './components/MatrixView';
import ReadingView from './components/ReadingView';
import { parseRoute, go, savePerson, loadPerson, saveResult, loadResult } from './lib/router';

function App() {
  // Адрес страницы — единственный источник навигации: из него выводятся
  // выбранный раздел и открытая история. Так работают кнопки «назад/вперёд»
  // и F5 не выбрасывает на начальную страницу.
  const [route, setRoute] = useState(parseRoute());
  const selected = route.view === 'home' || route.view === 'history' ? null : route.section;
  const showHistory = route.view === 'history';

  const [kind, setKind] = useState(() => loadPerson({ kind: 'общий' }).kind);
  const [person, setPerson] = useState(() => loadPerson({ person: emptyPerson() }).person);
  const [person2, setPerson2] = useState(() => loadPerson({ person2: emptyPerson() }).person2);
  const [result, setResult] = useState(() => (route.view === 'result' ? loadResult(route.section) : null));
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [history, setHistory] = useState([]);
  const [periodReading, setPeriodReading] = useState(() => loadPerson({ periodReading: 'week' }).periodReading);

  const option = OPTIONS.find((o) => o.id === selected);

  // Координаты для «фона дня»: выбранное место, иначе центр пояса.
  function homeCoords(p) {
    if (p && p.place && p.place.lat != null) return { lat: p.place.lat, lon: p.place.lon };
    return { lat: 55.7558, lon: 37.6176 };
  }

  async function personPayload(p) {
    const m = /^(\d{2})\.(\d{2})\.(\d{4})$/.exec(p.date || '');
    if (!m) throw new Error('Укажите дату рождения в формате ДД.ММ.ГГГГ.');
    const day = parseInt(m[1]), month = parseInt(m[2]), year = parseInt(m[3]);
    if (day < 1 || day > 31 || month < 1 || month > 12) throw new Error('Проверьте дату рождения.');

    let hour = null, minute = null;
    const accuracy = p.timeAccuracy || 'exact';
    if (accuracy === 'exact' || accuracy === 'approx') {
      const t = /^(\d{2})\.(\d{2})$/.exec(p.time || '');
      if (!t) {
        throw new Error(accuracy === 'exact'
          ? 'Укажите время рождения или выберите «не знаю совсем».'
          : 'Укажите время, которое помните, или выберите другой вариант.');
      }
      hour = parseInt(t[1]); minute = parseInt(t[2]);
      if (hour > 23 || minute > 59) throw new Error('Проверьте время рождения.');
    }
    // Для «части суток» и «не знаю» время не передаём: сервер сам решит,
    // что считать, и честно отметит в разборе, что именно потеряно.

    // Место рождения. Никаких подстановок: если место не выбрано,
    // честно говорим, что именно нужно сделать, и не отправляем Москву.
    const place = placePayload(p);
    if (!place.ok) throw new Error(place.error);

    return {
      year, month, day, hour, minute,
      timezone: place.fields.timezone,
      latitude: place.fields.latitude,
      longitude: place.fields.longitude,
      place_accuracy: place.fields.place_accuracy,
      place_city: place.fields.place_city,
      time_accuracy: accuracy,
      time_range_minutes: accuracy === 'approx' ? (p.timeRange || 60) : null,
      day_part: accuracy === 'part_of_day' ? (p.dayPart || 'morning') : null,
      user_key: getUserKey(),
    };
  }

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(''); setResult(null); setLoading(true);
    try {
      let response;
      if (selected === 'sky') {
        const c = homeCoords(person);
        const body = { user_key: getUserKey(), latitude: c.lat, longitude: c.lon };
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
      } else if (selected === 'transit_reading') {
        response = await fetch(`${API}/transit/reading`, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ birth_data: await personPayload(person) }),
        });
      } else if (selected === 'period_reading') {
        response = await fetch(`${API}/period/reading`, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ birth_data: await personPayload(person), period: periodReading, user_key: getUserKey() }),
        });
      } else if (selected === 'now') {
        const c0 = homeCoords(person);
        const body = { latitude: c0.lat, longitude: c0.lon, user_key: getUserKey() };
        response = await fetch(`${API}/now`, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
        });
      } else if (selected === 'natal') {
        response = await fetch(`${API}/natal`, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(await personPayload(person)),
        });
      } else if (selected === 'biorhythm') {
        // Биоритмам нужна только дата рождения: циклы считаются от неё
        const m = /^(\d{2})\.(\d{2})\.(\d{4})$/.exec(person.date || '');
        if (!m) throw new Error('Укажите дату рождения в формате ДД.ММ.ГГГГ.');
        response = await fetch(`${API}/biorhythm`, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            day: parseInt(m[1]), month: parseInt(m[2]), year: parseInt(m[3]),
            timezone: (person.place && person.place.timezone) || person.tzName || 'Europe/Moscow',
            user_key: getUserKey(),
          }),
        });
      } else if (selected === 'numbers' || selected === 'matrix') {
        // Числа и матрица считаются по дате рождения — время и место не нужны
        const m = /^(\d{2})\.(\d{2})\.(\d{4})$/.exec(person.date || '');
        if (!m) throw new Error('Укажите дату рождения в формате ДД.ММ.ГГГГ.');
        const body = {
          day: parseInt(m[1]), month: parseInt(m[2]), year: parseInt(m[3]),
          user_key: getUserKey(),
        };
        if (selected === 'numbers' && person.fio && person.fio.trim()) {
          body.name = person.fio.trim();
        }
        response = await fetch(`${API}/${selected}`, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
        });
      } else {
        // период: day / week / month
        response = await fetch(`${API}/forecast`, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ birth_data: await personPayload(person), period: selected, kind, user_key: getUserKey() }),
        });
      }
      if (!response.ok) throw new Error(`Ошибка сервера (${response.status})`);
      const data = await response.json();
      setResult(data);
      saveResult(selected, data);
      // Адрес меняем после успеха: «назад» вернёт к форме, «вперёд» — к результату.
      go({ view: 'result', section: selected });
    } catch (err) {
      setError(err.message);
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

  useEffect(() => {
    // Переход по кнопкам браузера и F5: приводим экран к адресу.
    function applyRoute() {
      const next = parseRoute();
      // Неизвестный раздел в адресе — возвращаем на список вариантов.
      if (next.section && !OPTIONS.some((o) => o.id === next.section)) {
        go({ view: 'home' }, { replace: true });
        return;
      }
      if (next.view === 'result') {
        const stored = loadResult(next.section);
        if (!stored) {
          // Результата в этой сессии нет — показываем форму раздела.
          go({ view: 'form', section: next.section }, { replace: true });
          return;
        }
        setResult(stored);
        setError('');
      } else if (next.view === 'home') {
        setResult(null);
      } else if (next.view === 'history') {
        setResult(null);
        loadHistory();
      } else {
        setResult(null);
      }
      setRoute(next);
    }
    applyRoute();
    window.addEventListener('hashchange', applyRoute);
    window.addEventListener('popstate', applyRoute);
    return () => {
      window.removeEventListener('hashchange', applyRoute);
      window.removeEventListener('popstate', applyRoute);
    };
  }, []);

  useEffect(() => { loadHistory(); }, []);

  // Введённые данные переживают перезагрузку страницы.
  useEffect(() => {
    savePerson({ kind, person, person2, periodReading });
  }, [kind, person, person2, periodReading]);

  /** Подзаголовок карточки: что именно посчитано. */
  // Подзаголовок натальной карты: дата, время расчёта и оговорка, если время неизвестно.
  function natalSubtitle() {
    if (!result) return '';
    const parts = [];
    const dt = result.chart_data && result.chart_data.datetime_local;
    if (dt) parts.push(String(dt).slice(0, 10).split('-').reverse().join('.'));
    if (result.time_resolved) parts.push(`расчёт на ${result.time_resolved}`);
    else parts.push('время рождения не указано');
    return parts.join(' · ');
  }

  function resultSubtitle() {
    if (!result) return '';
    const parts = [];
    if (result.datetime_local) {
      const d = String(result.datetime_local).slice(0, 16).replace('T', ' ');
      parts.push(d);
    }
    if (result.houses_system) {
      parts.push(result.houses_system === 'equal' ? 'равные дома' : 'дома Плацидуса');
    }
    if (result.time_known === false) parts.push('время рождения не указано');
    return parts.join(' · ');
  }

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
        <div className="App-header no-print">
          <h1>Гороскоп</h1>
          <p>Астрологические расчёты на реальных положениях планет – простым языком.</p>
        </div>
        {!selected && !showHistory && (
          <HomeTiles
            onSelect={(id) => { setError(''); go({ view: 'form', section: id }); }}
            onHistory={() => go({ view: 'history' })}
          />
        )}

        {selected && (
          <form onSubmit={handleSubmit} className="card">
            <div className="back-row">
              <button type="button" className="link-btn" onClick={() => { setError(''); go({ view: 'home' }); }}>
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

            {option && option.needs === 'period_reading' && (
              <>
                <PersonFields person={person} onChange={setPerson} />
                <div className="field-label" style={{ marginTop: '1rem' }}>Период</div>
                <div className="mode-group">
                  {[['week', 'Неделя'], ['month', 'Месяц']].map(([id, title]) => (
                    <label key={id} className={periodReading === id ? 'selected' : ''}>
                      <input type="radio" checked={periodReading === id}
                        onChange={() => setPeriodReading(id)} />
                      {title}
                    </label>
                  ))}
                </div>
              </>
            )}

            {option && (option.needs === 'numbers' || option.needs === 'matrix'
              || option.needs === 'biorhythm') && (
              <DateOnlyFields
                person={person}
                onChange={setPerson}
                withName={option.needs === 'numbers'}
              />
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

        {result && selected === 'numbers' && (
          <ResultCard
            className="print-section"
            title="Числа"
            subtitle={result.birth_date}
            footer="Числа считаются строго по методике, без ИИ — результат не меняется от запроса к запросу"
          >
            <NumbersView data={result} />
          </ResultCard>
        )}

        {result && selected === 'matrix' && (
          <ResultCard
            className="print-section"
            title="Матрица судьбы"
            subtitle={result.birth_date}
            footer="Методик матрицы несколько; здесь показан расчёт по трём исходным арканам"
          >
            <MatrixView data={result} />
          </ResultCard>
        )}

        {result && selected === 'biorhythm' && result.cycles && (
          <ResultCard
            className="print-section"
            title="Биоритмы"
            subtitle={`${result.birth_date} → ${result.target_date}`}
            actions={
              <>
                <button type="button" className="link-btn" onClick={() => window.print()}>
                  Печать
                </button>
              </>
            }
            footer="Биоритмы считаются строго по формуле, без ИИ — результат не меняется от запроса к запросу"
          >
            <BiorhythmView data={result} />
          </ResultCard>
        )}

        {result && selected === 'transit_reading' && result.text && (
          <ResultCard
            className="print-section"
            title="Транзиты на сегодня"
            subtitle={result.sun_sign ? `Солнце ${result.sun_sign} · аспектов ${result.items_count}` : ''}
            actions={
              <button type="button" className="link-btn" onClick={() => window.print()}>Печать</button>
            }
            footer="Темы дня собраны из готовых описаний без нейросети — результат не меняется в течение дня"
          >
            {result.mood && <p className="reading-head">{result.mood}</p>}
            {result.items && result.items.length > 0 ? (
              <ul className="reading-list">
                {result.items.map((it, i) => (
                  <li key={i}>
                    <b>{it.transit_planet} {it.aspect} {it.natal_planet}</b> (орб {it.orb}°)
                    <div className="reading-list-note">{it.text}</div>
                  </li>
                ))}
              </ul>
            ) : (
              <p>Значимых аспектов к вашей карте сегодня нет — день не задевает важных точек.</p>
            )}
          </ResultCard>
        )}

        {result && selected === 'period_reading' && result.text && (
          <ResultCard
            className="print-section"
            title={result.label}
            subtitle={`${result.period} — ${result.end} · аспектов ${result.items_count}`}
            actions={
              <button type="button" className="link-btn" onClick={() => window.print()}>Печать</button>
            }
            footer="Период описан по транзитам без нейросети — результат не меняется задним числом"
          >
            {result.touched && result.touched.length > 0 && (
              <p className="reading-head">
                Задеты ваши точки: <b>{result.touched.join(', ')}</b>
              </p>
            )}
            <ul className="reading-list">
              {(result.items || []).map((it, i) => (
                <li key={i}>
                  <b>{it.transit_planet} {it.aspect} {it.natal_planet}</b>
                  <div className="reading-list-note">{it.text}</div>
                </li>
              ))}
            </ul>
          </ResultCard>
        )}

        {result && selected === 'now' && result.text && (
          <ResultCard
            className="print-section"
            title="Сегодня"
            subtitle={[result.sun_sign && `Солнце ${result.sun_sign}`, result.moon_sign && `Луна ${result.moon_sign}`,
              result.moon_phase && result.moon_phase.name].filter(Boolean).join(' · ')}
            actions={
              <button type="button" className="link-btn" onClick={() => window.print()}>
                Печать
              </button>
            }
            footer="Текст собран из готовых описаний без нейросети — результат не меняется в течение дня"
          >
            <p className="reading-head"><b>{result.head}.</b> {result.lead}.</p>
            <div className="result-text">
              {String(result.body).split(/\n{2,}/).map((p, i) => <p key={i}>{p}</p>)}
            </div>
            {result.link_text && (
              <p className="reading-link"><b>Солнце и Луна.</b> {result.link_text}</p>
            )}
            <dl className="reading-facts">
              <div><dt>Сильная сторона дня</dt><dd>{result.strength}</dd></div>
              <div><dt>Что мешает</dt><dd>{result.risk}</dd></div>
              <div><dt>Совет</dt><dd>{result.advice}</dd></div>
            </dl>
            <details className="reading-planets">
              <summary>Положения планет</summary>
              <ul>
                {(result.planets || []).map((p) => (
                  <li key={p.name}>{p.name}: {p.position}{p.retrograde ? ' (ретро)' : ''}</li>
                ))}
              </ul>
            </details>
          </ResultCard>
        )}

        {result && selected === 'natal' && result.sections && (
          <ResultCard
            className="print-section"
            title="Личная натальная карта"
            subtitle={natalSubtitle()}
            actions={
              <>
                <button type="button" className="pdf-btn"
                  onClick={() => savePdf({ svg: result.svg, text: result.text, title: 'Личная натальная карта' })}>
                  Сохранить в PDF
                </button>
                <button type="button" className="link-btn" onClick={() => window.print()}>
                  Печать
                </button>
                <button type="button" className="link-btn"
                  onClick={async () => {
                    const r = await fetch(`${API}/reading/plain`, {
                      method: 'POST', headers: { 'Content-Type': 'application/json' },
                      body: JSON.stringify(await personPayload(person)),
                    });
                    const d = await r.json();
                    await navigator.clipboard.writeText(d.text || '');
                  }}>
                  Скопировать текст
                </button>
              </>
            }
            footer="Карта и текст собраны без нейросети — результат не меняется от запроса к запросу"
          >
            <ChartHotspots svg={result.svg} cards={result.cards || {}} title="Натальная карта" />
            <ReadingView data={result} />
          </ResultCard>
        )}

        {result && result.description && selected !== 'numbers' && selected !== 'matrix' && selected !== 'natal' && (
          <ResultCard
            className="print-section"
            title={option ? option.title : 'Гороскоп'}
            subtitle={resultSubtitle()}
            actions={
              <>
                <button type="button" className="pdf-btn"
                  onClick={() => savePdf({ svg: result.svg, text: tidy(result.description), title: option ? option.title : 'Гороскоп' })}>
                  Сохранить в PDF
                </button>
                <button type="button" className="link-btn" onClick={() => window.print()}>
                  Печать
                </button>
              </>
            }
            footer="Толкование носит развлекательный характер и не является предсказанием"
          >
            <ChartHotspots svg={result.svg} cards={result.cards || {}} title={option ? option.title : 'Натальная карта'} />
            <ResultText text={tidy(result.description)} />
          </ResultCard>
        )}

        {showHistory && !selected && (
          <div className="card">
            <div className="back-row">
              <button type="button" className="link-btn" onClick={() => go({ view: 'home' })}>← Все варианты</button>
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
