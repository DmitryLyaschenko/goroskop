import React from 'react';

/**
 * Единая карточка результата — один визуальный контейнер для всех режимов.
 *
 * Используется в вебе; в боте и приложении те же блоки должны выглядеть
 * так же (заголовок → схемы → таблицы → текст → подпись).
 */
export default function ResultCard({
  title,
  subtitle,
  children,
  footer,
  actions,
  className = '',
}) {
  return (
    <article className={`result-card ${className}`.trim()}>
      {(title || subtitle) && (
        <header className="result-card-head">
          {title && <h2 className="result-card-title">{title}</h2>}
          {subtitle && <p className="result-card-sub">{subtitle}</p>}
        </header>
      )}

      <div className="result-card-body">{children}</div>

      {(actions || footer) && (
        <footer className="result-card-foot">
          {actions && <div className="result-card-actions no-print">{actions}</div>}
          {footer && <p className="result-card-meta">{footer}</p>}
        </footer>
      )}
    </article>
  );
}

/**
 * Схема натальной карты. Сервер отдаёт SVG строкой в двух видах:
 * либо готовый текст `<svg …>`, либо base64. Поддерживаем оба.
 */
export function ChartImage({ svg, alt = 'Натальная карта' }) {
  if (!svg) return null;
  const isRaw = String(svg).trim().startsWith('<svg');
  const src = isRaw
    ? `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`
    : `data:image/svg+xml;base64,${svg}`;

  return (
    <figure className="chart-figure">
      <img src={src} alt={alt} loading="lazy" />
    </figure>
  );
}

/**
 * Текст разбора. Абзацы разделяются пустой строкой — LLM отдаёт именно так.
 * Первый абзац выделяется как лид, если он короткий (вводная фраза).
 */
export function ResultText({ text }) {
  if (!text) return null;
  const paragraphs = String(text)
    .split(/\n{2,}/)
    .map((p) => p.trim())
    .filter(Boolean);

  return (
    <div className="result-text">
      {paragraphs.map((p, i) => (
        <p key={i} className={i === 0 && p.length < 220 ? 'lead' : undefined}>
          {p}
        </p>
      ))}
    </div>
  );
}
