import React, { useCallback, useEffect, useRef, useState } from 'react';

/**
 * Карта с подсказками.
 *
 * SVG приходит строкой, внутри — невидимые зоны `.hit` с data-key:
 *   Планета_Знак_Дом · Планета_Знак · ASC_Знак · MC_Знак
 *
 * Картинка вставляется как inline SVG, а не через <img>: иначе
 * к нажатиям внутри не подобраться. Клики ловим делегированием
 * на контейнере — так не зависит от того, когда SVG отрисовался.
 */

const API = '/goroskop/api';

// Планеты и точки, для которых текстов нет и не планируется:
// у Северного узла нет трактовки по знаку, у Южного — тоже.
const NO_CARD_MARKERS = ['Сев.узел', 'Юж.узел', 'Южный узел', 'Лилит', 'Хирон'];

// Серверный кеш: одну карточку за сессию тянем один раз.
const cache = new Map();

async function fetchCard(key) {
  if (cache.has(key)) return cache.get(key);
  const r = await fetch(`${API}/card?key=${encodeURIComponent(key)}`);
  if (!r.ok) throw new Error('no-card');
  const data = await r.json();
  cache.set(key, data);
  return data;
}

export default function ChartHotspots({ svg, cards = {}, title }) {
  const boxRef = useRef(null);
  const [active, setActive] = useState(null); // { key, data, loading }
  const [pos, setPos] = useState(null); // { left, top, side } — где показать поповер
  const hoverTimer = useRef(null);
  const popRef = useRef(null);

  // Вставляем SVG как разметку. Строка приходит с нашего же сервера,
  // тегов script/style в ней нет — проверяем это здесь же.
  const html = String(svg || '').replace(/<\s*(script|foreignObject)/gi, '&lt;$1');

  // Показ карточки по ключу: сначала ищем готовую в ответе /natal,
  // иначе — запрос /api/card. Объявлено до обработчиков, потому что
  // они замыкаются на эту функцию.
  const requestRef = useRef(null); // координаты последнего события

  const showByKey = useCallback(async (key) => {
    if (!key) return;
    // Узел и другие точки без текста не открываем: на сервере карточки нет,
    // а показывать «текста пока нет» — значит обещать то, чего не будет.
    if (NO_CARD_MARKERS.some((m) => key.includes(m))) return;
    if (requestRef.current) setPos(requestRef.current);
    // Локальные карточки из ответа /natal уже содержат и знак, и дом
    // Локально лежат только карточки планет из ответа /natal.
    // Углы (ASC/MC) и связи (аспекты) ищем на сервере — там они есть,
    // но в ответе карты их нет, чтобы не гонять лишние килобайты.
    const canBeLocal = !key.startsWith('ASC_') && !key.startsWith('MC_') && !key.includes('|');
    const local = canBeLocal ? (cards[key] || cards[key.replace(/_\d+$/, '')]) : null;
    if (local) {
      setActive({ key, data: local, loading: false, isAspect: key.includes('|') });
      return;
    }
    const isAspect = key.includes('|') || key.includes('-');
    setActive({ key, data: null, loading: true, isAspect });
    try {
      const data = await fetchCard(key);
      setActive({ key, data, loading: false });
    } catch {
      setActive({ key, data: null, loading: false, missing: true });
    }
  }, [cards]);

  // Обработчики вешаем на сам SVG-узел после вставки.
  // React-onClick на контейнере ненадёжен: разметка из dangerousSetInnerHTML
  // живёт вне React-дерева, а браузеры по-разному ведут события для inline-SVG.
  // Плюс — регистрируем поиск зоны по координатам: если target не даёт
  // ближайший .hit (некоторые браузеры отдают сам <text> или <title>),
  // берём элемент под точкой через elementFromPoint.
  useEffect(() => {
    const box = boxRef.current;
    if (!box) return undefined;
    const svgEl = box.querySelector('svg');
    if (!svgEl) return undefined;

    const findHit = (ev) => {
      const t = ev.target;
      let hit = t && t.closest ? t.closest('.hit') : null;
      if (hit) return hit;
      // запасной путь: ищем зону под курсором
      if (typeof document.elementFromPoint !== 'function') return null;
      const els = document.elementsFromPoint
        ? document.elementsFromPoint(ev.clientX, ev.clientY)
        : [document.elementFromPoint(ev.clientX, ev.clientY)];
      for (const el of els) {
        if (el && el.classList && el.classList.contains('hit')) return el;
        if (el && el.closest) {
          const h = el.closest('.hit');
          if (h) return h;
        }
      }
      return null;
    };

    // Пересчёт позиции поповера: слева от курсора, но не за краем экрана
    const computePos = (ev) => {
      const box = boxRef.current;
      if (!box) return null;
      const r = box.getBoundingClientRect();
      const x = ev.clientX || r.left + r.width / 2;
      const y = ev.clientY || r.top + r.height / 2;
      return { x, y, boxRect: { left: r.left, top: r.top, width: r.width, height: r.height } };
    };

    const onClick = (ev) => {
      const hit = findHit(ev);
      const key = hit && hit.getAttribute('data-key');
      if (key) {
        requestRef.current = computePos(ev);
        showByKey(key);
      }
    };

    const onOver = (ev) => {
      const hit = findHit(ev);
      if (!hit) return;
      clearTimeout(hoverTimer.current);
      const key = hit.getAttribute('data-key');
      hoverTimer.current = setTimeout(() => {
        requestRef.current = computePos(ev);
        showByKey(key);
      }, 280);
    };

    const onOut = () => clearTimeout(hoverTimer.current);

    svgEl.addEventListener('click', onClick);
    svgEl.addEventListener('pointerdown', onClick);
    svgEl.addEventListener('mouseover', onOver);
    svgEl.addEventListener('mouseout', onOut);
    return () => {
      svgEl.removeEventListener('click', onClick);
      svgEl.removeEventListener('pointerdown', onClick);
      svgEl.removeEventListener('mouseover', onOver);
      svgEl.removeEventListener('mouseout', onOut);
    };
  }, [html, showByKey]);

  useEffect(() => () => clearTimeout(hoverTimer.current), []);

  // Пересчёт позиции: поповер висит у точки клика, но не вылезает за экран.
  // Считаем после рендера — размеры карточки зависят от содержимого.
  useEffect(() => {
    if (!active || !requestRef.current || !popRef.current) return;
    const p = requestRef.current;
    const pop = popRef.current;
    const w = pop.offsetWidth || 340;
    const h = pop.offsetHeight || 220;
    const gap = 16;
    const vw = window.innerWidth;
    const vh = window.innerHeight;

    let left = p.x + gap;
    let side = 'side';
    if (left + w > vw - 12) {
      // справа не помещается — ставим под курсором, по центру карты
      left = Math.max(12, Math.min(p.x - w / 2, vw - w - 12));
      side = 'below';
    }
    let top = side === 'below'
      ? p.boxRect.top + p.boxRect.height + 10
      : Math.min(Math.max(12, p.y - h / 2), vh - h - 12);
    // если снизу не помещается — поднимаем над курсором
    if (top + h > vh - 12) top = Math.max(12, vh - h - 12);

    setPos({ left, top, side });
  }, [active]);

  // Esc закрывает панель
  useEffect(() => {
    const onKey = (ev) => { if (ev.key === 'Escape') setActive(null); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const card = active?.data || null;

  return (
    <div className="chart-hotspots">
      <div
        ref={boxRef}
        className="chart-inline"
        // eslint-disable-next-line react/no-danger
        dangerouslySetInnerHTML={{ __html: html }}
      />

      <p className="chart-hint no-print">
        Нажмите на планету, Асцендент или MC в схеме — появится подсказка по этой точке
      </p>

      {active && (
        <div
          ref={popRef}
          className={`card-panel card-popover${card ? '' : ' is-empty'}${pos && pos.side === 'below' ? ' is-below' : ''}`}
          role="dialog"
          aria-live="polite"
          style={pos ? { left: `${pos.left}px`, top: `${pos.top}px` } : { visibility: 'hidden' }}
        >
          <div className="card-panel-head">
            <span className="card-panel-title">
              {card && card.planets
                ? `${card.planets[0]} — ${card.planets[1]}`
                : card
                  ? `${card.planet || card.angle || ''}${card.sign ? ' в ' + card.sign : ''}`
                  : 'Подсказка'}
            </span>
            <button type="button" className="card-panel-close"
              onClick={() => setActive(null)} aria-label="Закрыть">×</button>
          </div>

          {active.loading && <p className="card-panel-note">Открываю…</p>}

          {active.missing && (
            <p className="card-panel-note">
              Для этой точки подсказки нет.
            </p>
          )}

          {card && (
            <div className="card-panel-body">
              <p className="card-panel-head-line">{card.head}</p>
              <p className="card-panel-lead">{card.lead}</p>
              {String(card.body || '').split(/\n{2,}/).filter(Boolean).map((p, i) => (
                <p key={i}>{p}</p>
              ))}

              {card.planet_meaning && (
                <p className="card-panel-meta">Планета: {card.planet_meaning}</p>
              )}
              {card.angle_meaning && (
                <p className="card-panel-meta">Угол: {card.angle_meaning}</p>
              )}
              {card.aspect && (
                <p className="card-panel-meta">
                  Аспект: {card.aspect}{card.nature ? ` — ${card.nature}` : ''}
                </p>
              )}

              {card.house_card && (
                <div className="card-panel-house">
                  <p className="card-panel-house-title">
                    {card.house} дом — {card.house_meaning}
                  </p>
                  <p className="card-panel-head-line">{card.house_card.head}</p>
                  <p className="card-panel-lead">{card.house_card.lead}</p>
                  {String(card.house_card.body || '').split(/\n{2,}/).filter(Boolean).map((p, i) => (
                    <p key={i}>{p}</p>
                  ))}
                </div>
              )}

              <div className="card-panel-tags">
                {card.plus && <p className="card-tag plus">+ {card.plus}</p>}
                {card.minus && <p className="card-tag minus">− {card.minus}</p>}
              </div>
            </div>
          )}
        </div>
      )}

      {!active && title && <noscript>{title}</noscript>}
    </div>
  );
}
