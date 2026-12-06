"""Генератор плана комнаты 445x310 с расстановкой. Два стиля."""
import math

W, D = 445, 310
SC = 3.2          # px на см
M = 95            # поле под размерные линии
WALL = 25

PLANS = {
    "scan": {
        "name": "Скандинавский минимализм",
        "floor": "#e8e2d6", "floor_line": "#c9c1b1",
        "wall": "#5a5a5a",
        "sofa": "#c6ccd2", "sofa_edge": "#8f98a1",
        "storage_closed": "#f2f0ec", "storage_open": "#e6e2d9",
        "tv": "#3c3c3c", "console": "#efece6",
        "fridge": "#e9ecef",
        "table": "#e3d6bf", "chair": "#d6c8ae",
        "rug": "#dcd6c9",
        "accent": "#9aa8b4",
        "lamp": "#f5d98b",
        "torch": "#c9c9c9",
    },
    "warm": {
        "name": "Тёплый минимализм с акцентом",
        "floor": "#dcd0b8", "floor_line": "#bfae90",
        "wall": "#6b6055",
        "sofa": "#c9b49a",
        "sofa_edge": "#9c8871",
        "storage_closed": "#e8dcc8", "storage_open": "#d8c8ae",
        "tv": "#33302b", "console": "#e3d5bd",
        "fridge": "#e6e0d4",
        "table": "#c9a878", "chair": "#b89563",
        "rug": "#cbbfa6",
        "accent": "#8a9a5b",
        "lamp": "#f0c56b",
        "torch": "#b8a88a",
    },
}


