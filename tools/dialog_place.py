"""Макет диалога «Место рождения» — SVG, четыре состояния + плашки."""

W = 1520
F = "DejaVu Sans, Arial, sans-serif"

INK = "#1f2328"
MUTED = "#6b7280"
LINE = "#d8d3c8"
CARD = "#ffffff"
BG = "#f4f1ea"
ACCENT = "#8a6f3f"
ACCENT_BG = "#f7f1e3"
WARN_BG = "#fdf6e3"
WARN_LINE = "#e0c88a"
ERR = "#9b2c2c"


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Panel:
    def __init__(self, x, y, w, title):
        self.x, self.y, self.w = x, y, w
        self.o = [
            f'<rect x="{x}" y="{y}" width="{w}" height="0" fill="{CARD}" stroke="{LINE}" rx="10"/>',
            f'<text x="{x+20}" y="{y+28}" font-family="{F}" font-size="13" fill="{ACCENT}" '
            f'font-weight="bold">{esc(title)}</text>',
        ]

    def text(self, dx, dy, s, size=13, fill=INK, bold=False, italic=False):
        w = ' font-weight="bold"' if bold else ''
        it = ' font-style="italic"' if italic else ''
        self.o.append(
            f'<text x="{self.x+dx}" y="{self.y+dy}" font-family="{F}" font-size="{size}" '
            f'fill="{fill}"{w}{it}>{esc(s)}</text>')

    def field(self, dx, dy, label, w=240, value="", error=False):
        x, y = self.x + dx, self.y + dy
        self.o.append(f'<text x="{x}" y="{y}" font-family="{F}" font-size="11" fill="{MUTED}">{esc(label)}</text>')
        stroke = ERR if error else LINE
        self.o.append(f'<rect x="{x}" y="{y+8}" width="{w}" height="36" rx="6" fill="#ffffff" '
                      f'stroke="{stroke}" stroke-width="1.5"/>')
        self.o.append(f'<text x="{x+12}" y="{y+32}" font-family="{F}" font-size="14" fill="{INK}">{esc(value)}</text>')

    def option(self, dx, dy, w, h, title, sub_lines=(), badge=None, sel=False, disabled=False):
        """Карточка-вариант: заголовок, пояснение, метка справа."""
        x, y = self.x + dx, self.y + dy
        fill = ACCENT_BG if sel else "#ffffff"
        stroke = ACCENT if sel else LINE
        self.o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" '
                      f'stroke="{stroke}" stroke-width="{2 if sel else 1.5}"/>')
        tcol = MUTED if disabled else INK
        weight = ' font-weight="bold"' if sel else ''
        self.o.append(f'<text x="{x+18}" y="{y+26}" font-family="{F}" font-size="13.5" '
                      f'fill="{tcol}"{weight}>{esc(title)}</text>')
        if badge:
            bw = 7.2 * len(badge) + 18
            self.o.append(f'<rect x="{x+w-bw-14}" y="{y+12}" width="{bw}" height="22" rx="11" '
                          f'fill="#ffffff" stroke="{stroke}"/>')
            self.o.append(f'<text x="{x+w-14-bw/2}" y="{y+27}" font-family="{F}" font-size="11" '
                          f'text-anchor="middle" fill="{ACCENT}">{esc(badge)}</text>')
        for i, ln in enumerate(sub_lines):
            self.o.append(f'<text x="{x+18}" y="{y+48+i*17}" font-family="{F}" font-size="11.5" '
                          f'fill="{MUTED}">{esc(ln)}</text>')

    def button(self, dx, dy, label, w, primary=False):
        x, y = self.x + dx, self.y + dy
        fill = ACCENT if primary else "#ffffff"
        stroke = ACCENT if primary else LINE
        color = "#ffffff" if primary else INK
        self.o.append(f'<rect x="{x}" y="{y}" width="{w}" height="34" rx="8" fill="{fill}" '
                      f'stroke="{stroke}" stroke-width="1.2"/>')
        self.o.append(f'<text x="{x+w/2}" y="{y+22}" font-family="{F}" font-size="12" '
                      f'text-anchor="middle" fill="{color}">{esc(label)}</text>')

    def svg(self, h):
        self.o[0] = (f'<rect x="{self.x}" y="{self.y}" width="{self.w}" height="{h}" fill="{CARD}" '
                     f'stroke="{LINE}" rx="10"/>')
        self.o.append(f'<line x1="{self.x+16}" y1="{self.y+40}" x2="{self.x+self.w-16}" '
                      f'y2="{self.y+40}" stroke="{LINE}"/>')
        return "\n".join(self.o)


def warn(x, y, w, title, lines, height=None):
    o = []
    h = height or (52 + 21 * len(lines))
    o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{WARN_BG}" stroke="{WARN_LINE}"/>')
    o.append(f'<text x="{x+20}" y="{y+30}" font-family="{F}" font-size="13" font-weight="bold" '
             f'fill="#7a5c17">{esc(title)}</text>')
    for i, ln in enumerate(lines):
        o.append(f'<text x="{x+20}" y="{y+56+i*21}" font-family="{F}" font-size="12" '
                 f'fill="#5c4a1c">{esc(ln)}</text>')
    return "\n".join(o)


