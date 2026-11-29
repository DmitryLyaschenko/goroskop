import React, { useState, useEffect } from 'react';
import './index.css';

// ===== Справочник городов (офлайн) + Nominatim =====
const CITY_CACHE = {
  'москва': [55.7558, 37.6176, 'Europe/Moscow'],
  'санкт-петербург': [59.939, 30.316, 'Europe/Moscow'],
  'спб': [59.939, 30.316, 'Europe/Moscow'],
  'питер': [59.939, 30.316, 'Europe/Moscow'],
  'ленинград': [59.939, 30.316, 'Europe/Moscow'],
  'новосибирск': [55.0084, 82.9357, 'Asia/Novosibirsk'],
  'екатеринбург': [56.8389, 60.6057, 'Asia/Yekaterinburg'],
  'казань': [55.7963, 49.1088, 'Europe/Moscow'],
  'нижний новгород': [56.3269, 44.0059, 'Europe/Moscow'],
  'бирск': [55.4159, 55.5364, 'Asia/Yekaterinburg'],
  'минск': [53.9006, 27.5590, 'Europe/Minsk'],
  'киев': [50.4501, 30.5234, 'Europe/Kiev'],
  'алматы': [43.2220, 76.8512, 'Asia/Almaty'],
  'ташкент': [41.2995, 69.2401, 'Asia/Tashkent'],
  'тбилиси': [41.7151, 44.8271, 'Asia/Tbilisi'],
  'ереван': [40.1872, 44.5152, 'Asia/Yerevan'],
};

const TZ_BY_CC = { ru: 'Europe/Moscow', by: 'Europe/Minsk', ua: 'Europe/Kiev', kz: 'Asia/Almaty', uz: 'Asia/Tashkent', ge: 'Asia/Tbilisi', am: 'Asia/Yerevan', az: 'Asia/Baku' };

// ===== Варианты гороскопа =====
const OPTIONS = [
  { id: 'today',    title: 'Гороскоп на сегодня', desc: 'Что несёт текущий день',       needs: 'period', hasKind: true, group: 'period' },
  { id: 'tomorrow', title: 'Гороскоп на завтра',  desc: 'Что готовит завтрашний день',  needs: 'period', hasKind: true, group: 'period' },
  { id: 'week',     title: 'Гороскоп на неделю',  desc: 'Темы и события недели',        needs: 'period', hasKind: true, group: 'period' },
  { id: 'month',    title: 'Гороскоп на месяц',   desc: 'Ключевые влияния месяца',      needs: 'period', hasKind: true, group: 'period' },
  { id: 'sky',      title: 'Небо сегодня',        desc: 'Общий астрологический фон дня', needs: 'sky', group: 'extra' },
  { id: 'compat',   title: 'Совместимость',       desc: 'Разбор отношений двух людей',  needs: 'two', group: 'extra' },
  { id: 'natal',    title: 'Личная натальная карта', desc: 'Полный разбор личности',    needs: 'full', group: 'extra' },
];

const KINDS = [
  { id: 'общий',    title: 'Общий' },
  { id: 'любовный', title: 'Любовный' },
  { id: 'деловой',  title: 'Деловой' },
  { id: 'здоровье', title: 'Здоровье' },
];

// Варианты смещения GMT (целые часы) с основным городом
const GMT_CITIES = {
  '-12': 'о. Уэйк', '-11': 'Паго-Паго', '-10': 'Гонолулу', '-9': 'Анкоридж',
  '-8': 'Лос-Анджелес', '-7': 'Денвер', '-6': 'Чикаго', '-5': 'Нью-Йорк',
  '-4': 'Каракас', '-3': 'Сан-Паулу', '-2': 'Фернанду-ди-Норонья', '-1': 'Азорские о-ва',
  '0': 'Лондон', '1': 'Берлин', '2': 'Афины', '3': 'Москва', '4': 'Дубай',
  '5': 'Ташкент', '6': 'Астана', '7': 'Бангкок', '8': 'Пекин', '9': 'Токио',
  '10': 'Сидней', '11': 'Магадан', '12': 'Окленд', '13': 'Апиа', '14': 'Кирибати',
};
const GMT_OPTIONS = [];
for (let v = -12; v <= 14; v++) GMT_OPTIONS.push(v);

const API = '/goroskop/api';

// Ключ пользователя (для истории) – стабильный в localStorage
function getUserKey() {
  let k = localStorage.getItem('goroskop_user_key');
  if (!k) {
    k = 'web:' + (crypto.randomUUID ? crypto.randomUUID() : Date.now() + '-' + Math.random().toString(16).slice(2));
    localStorage.setItem('goroskop_user_key', k);
  }
  return k;
}

// GMT-смещение → IANA-пояс (знак в Etc/GMT инвертирован)
function gmtToTz(gmt) {
  if (gmt === '' || gmt === undefined || gmt === null) return null;
  const off = parseInt(gmt);
  if (isNaN(off)) return null;
  return 'Etc/GMT' + (off >= 0 ? '-' : '+') + Math.abs(off);
}

