"""FoodWebEngine görselleştirmesi: trofik düzeylere göre katmanlı, yönlü besin ağı diyagramı."""
from __future__ import annotations

import math

import numpy as np
import pygame

from . import theme as T
from .gui import UI, fmt_num, text


def layout(species, tl, dc, rect) -> dict[int, tuple[float, float]]:
    """Trofik düzey → dikey konum; kesişmeleri azaltmak için ağırlık merkezi sıralaması."""
    idx = [i for i, s in enumerate(species)]
    tl = np.asarray(tl)
    tmax = max(4.2, float(tl.max()) + 0.3)
    # katmanlara böl
    rows: dict[int, list[int]] = {}
    for i in idx:
        s = species[i]
        if s.is_detritus or s.is_decomposer:
            key = 0
        elif s.is_producer:
            key = 1
        else:
            key = 1 + max(1, int(round((tl[i] - 1) * 2)))  # yarım trofik düzey çözünürlüğü
        rows.setdefault(key, []).append(i)
    keys = sorted(rows)
    pos: dict[int, tuple[float, float]] = {}
    ny = len(keys)
    for r, k in enumerate(keys):
        y = rect.bottom - 30 - r * (rect.h - 60) / max(ny - 1, 1)
        members = rows[k]
        if r > 0:
            def bary(i):
                prey = np.nonzero(dc[i] > 0.01)[0]
                xs = [pos[p][0] for p in prey if p in pos]
                return sum(xs) / len(xs) if xs else rect.centerx
            members.sort(key=bary)
        n = len(members)
        for c, i in enumerate(members):
            x = rect.x + 60 + (c + 0.5) * (rect.w - 120) / n
            pos[i] = (x, y)
    return pos


def arrow(surf, col, a, b, width=1, head=7, shrink_a=0, shrink_b=0):
    dx, dy = b[0] - a[0], b[1] - a[1]
    d = math.hypot(dx, dy)
    if d < 1:
        return
    ux, uy = dx / d, dy / d
    a2 = (a[0] + ux * shrink_a, a[1] + uy * shrink_a)
    b2 = (b[0] - ux * shrink_b, b[1] - uy * shrink_b)
    pygame.draw.line(surf, col, a2, b2, width)
    px, py = -uy, ux
    tip = b2
    pygame.draw.polygon(surf, col, [tip, (tip[0] - ux * head + px * head * 0.5, tip[1] - uy * head + py * head * 0.5),
                                    (tip[0] - ux * head - px * head * 0.5, tip[1] - uy * head - py * head * 0.5)])


