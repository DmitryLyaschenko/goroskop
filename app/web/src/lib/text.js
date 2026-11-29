// Обработка текста разбора: нормализация разметки от LLM.

function tidy(text) {
  return String(text || '').replace(/\u2014/g, '\u2013');
}

export { tidy };