def build():
    o = []
    H = 1180
    o.append(f'<rect width="{W}" height="{H}" fill="{BG}"/>')
    o.append(f'<text x="40" y="50" font-family="{F}" font-size="22" font-weight="bold" fill="{INK}">'
             'Место рождения: что видит человек</text>')
    o.append(f'<text x="40" y="76" font-family="{F}" font-size="13" fill="{MUTED}">'
             'Два случая: название не распознано и место неизвестно</text>')

    PW = 700

    # ---------- 1. Город не найден ----------
    p1 = Panel(40, 108, PW, "1. Название не распознано (случай 1а)")
    p1.text(20, 78, "В каком населённом пункте Вы родились?", 15, INK, True)
    p1.field(20, 92, "", 300, "Питерр", error=True)
    p1.text(20, 164, "Город не найден", 14, ERR, True)
    p1.text(20, 186, "По запросу «Питерр» ничего не нашлось. Проверьте написание —", 12, INK)
    p1.text(20, 204, "возможно, в названии опечатка.", 12, INK)
    p1.button(20, 222, "Исправить название", 168, primary=True)
    p1.button(198, 222, "Выбрать из списка", 160)
    p1.button(368, 222, "Не знаю место рождения", 200)
    p1.text(20, 288, "Ничего не подставляется молча: пока место не выбрано, расчёт не идёт.", 11, MUTED, italic=True)
    o.append(p1.svg(320))

    # ---------- 2. Несколько совпадений ----------
    p2 = Panel(780, 108, PW, "2. Найдено несколько мест (случай 1б)")
    p2.text(20, 76, "Найдено несколько мест с таким названием", 15, INK, True)
    p2.text(20, 98, "Уточните, какое из них ваше. От места зависят дома и Асцендент,", 12, INK)
    p2.text(20, 116, "поэтому угадывать здесь нельзя.", 12, INK)
    p2.option(20, 134, 660, 62, "Ростов-на-Дону", ["Ростовская область, Россия"], badge="GMT+3")
    p2.option(20, 204, 660, 62, "Ростов Великий", ["Ярославская область, Россия"], badge="GMT+3")
    p2.option(20, 274, 660, 62, "Ростов", ["Сумская область, Украина"], badge="GMT+2")
    p2.text(20, 364, "Ни один не подходит →", 12, ACCENT)
    p2.text(20, 396, "Первый вариант из выдачи не выбирается автоматически.", 11, MUTED, italic=True)
    o.append(p2.svg(416))

    # ---------- 3. Не знаю место ----------
    p3 = Panel(40, 452, PW, "3. Место неизвестно (случай 2а)")
    p3.text(20, 76, "Место рождения", 15, INK, True)
    p3.o.append(f'<rect x="58" y="92" width="16" height="16" rx="3" fill="{ACCENT}" '
                f'stroke="{ACCENT}" stroke-width="2"/>')
    p3.o.append(f'<path d="M61 100 l3 4 l6 -8" stroke="#ffffff" stroke-width="2" fill="none"/>')
    p3.text(60, 104, "Не знаю, где родился(ась)", 13.5, INK, True)
    p3.text(40, 134, "Без места рождения нельзя определить, от какого часового пояса", 11.5, MUTED)
    p3.text(40, 152, "отсчитывать время. Выберите, что вам известно.", 11.5, MUTED)
    p3.option(20, 174, 660, 74, "Знаю страну или хотя бы область",
              ["Укажем часовой пояс по центру области. Планеты в знаках останутся",
               "верными, дома и Асцендент — приблизительными."], sel=True)
    p3.option(20, 258, 660, 74, "Не знаю совсем",
              ["Карта будет без домов и Асцендента: без места их не определить.",
               "Планеты в знаках верны, но Луна может оказаться в соседнем знаке."])
    o.append(p3.svg(348))

    # ---------- 4. Плашки ----------
    x0, y0 = 780, 552
    o.append(f'<text x="{x0}" y="{y0-14}" font-family="{F}" font-size="13" fill="{ACCENT}" '
             f'font-weight="bold">4. Плашки в самом разборе</text>')
    o.append(warn(x0, y0, 700, "Место рождения указано приблизительно", [
        "Разбор посчитан по центру области. Планеты в знаках верны.",
        "Дома и Асцендент могут быть неточны: они зависят от точной",
        "широты и долготы, а не только от часового пояса.",
    ]))
    o.append(warn(x0, y0 + 116, 700, "Место рождения не указано", [
        "Карта посчитана без домов и Асцендента: без места рождения",
        "их не определить. Планеты в знаках верны. Луна за сутки",
        "проходит 12–15 градусов, поэтому её знак может быть соседним —",
        "в разборе это отмечено отдельно.",
    ]))

    # ---------- 5. Выбор пояса и области ----------
    p5 = Panel(40, 836, 700, "5. Известна только область (случай 2б)")
    p5.text(20, 76, "Где примерно?", 15, INK, True)
    p5.option(20, 96, 660, 46, "GMT+3 — Москва, Ленинградская область")
    p5.option(20, 150, 660, 46, "GMT+5 — Екатеринбург, Свердловская область")
    p5.option(20, 204, 660, 46, "GMT+6 — Омск, Омская область")
    p5.text(20, 282, "Если помните город — укажите его, это точнее. Пояс по области", 11, MUTED, italic=True)
    p5.text(20, 300, "даёт правильные знаки планет, но дома могут сдвинуться.", 11, MUTED, italic=True)
    o.append(p5.svg(326))

    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
            f'viewBox="0 0 {W} {H}">' + "\n".join(o) + "</svg>")


if __name__ == "__main__":
    import os
    svg = build()
    p = "/root/.openclaw/workspace/incoming/goroskop/dialog_place.svg"
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w").write(svg)
    print(p, len(svg))
