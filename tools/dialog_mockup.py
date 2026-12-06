"""Макет диалога «Время рождения» — SVG, три состояния формы + плашка."""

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


def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


class Panel:
    def __init__(self, x, y, w, title):
        self.x, self.y, self.w = x, y, w
        self.o = []
        self.o.append(f'<rect x="{x}" y="{y}" width="{w}" height="0" fill="{CARD}" stroke="{LINE}" rx="10"/>')
        self.o.append(
            f'<text x="{x+20}" y="{y+28}" font-family="{F}" font-size="13" fill="{ACCENT}" '
            f'font-weight="bold">{esc(title)}</text>')

    def text(self, dx, dy, s, size=13, fill=INK, bold=False, italic=False, maxw=None):
        w = ' font-weight="bold"' if bold else ''
        it = ' font-style="italic"' if italic else ''
        self.o.append(
            f'<text x="{self.x+dx}" y="{self.y+dy}" font-family="{F}" font-size="{size}" '
            f'fill="{fill}"{w}{it}>{esc(s)}</text>')

    def radio(self, dx, dy, r, label, sub=None, sel=False, label_size=13, sub_size=11):
        cx, cy = self.x + dx, self.y + dy
        stroke = ACCENT if sel else "#b9b3a5"
        fill = ACCENT if sel else "#ffffff"
        self.o.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
        if sel:
            self.o.append(f'<circle cx="{cx}" cy="{cy}" r="{r*0.42}" fill="#ffffff"/>')
        weight = ' font-weight="bold"' if sel else ''
        self.o.append(
            f'<text x="{cx+r+10}" y="{cy+4}" font-family="{F}" font-size="{label_size}" '
            f'fill="{INK}"{weight}>{esc(label)}</text>')
        if sub:
            self.o.append(
                f'<text x="{cx+r+10}" y="{cy+22}" font-family="{F}" font-size="{sub_size}" '
                f'fill="{MUTED}">{esc(sub)}</text>')

    def chip(self, dx, dy, label, w, sel=False):
        x, y = self.x + dx, self.y + dy
        fill = ACCENT_BG if sel else "#ffffff"
        stroke = ACCENT if sel else LINE
        self.o.append(f'<rect x="{x}" y="{y}" width="{w}" height="30" rx="15" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>')
        weight = ' font-weight="bold"' if sel else ''
        self.o.append(
            f'<text x="{x+w/2}" y="{y+20}" font-family="{F}" font-size="12" text-anchor="middle" '
            f'fill="{INK}"{weight}>{esc(label)}</text>')

    def field(self, dx, dy, label, w=110, value=""):
        x, y = self.x + dx, self.y + dy
        self.o.append(f'<text x="{x}" y="{y}" font-family="{F}" font-size="11" fill="{MUTED}">{esc(label)}</text>')
        self.o.append(f'<rect x="{x}" y="{y+8}" width="{w}" height="34" rx="6" fill="#ffffff" stroke="{LINE}"/>')
        self.o.append(
            f'<text x="{x+12}" y="{y+31}" font-family="{F}" font-size="14" fill="{INK}">{esc(value)}</text>')

    def svg(self, h):
        self.o[0] = f'<rect x="{self.x}" y="{self.y}" width="{self.w}" height="{h}" fill="{CARD}" stroke="{LINE}" rx="10"/>'
        self.o.append(f'<line x1="{self.x+16}" y1="{self.y+40}" x2="{self.x+self.w-16}" y2="{self.y+40}" stroke="{LINE}"/>')
        return "\n".join(self.o)


