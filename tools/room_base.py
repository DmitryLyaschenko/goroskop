"""Схема-основа для image-to-image: чистая планировка без подписей и размеров.
Генератор должен понять геометрию, а не читать текст."""
import math

W, D = 445, 310
SC = 4.0
M = 20
WALL = 25

# Палитра — тёплая, чтобы генератор наследовал цвета
FLOOR = "#d8cbb2"
WALL_C = "#2a2a2a"
SOFA = "#b89f80"
STOR = "#d9c9ae"
TVUNIT = "#cdbb9c"
TV = "#1a1a1a"
FRIDGE = "#eae5dc"
TABLE = "#b08c5c"
CHAIR = "#a07d4f"
RUG = "#c4b89c"


def make():
    imgW = int(W * SC) + M * 2
    imgH = int(D * SC) + M * 2
    o = []

    def px(cm):
        return M + cm * SC

    def rect(x, y, w, h, fill, stroke="none", sw=0, op=1, rx=0):
        o.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{fill}" '
                 f'stroke="{stroke}" stroke-width="{sw}" opacity="{op}" rx="{rx}"/>')

    def circ(x, y, r, fill, stroke="none", sw=0, op=1):
        o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{fill}" '
                 f'stroke="{stroke}" stroke-width="{sw}" opacity="{op}"/>')

    o.append(f'<rect width="{imgW}" height="{imgH}" fill="#ffffff"/>')
    rect(px(0), px(0), W * SC, D * SC, FLOOR)
    rect(px(105), px(115), 235 * SC, 165 * SC, RUG, "none", 0, 0.5, 5)

    t = WALL * SC
    for x, y, w, h in [
        (px(0) - t, px(0) - t, W * SC + 2 * t, t),
        (px(0) - t, px(D), W * SC + 2 * t, t),
        (px(0) - t, px(0), t, D * SC),
        (px(W), px(0), t, D * SC),
    ]:
        rect(x, y, w, h, WALL_C)

    # ---- проёмы (белые разрывы в стенах) ----
    # нижняя стена (A): дверь 15..95
    rect(px(15), px(D) - t, 80 * SC, t, "#ffffff")
    # правая стена (C): окно 55..180 + балкон 180..255 (единый блок)
    rect(px(W), px(55), t, 125 * SC, "#ffffff")
    rect(px(W), px(180), t, 75 * SC, "#ffffff")

    # ---- мебель: контуры с заливкой, БЕЗ подписей ----
    # диван 200x95 у нижней стены, 110..310
    rect(px(110), px(D) - 95 * SC, 200 * SC, 95 * SC, SOFA, "#8a7458", 2, 1, 6)
    rect(px(110), px(D) - 95 * SC, 200 * SC, 22 * SC, "#a89070", "none", 0, 0.9, 4)
    rect(px(110), px(D) - 95 * SC, 13 * SC, 95 * SC, "#a89070", "none", 0, 0.9, 4)
    rect(px(297), px(D) - 95 * SC, 13 * SC, 95 * SC, "#a89070", "none", 0, 0.9, 4)
    circ(px(170), px(D) - 72 * SC, 10 * SC, "#b0a184", "none", 0, 0.9)
    circ(px(248), px(D) - 72 * SC, 10 * SC, "#b0a184", "none", 0, 0.9)

    # холодильник 60x65, 310..370 у нижней стены
    rect(px(370 - 60), px(D) - 65 * SC, 60 * SC, 65 * SC, FRIDGE, "#9aa0a6", 2, 1, 4)

    # стеллаж 180x45 у верхней стены (глухой), 0..180
    rect(px(0), px(0), 180 * SC, 45 * SC, STOR, "#8f8168", 2, 1, 3)
    # закрытые фасады 0..120
    rect(px(0), px(0), 120 * SC, 45 * SC, STOR, "#8f8168", 1.5, 1, 3)
    # открытые полки 120..180 — рейки
    for i in range(1, 3):
        o.append(f'<line x1="{px(120):.1f}" y1="{px(i * 15):.1f}" x2="{px(180):.1f}" '
                 f'y2="{px(i * 15):.1f}" stroke="#8f8168" stroke-width="1.2"/>')
    o.append(f'<line x1="{px(120):.1f}" y1="{px(0):.1f}" x2="{px(120):.1f}" '
             f'y2="{px(45):.1f}" stroke="#7a6c54" stroke-width="2"/>')

    # тумба ТВ 180..320 у верхней стены
    rect(px(180), px(0), 140 * SC, 45 * SC, TVUNIT, "#8f8168", 2, 1, 3)
    # телевизор 43" ~97 см — плоская панель на тумбе
    tvx = px(180 + (140 - 97) / 2)
    rect(tvx, px(9), 97 * SC, 4 * SC, TV, "none", 0, 1, 1)
    rect(px(180 + 70 - 8), px(13), 16 * SC, 6 * SC, TV, "none", 0, 0.85, 1)

    # круглый стол D=80 у окна + 3 стула
    tcx, tcy, tr = px(W - 105), px(118), 40 * SC
    circ(tcx, tcy, tr, TABLE, "#8a6c40", 2)
    for dx, dy in [(0, -1.6), (-1.3, 0.8), (0.6, 1.4)]:
        circ(tcx + dx * tr, tcy + dy * tr, 16, CHAIR, "#8a6c40", 1.6)

    # торшер в углу обеденной зоны (у окна, верхний правый)
    circ(px(W - 30), px(40), 14, "#a89a82", "#7a6c54", 1.4)

    # растения на подоконнике
    for yy in (72, 110, 150):
        circ(px(W - 16), px(yy), 9, "#7d9a63", "#55703f", 1)

    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{imgW}" height="{imgH}" '
           f'viewBox="0 0 {imgW} {imgH}">' + "\n".join(o) + "</svg>")
    return svg


if __name__ == "__main__":
    svg = make()
    p = "/root/.openclaw/workspace/incoming/room/render/base_plan.svg"
    open(p, "w").write(svg)
    print(p, len(svg))
