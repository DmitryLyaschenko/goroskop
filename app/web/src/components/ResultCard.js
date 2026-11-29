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