def build():
    o = []
    H = 1080
    o.append(f'<rect width="{W}" height="{H}" fill="{BG}"/>')
    o.append(f'<text x="40" y="52" font-family="{F}" font-size="22" font-weight="bold" fill="{INK}">'
             f'Время рождения: как это будет выглядеть</text>')
    o.append(f'<text x="40" y="78" font-family="{F}" font-size="13" fill="{MUTED}">'
             f'Три состояния формы и предупреждение в самом разборе</text>')

    PW = 700
    # ---- Панель 1: ничего не выбрано ----
    p1 = Panel(40, 110, PW, "1. Человек только открыл форму")
    y = 100
    p1.text(20, y + 40, "Время рождения", 16, INK, True)
    p1.text(20, y + 62, "От времени зависят не все темы. Ниже видно, что изменится.", 12, MUTED, italic=True)
    p1.radio(28, y + 100, 9, "Знаю точное время")
    p1.text(47, y + 122, "Есть в свидетельстве о рождении, медкарте или записях родителей.", 11, MUTED)
    p1.radio(28, y + 160, 9, "Знаю приблизительно")
    p1.text(47, y + 182, "Помню час, но не минуты. Посчитаем по середине и предупредим.", 11, MUTED)
    p1.radio(28, y + 220, 9, "Знаю только время суток")
    p1.text(47, y + 242, "Разбор будет без описания впечатления о вас.", 11, MUTED)
    p1.radio(28, y + 280, 9, "Не знаю совсем")
    p1.text(47, y + 302, "Остальные тринадцать тем от времени не зависят.", 11, MUTED)
    # подсказка
    p1.text(20, y + 352, "▸ Где посмотреть точное время рождения", 12, ACCENT)
    o.append(p1.svg(420))

    # ---- Панель 2: выбрано приблизительно ----
    p2 = Panel(40, 560, PW, "2. Выбрано «знаю приблизительно»")
    y = 0
    p2.text(20, 74, "Время рождения", 16, INK, True)
    p2.radio(28, 110, 9, "Знаю точное время", sel=False)
    p2.radio(28, 150, 9, "Знаю приблизительно", sel=True)
    # поле времени
    p2.field(47, 180, "Время, которое помните", 130, "09.00")
    p2.text(20, 258, "Насколько приблизительно?", 12, MUTED)
    p2.chip(20, 272, "± 30 минут", 110)
    p2.chip(142, 272, "± 1 час", 96, sel=True)
    p2.chip(250, 272, "± 2 часа", 96)
    p2.text(20, 332, "Разбор посчитаем на 09.00. Если ошиблись на час — предупредим.", 11, MUTED, italic=True)
    o.append(p2.svg(380))

    # ---- Панель 3: предупреждение в разборе ----
    p3 = Panel(780, 560, PW, "3. Плашка над разбором")
    x0, y0 = 800, 620
    o.append(f'<rect x="{x0}" y="{y0}" width="660" height="150" rx="8" fill="{WARN_BG}" stroke="{WARN_LINE}"/>')
    o.append(f'<text x="{x0+20}" y="{y0+30}" font-family="{F}" font-size="13" font-weight="bold" fill="#7a5c17">'
             f'Время рождения указано приблизительно</text>')
    lines = [
        "Разбор посчитан на 09.00. При 08.00 ваш Асцендент был бы Рак,",
        "при 10.00 — Лев. Если настоящее время ближе к краю диапазона,",
        "впечатление, которое вы производите на других, может быть другим.",
    ]
    for i, ln in enumerate(lines):
        o.append(f'<text x="{x0+20}" y="{y0+56+i*21}" font-family="{F}" font-size="12" fill="#5c4a1c">{esc(ln)}</text>')

    y0 = 800
    o.append(f'<rect x="{x0}" y="{y0}" width="660" height="110" rx="8" fill="{WARN_BG}" stroke="{WARN_LINE}"/>')
    o.append(f'<text x="{x0+20}" y="{y0+30}" font-family="{F}" font-size="13" font-weight="bold" fill="#7a5c17">'
             f'Время рождения не указано</text>')
    lines2 = [
        "Разбор не включает впечатление, которое вы производите на других:",
        "без времени эта часть невозможна. Остальные тринадцать тем",
        "посчитаны полностью.",
    ]
    for i, ln in enumerate(lines2):
        o.append(f'<text x="{x0+20}" y="{y0+56+i*21}" font-family="{F}" font-size="12" fill="#5c4a1c">{esc(ln)}</text>')

    # ---- Панель 4: только время суток ----
    p4 = Panel(780, 110, PW, "4. Выбрано «только время суток»")
    p4.text(20, 74, "Время рождения", 16, INK, True)
    p4.radio(28, 110, 9, "Знаю точное время", sel=False)
    p4.radio(28, 150, 9, "Знаю приблизительно", sel=False)
    p4.radio(28, 190, 9, "Знаю только время суток", sel=True)
    p4.text(20, 232, "Какая часть суток?", 12, MUTED)
    p4.chip(20, 246, "Ночь 0–6", 100)
    p4.chip(130, 246, "Утро 6–12", 100, sel=True)
    p4.chip(240, 246, "День 12–18", 106)
    p4.chip(356, 246, "Вечер 18–24", 106)
    p4.text(20, 306, "Видно, что при таком разбросе Асцендент меняется всегда.", 11, MUTED, italic=True)
    o.append(p4.svg(330))

    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
            f'viewBox="0 0 {W} {H}">' + "\n".join(o) + "</svg>")


if __name__ == "__main__":
    svg = build()
    p = "/root/.openclaw/workspace/incoming/goroskop/dialog_time.svg"
    import os
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w").write(svg)
    print(p, len(svg))