def make_svg(style_key, draw_appliances=True):
    s = PLANS[style_key]
    imgW = int(W * SC) + M * 2
    imgH = int(D * SC) + M * 2
    o = []

    def px(cm):
        return M + cm * SC

    def rect(x, y, w, h, fill, stroke="none", sw=0, op=1, rx=0):
        o.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
                 f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}" opacity="{op}" rx="{rx}"/>')

    def circ(x, y, r, fill, stroke="none", sw=0, op=1):
        o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{fill}" '
                 f'stroke="{stroke}" stroke-width="{sw}" opacity="{op}"/>')

    def txt(x, y, t, size=12, anchor="middle", fill="#3a3a3a", weight="normal", style="normal", rot=None):
        r = f' transform="rotate({rot} {x:.1f} {y:.1f})"' if rot is not None else ""
        o.append(f'<text x="{x:.1f}" y="{y:.1f}" font-family="DejaVu Sans,Arial,sans-serif" '
                 f'font-size="{size}" text-anchor="{anchor}" fill="{fill}" '
                 f'font-weight="{weight}" font-style="{style}"{r}>{t}</text>')

    def line(x1, y1, x2, y2, stroke="#888", sw=1, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ''
        o.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                 f'stroke="{stroke}" stroke-width="{sw}"{d}/>')

    # ---------- координатная система ----------
    # X: 0 = левый край (угол A+D), растёт вправо до 445 (угол B+C у окна)
    # Y: 0 = стена B (глухая, с хранением), растёт вниз до 310 (ст��на A с дверью)
    # Стена C (с балконом) — правая, X=445. Стена D — левая, X=0.

    o.append(f'<rect width="{imgW}" height="{imgH}" fill="#ffffff"/>')
    txt(imgW / 2, 34, s["name"].upper(), 19, "middle", "#222", "bold")
    txt(imgW / 2, 56, "комната 445 × 310 см · 13,79 м² · потолок 270 см", 12, "middle", "#777")

    # пол
    rect(px(0), px(0), W * SC, D * SC, s["floor"])
    # линии ламината (горизонтальные)
    y = 0
    while y < D:
        line(px(0), px(y), px(W), px(y), s["floor_line"], 0.4)
        y += 20

    # ковёр в зоне отдыха
    rect(px(105), px(120), 230 * SC, 160 * SC, s["rug"], s["floor_line"], 1, 0.55, 6)

    # ---------- стены ----------
    t = WALL * SC
    rect(px(0) - t, px(0) - t, W * SC + 2 * t, t, s["wall"])          # B верх
    rect(px(0) - t, px(D), W * SC + 2 * t, t, s["wall"])              # A низ
    rect(px(0) - t, px(0), t, D * SC, s["wall"])                      # D левая
    rect(px(W), px(0), t, D * SC, s["wall"])                          # C правая

    # ---------- проёмы ----------
    # A (низ): дверь 15..95
    dx1, dx2 = px(15), px(95)
    rect(dx1, px(D) - t, dx2 - dx1, t, "#ffffff")
    r = dx2 - dx1
    o.append(f'<path d="M {dx1:.1f} {px(D):.1f} A {r:.1f} {r:.1f} 0 0 1 {dx1:.1f} {px(D)-r:.1f}" '
             f'fill="none" stroke="#b3543f" stroke-width="1.1" stroke-dasharray="4 3"/>')
    txt((dx1 + dx2) / 2, px(D) + t + 15, "ДВЕРЬ 80", 10, "middle", "#b3543f", "bold")

    # C (правая): окно 55..180, балконная дверь 180..255
    wy1, wy2 = px(55), px(180)
    rect(px(W), wy1, t, wy2 - wy1, "#a8d3ee")
    line(px(W), wy1, px(W) + t, wy1, "#3d86b0", 2)
    line(px(W), wy2, px(W) + t, wy2, "#3d86b0", 2)
    line(px(W) + t / 2, wy1, px(W) + t / 2, wy2, "#3d86b0", 1.2)

    by1, by2 = px(180), px(255)
    rect(px(W), by1, t, by2 - by1, "#dfeef7")
    line(px(W), by1, px(W) + t, by1, "#3d86b0", 2)
    line(px(W), by2, px(W) + t, by2, "#3d86b0", 2)
    # открывание балконной двери внутрь
    rb = by2 - by1
    o.append(f'<path d="M {px(W):.1f} {by2:.1f} A {rb:.1f} {rb:.1f} 0 0 0 {px(W)-rb:.1f} {by2:.1f}" '
             f'fill="none" stroke="#3d86b0" stroke-width="1.1" stroke-dasharray="4 3"/>')

    txt(px(W) + t + 10, (wy1 + wy2) / 2, "ОКНО 125", 11, "start", "#2c6f96", "bold")
    txt(px(W) + t + 8, (wy1 + wy2) / 2 + 13, "h=150 · подок. 85", 8.5, "start", "#2c6f96")
    txt(px(W) + t + 10, (by1 + by2) / 2, "БАЛКОН. ДВЕРЬ 75", 10, "start", "#2c6f96", "bold")
    txt(px(W) + t + 8, (by1 + by2) / 2 + 13, "h=225", 8.5, "start", "#2c6f96")

    # ---------- ДИВАН 200x95 у стены A ----------
    sx, sy, sw_, sh = px(110), px(D) - 95 * SC, 200 * SC, 95 * SC
    rect(sx, sy, sw_, sh, s["sofa"], s["sofa_edge"], 1.8, 1, 4)
    rect(sx + 6, sy + 6, sw_ - 12, sh * 0.26, s["sofa_edge"], "none", 0, 0.35, 3)  # спинка
    # подлокотники
    rect(sx, sy, 11 * SC, sh, s["sofa_edge"], "none", 0, 0.5, 3)
    rect(sx + sw_ - 11 * SC, sy, 11 * SC, sh, s["sofa_edge"], "none", 0, 0.5, 3)
    txt(sx + sw_ / 2, sy + sh * 0.55, "ДИВАН", 13, "middle", "#3f4449", "bold")
    txt(sx + sw_ / 2, sy + sh * 0.55 + 14, "раскладной 200 × 95", 9.5, "middle", "#545b62")
    txt(sx + sw_ / 2, sy + sh * 0.55 + 26, "еврокнижка", 9, "middle", "#6a7178")
    # подушки
    circ(sx + sw_ * 0.28, sy + sh * 0.3, 11, s["accent"], "none", 0, 0.75)
    circ(sx + sw_ * 0.72, sy + sh * 0.3, 11, s["accent"], "none", 0, 0.6)

    # ---------- ХОЛОДИЛЬНИК 60x65, угол A+C ----------
    fx, fy = px(385), px(D) - 65 * SC
    rect(fx, fy, 60 * SC, 65 * SC, s["fridge"], "#96a0a8", 1.8, 1, 3)
    line(fx, fy + 65 * SC * 0.62, fx + 60 * SC, fy + 65 * SC * 0.62, "#96a0a8", 1.2)
    txt(fx + 30 * SC, fy + 22 * SC, "ХОЛОДИЛЬНИК", 9, "middle", "#42505a", "bold")
    txt(fx + 30 * SC, fy + 34 * SC, "60 × 65", 8.5, "middle", "#5d6a74")

    # ---------- ХРАНЕНИЕ 180x45 + ТУМБА 140 ----------
    # хранение 0..180 по стене B (сверху), глубина 45 вниз
    hx, hy = px(0), px(0)
    rect(hx, hy, 180 * SC, 45 * SC, s["storage_closed"], "#9c9486", 1.8, 1, 2)
    # закрытая часть 0..120
    rect(hx, hy, 120 * SC, 45 * SC, s["storage_closed"], "#9c9486", 1.4, 1, 2)
    # открытая часть 120..180
    rect(hx + 120 * SC, hy, 60 * SC, 45 * SC, s["storage_open"], "#9c9486", 1.4, 1, 2)
    for i in (1, 2):
        line(hx + 120 * SC, hy + i * 15 * SC, hx + 180 * SC, hy + i * 15 * SC, "#b3a894", 0.9)
    # дверцы закрытой части
    for i in (1, 2, 3):
        line(hx + i * 30 * SC, hy, hx + i * 30 * SC, hy + 45 * SC, "#b3a894", 0.9)
    txt(hx + 60 * SC, hy + 25 * SC, "ШКАФ 120", 11.5, "middle", "#4a4439", "bold")
    txt(hx + 60 * SC, hy + 37 * SC, "закрытые фасады", 8.5, "middle", "#6d6759")
    txt(hx + 150 * SC, hy + 20 * SC, "СТЕЛЛАЖ 60", 9.5, "middle", "#4a4439", "bold")
    txt(hx + 150 * SC, hy + 31 * SC, "открытые полки", 7.5, "middle", "#6d6759")

    # тумба 180..320
    cx, cy_ = px(180), px(0)
    rect(cx, cy_, 140 * SC, 45 * SC, s["console"], "#9c9486", 1.8, 1, 2)
    # ТВ на тумбе
    tvw, tvh = 97 * SC, 12 * SC
    tvx = cx + (140 * SC - tvw) / 2
    rect(tvx, cy_ + 8 * SC, tvw, tvh, s["tv"], "none", 0, 1, 1)
    txt(cx + 70 * SC, cy_ + 8 * SC + tvh + 12, "ТВ 43\"", 10.5, "middle", "#2a2a2a", "bold")
    txt(cx + 70 * SC, cy_ + 38 * SC, "ТУМБА 140", 9.5, "middle", "#4a4439", "bold")

    # картины на глухой стене над тумбой (декор)
    for i, (ox, w_, h_) in enumerate([(-42, 26, 34), (0, 34, 46), (42, 26, 34)]):
        rect(cx + 70 * SC + ox * SC - w_ * SC / 2, cy_ - 6 * SC, w_ * SC, 4 * SC,
             s["accent"], "none", 0, 0.85)

    # ---------- СТОЛ D=80 + 3 стула, у окна ----------
    tcx, tcy = px(W - 105), px(120)
    tr = 40 * SC
    circ(tcx, tcy, tr, s["table"], "#a08a63", 2)
    circ(tcx, tcy, tr * 0.55, "#ffffff", s["table"], 0.8, 0.5)
    txt(tcx, tcy - 2, "СТОЛ", 11, "middle", "#6b573a", "bold")
    txt(tcx, tcy + 11, "D=80", 9, "middle", "#7a6644")
    # стулья: у стены C (правее), выше, ниже
    chair_pos = [(0, -1.55), (-1.25, 0.75), (0.55, 1.35)]
    for dx, dy in chair_pos:
        ax = tcx + dx * tr
        ay = tcy + dy * tr
        circ(ax, ay, 15, s["chair"], "#a08a63", 1.4, 1)

    # ---------- ТОРШЕР в углу D+C-стороне (обеденная зона) ----------
    # угол у окна со стороны глухой стены D (X=0? нет - угол D+C это X=0,Y=0)
    # Обеденная зона у окна (правая стена). Торшер ставим у стены D, ближе к окну
    thx, thy = px(W - 28), px(38)
    circ(thx, thy, 15, s["torch"], "#8a8578", 1.4)
    circ(thx, thy, 8, s["lamp"], "none", 0, 0.95)
    txt(thx, thy + 30, "ТОРШЕР", 8.5, "middle", "#5f584b", "bold")

    # ---------- растения на подоконнике ----------
    for yy, rr, cc in ((72, 8, "#6f8f5c"), (110, 10, "#7d9a63"), (150, 7, "#5f8150")):
        circ(px(W - 16), px(yy), rr, cc, "#4e6b42", 1, 0.95)
    txt(px(W - 16), px(172), "РАСТЕНИЯ", 7, "middle", "#4e6b42", "bold")

    # ---------- СВЕТ ----------
    # люстра строго по центру комнаты
    lx, ly = px(W / 2), px(D / 2)
    o.append(f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="{38 * SC:.1f}" fill="{s["lamp"]}" opacity="0.16"/>')
    circ(lx, ly, 11, s["lamp"], "#b89a4e", 1.6)
    txt(lx, ly + 3.5, "Л", 10, "middle", "#7a6626", "bold")
    txt(lx, ly - 20, "ЛЮСТРА", 9.5, "middle", "#8e7a2e", "bold")

    # бра над диваном, одно, у двери (левый край дивана)
    bx, by = px(128), px(D) - 95 * SC - 6
    o.append(f'<circle cx="{bx:.1f}" cy="{by:.1f}" r="{22 * SC:.1f}" fill="{s["lamp"]}" opacity="0.2"/>')
    circ(bx, by, 7, s["lamp"], "#b89a4e", 1.4)
    txt(bx + 4, by + 30, "БРА", 9, "middle", "#8e7a2e", "bold")

    # ---------- размерные линии ----------
    line(px(0), px(0) - t - 20, px(W), px(0) - t - 20, "#aaa")
    txt(px(W / 2), px(0) - t - 26, "445 см", 11, "middle", "#666")
    lx2 = px(W) + t + 58
    line(lx2, px(0), lx2, px(D), "#aaa")
    txt(lx2 + 13, px(D / 2), "310 см", 11, "middle", "#666", rot=90)

    # подписи стен
    txt(px(W / 2), px(D) + t + 32, "стена A — межкомнатная дверь (диван, холодильник)", 9.5, "middle", "#8a8a8a")
    txt(px(W / 2), px(0) - t - 44, "стена B — глухая (хранение, телевизор)", 9.5, "middle", "#8a8a8a")
    txt(px(0) - t - 22, px(D / 2), "D", 11, "middle", "#8a8a8a", "bold", rot=90)
    txt(px(W) + t + 8, px(D / 2) + 74, "C", 11, "middle", "#8a8a8a", "bold")

    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{imgW}" height="{imgH}" '
           f'viewBox="0 0 {imgW} {imgH}">' + "\n".join(o) + "</svg>")
    return svg, imgW, imgH


if __name__ == "__main__":
    import sys
    for key in ("scan", "warm"):
        svg, w, h = make_svg(key)
        path = f"/root/.openclaw/workspace/incoming/room/plan_{key}.svg"
        open(path, "w").write(svg)
        print(path, w, h, len(svg), "байт")
