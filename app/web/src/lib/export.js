// Экспорт: PNG (canvas) и PDF (jsPDF + встроенный шрифт).
// Логика перенесена из App.js без изменений.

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


export { svgToPng, savePdf };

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