async function resolveCity(city) {
  const c = (city || '').trim().toLowerCase().replace('ё', 'е');
  if (CITY_CACHE[c]) return { lat: CITY_CACHE[c][0], lon: CITY_CACHE[c][1], tz: CITY_CACHE[c][2] };
  const r = await fetch(`https://nominatim.openstreetmap.org/search?format=json&limit=1&q=${encodeURIComponent(city)}`, { headers: { 'Accept-Language': 'ru' } });
  const arr = await r.json();
  if (!arr.length) throw new Error('Не удалось распознать город. Уточните название.');
  const cc = ((arr[0].address && arr[0].address.country_code) || 'ru').toLowerCase();
  return { lat: parseFloat(arr[0].lat), lon: parseFloat(arr[0].lon), tz: TZ_BY_CC[cc] || 'Europe/Moscow' };
}

function emptyPerson() {
  return { date: '', time: '', timeKnown: true, city: '', noCity: false, gmt: '3', gmtChosen: false, personalize: false };
}

// Маска даты: ДД.ММ.ГГГГ (пользователь вводит только цифры)
function maskDate(raw) {
  const d = (raw || '').replace(/\D/g, '').slice(0, 8);
  if (d.length <= 2) return d;
  if (d.length <= 4) return d.slice(0, 2) + '.' + d.slice(2);
  return d.slice(0, 2) + '.' + d.slice(2, 4) + '.' + d.slice(4);
}

// Маска времени: ЧЧ.ММ
function maskTime(raw) {
  const d = (raw || '').replace(/\D/g, '').slice(0, 4);
  if (d.length <= 2) return d;
  return d.slice(0, 2) + '.' + d.slice(2);
}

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

function tidy(text) {
  return String(text || '').replace(/\u2014/g, '\u2013');
}

// PDF: картинка карты + текст (со встроенным шрифтом с кириллицей)
async function savePdf({ svg, text, title }) {
  const { jsPDF } = await import('jspdf');
  const doc = new jsPDF({ unit: 'pt', format: 'a4' });

  // Встроенный шрифт PT Sans (SIL OFL 1.1 – кириллица, коммерческое использование разрешено)
  let fontOk = false;
  try {
    const fontB64 = await loadFontBase64('/goroskop/PTSans-Regular.ttf');
    doc.addFileToVFS('PTSans-Regular.ttf', fontB64);
    doc.addFont('PTSans-Regular.ttf', 'PTSans', 'normal');
    doc.setFont('PTSans', 'normal');
    fontOk = true;
  } catch (e) {
    // если шрифт не встал – сообщаем честно, а не выдаём «кракозябры» молча
    alert('Не удалось встроить шрифт для PDF: ' + e.message);
  }
  if (!fontOk) {
    alert('PDF будет с некорректной кириллицей: шрифт не загрузился. Обновите страницу (Ctrl+Shift+R) и попробуйте снова.');
  }

  const pageW = doc.internal.pageSize.getWidth();
  const pageH = doc.internal.pageSize.getHeight();
  const margin = 40;
  let y = margin;

  doc.setFontSize(16);
  doc.text(title || 'Гороскоп', margin, y + 6);
  y += 28;

  // Карта (SVG → PNG через canvas)
  if (svg) {
    try {
      const pngData = await svgToPng(svg, 900);
      const imgW = pageW - margin * 2;
      const imgH = imgW;
      if (y + imgH > pageH - margin) { doc.addPage(); y = margin; }
      doc.addImage(pngData, 'PNG', margin, y, imgW, imgH);
      y += imgH + 20;
    } catch (e) { /* без картинки */ }
  }

  // Текст: разбиваем на строки и по страницам
  doc.setFontSize(11);
  const maxW = pageW - margin * 2;
  const paragraphs = String(text || '').split('\n');
  for (const para of paragraphs) {
    const lines = doc.splitTextToSize(para || ' ', maxW);
    for (const line of lines) {
      if (y > pageH - margin) { doc.addPage(); y = margin; }
      doc.text(line, margin, y);
      y += 16;
    }
    y += 4;
  }

  doc.save('goroskop.pdf');
}

// Загрузка TTF как base64 (jsPDF требует base64 без data-префикса)
async function loadFontBase64(url) {
  const r = await fetch(url);
  const buf = await r.arrayBuffer();
  let binary = '';
  const bytes = new Uint8Array(buf);
  const chunk = 8192;
  for (let i = 0; i < bytes.length; i += chunk) {
    binary += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
  }
  return btoa(binary);
}

// SVG-строка → PNG dataURL (для встраивания в PDF)
function svgToPng(svg, targetSize = 900) {
  return new Promise((resolve, reject) => {
    try {
      const src = svg.trim().startsWith('<svg') ? svg : atob(svg);
      const blob = new Blob([src], { type: 'image/svg+xml;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const img = new Image();
      img.onload = () => {
        const canvas = document.createElement('canvas');
        canvas.width = targetSize;
        canvas.height = targetSize;
        const ctx = canvas.getContext('2d');
        ctx.fillStyle = '#0f1412';
        ctx.fillRect(0, 0, targetSize, targetSize);
        ctx.drawImage(img, 0, 0, targetSize, targetSize);
        URL.revokeObjectURL(url);
        resolve(canvas.toDataURL('image/png'));
      };
      img.onerror = (e) => { URL.revokeObjectURL(url); reject(e); };
      img.src = url;
    } catch (e) { reject(e); }
  });
}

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