def draw(ui: UI, rect, engine, fw: dict, selected: str | None, ratio_vs_control: dict | None,
         predicted: dict | None, ghost_removed=True) -> str | None:
    """Besin ağını çizer; tıklanan türün anahtarını döndürür."""
    surf = ui.surf
    rect = pygame.Rect(rect)
    species = engine.species
    dc, tl, q = fw["dc"], fw["tl"], fw["q"]
    present = engine.pop.present
    show = [i for i, s in enumerate(species) if present[i] or (ghost_removed and not s.is_detritus)]
    pos = layout(species, tl, engine.pop.dc0 if dc is None else np.maximum(dc, engine.pop.dc0), rect)
    sel = engine.index(selected) if selected else None
    prey_set, pred_set = set(), set()
    if sel is not None:
        prey_set = {int(i) for i in np.nonzero((dc[sel] > 1e-6) | (engine.pop.dc0[sel] > 1e-6))[0]}
        pred_set = {int(j) for j in np.nonzero((dc[:, sel] > 1e-6) | (engine.pop.dc0[:, sel] > 1e-6))[0]}

    # bağlantılar: avdan avcıya (enerji akışı yönü)
    flux = q if q is not None else np.zeros_like(dc)
    fmax = max(float(flux.max()), 1e-9)
    links = []
    n = len(species)
    for j in range(n):
        for i in range(n):
            if i == j:
                continue
            if dc[j, i] > 1e-4 or engine.pop.dc0[j, i] > 1e-4:
                links.append((i, j))
    for i, j in links:
        if i not in pos or j not in pos:
            continue
        a, b = pos[i], pos[j]
        f = flux[i, j] / fmax
        w = 1 if f < 0.02 else (2 if f < 0.2 else 3)
        dead = not (present[i] and present[j]) or engine.B[i] <= 0 or engine.B[j] <= 0
        if sel is not None:
            if j == sel:
                col = (90, 200, 120)          # seçilenin besini
            elif i == sel:
                col = (235, 95, 85)           # seçileni yiyen
            else:
                col = (40, 56, 84)
        else:
            col = T.mix((48, 70, 104), T.GREEN, min(1, f * 3))
        if dead:
            col = (60, 60, 70)
        arrow(surf, col, a, b, w, 7, 12, 16)

    clicked = None
    for i in show:
        if i not in pos:
            continue
        s = species[i]
        x, y = pos[i]
        b = engine.B[i]
        rad = 9 + min(10, max(0, math.log10(max(b, 1e-6)) * 2))
        col = T.GROUP_COLORS.get(s.group, T.MUTED)
        alive = present[i] and b > 0 and (fw["alive"][i] or s.is_detritus)
        if not alive:
            col = (70, 72, 84)
        ring = None
        if sel is not None:
            if i == sel:
                ring = T.YELLOW
            elif i in prey_set:
                ring = (90, 200, 120)
            elif i in pred_set:
                ring = (235, 95, 85)
            elif predicted and i in predicted and predicted[i][1] == "dolaylı":
                ring = T.ORANGE
        pygame.draw.circle(surf, col, (x, y), rad)
        if ring:
            pygame.draw.circle(surf, ring, (x, y), rad + 4, 3)
        if not alive and not s.is_detritus:
            pygame.draw.line(surf, T.RED, (x - rad, y - rad), (x + rad, y + rad), 2)
            pygame.draw.line(surf, T.RED, (x - rad, y + rad), (x + rad, y - rad), 2)
        label = s.name if len(s.name) < 22 else s.name[:20] + "…"
        text(surf, label, (x, y + rad + 3), 11, T.TEXT if alive else T.DIM, anchor="midtop")
        # değişim göstergesi
        mark = None
        if predicted and i in predicted and sel is not None and i != sel:
            e = predicted[i][0]
            if abs(e) > 0.005:
                mark = ("▲" if e > 0 else "▼", T.GREEN if e > 0 else T.RED)
        if ratio_vs_control and i in ratio_vs_control:
            r = ratio_vs_control[i]
            if r > 1.1:
                mark = ("▲", T.GREEN)
            elif r < 0.9:
                mark = ("▼", T.RED)
        if mark:
            text(surf, mark[0], (x + rad + 2, y - rad - 2), 13, mark[1], bold=True)
        hit = pygame.Rect(x - rad - 4, y - rad - 4, 2 * rad + 8, 2 * rad + 8)
        if ui.hover(hit):
            prey, preds = [], []
            for k in range(n):
                if dc[i, k] > 0.01:
                    prey.append(f"{species[k].name} (%{dc[i, k]*100:.0f})")
                if dc[k, i] > 0.01:
                    preds.append(species[k].name)
            tip = f"{s.name} — trofik düzey {tl[i]:.1f}\nBiyokütle: {fmt_num(b)} kg/km²"
            if prey:
                tip += "\nBesinleri: " + ", ".join(prey[:6])
            if preds:
                tip += "\nAvcıları: " + ", ".join(preds[:6])
            ui.tooltip(tip)
            ui.cursor_hand = True
        if ui.clicked(hit):
            clicked = s.key
    # trofik düzey ekseni
    text(surf, "Ayrıştırıcılar ve ölü madde", (rect.x + 6, rect.bottom - 16), 11, T.DIM)
    text(surf, "↑ Trofik düzey", (rect.x + 6, rect.y + 4), 11, T.DIM)
    return clicked
