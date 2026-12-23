"""Etkileşimli grafikler: çizgi (bant/olay işaretli), yatay çubuk, biyokütle piramidi."""
from __future__ import annotations

import math

import pygame

from . import theme as T
from .gui import UI, fmt_num, text


def _nice(lo, hi):
    if hi <= lo:
        hi = lo + 1
    span = hi - lo
    step = 10 ** math.floor(math.log10(span / 4))
    for m in (1, 2, 2.5, 5, 10):
        if span / (step * m) <= 5:
            step *= m
            break
    return math.floor(lo / step) * step, math.ceil(hi / step) * step, step


def line_chart(ui: UI, rect, series, title="", unit="", source="Simülasyon çıktısı (model tahmini)",
               marker_x=None, events=(), log=False, ymin=None, x_label="yıl", fmt=None, legend=True,
               zero_line=False):
    """series: [{label, color, xs, ys, dashed?, lo?, hi?, width?}]"""
    surf = ui.surf
    rect = pygame.Rect(rect)
    fmt = fmt or (lambda v: fmt_num(v, 2))
    top = rect.y + (24 if title else 4)
    if title:
        text(surf, title, (rect.x, rect.y), 14, T.TEXT, bold=True)
        if unit:
            text(surf, unit, (rect.right, rect.y + 2), 12, T.MUTED, anchor="topright")
    bottom_pad = 34 if source else 20
    plot = pygame.Rect(rect.x + 52, top + 6, rect.w - 60, rect.bottom - top - 6 - bottom_pad)
    if legend and len(series) > 1:
        plot.h -= 16
    if log:
        series = [dict(s, ys=[(y if (y is not None and y > 0) else None) for y in s["ys"]]) for s in series]
    pts_all = [(x, y) for s in series for x, y in zip(s["xs"], s["ys"]) if y is not None]
    for s in series:
        for k in ("lo", "hi"):
            if s.get(k):
                pts_all += [(x, y) for x, y in zip(s["xs"], s[k]) if y is not None]
    pygame.draw.rect(surf, T.BG2, plot, border_radius=6)
    if not pts_all:
        text(surf, "Veri yok", plot.center, 13, T.DIM, anchor="center")
        return
    xs = [p[0] for p in pts_all]
    ys = [p[1] for p in pts_all]
    x0, x1 = min(xs), max(xs)
    if x1 - x0 < 1:
        x1 = x0 + 1
    tr = (lambda v: math.log10(max(v, 1e-9))) if log else (lambda v: v)
    ylo = min(tr(y) for y in ys)
    yhi = max(tr(y) for y in ys)
    if ymin is not None and not log:
        ylo = min(ylo, ymin)
    if yhi - ylo < 1e-9:
        yhi = ylo + (abs(ylo) * 0.1 + 1)
    if not log:
        pad = (yhi - ylo) * 0.08
        ylo, yhi, step = _nice(ylo - (pad if ymin is None else 0), yhi + pad)
        ticks = []
        v = ylo
        while v <= yhi + 1e-9:
            ticks.append(v)
            v += step
    else:
        ylo, yhi = math.floor(ylo), math.ceil(yhi + 1e-9)
        ticks = list(range(int(ylo), int(yhi) + 1))

    def px(x):
        return plot.x + (x - x0) / (x1 - x0) * plot.w

    def py(y):
        return plot.bottom - (tr(y) - ylo) / (yhi - ylo) * plot.h

    for tv in ticks:
        yy = plot.bottom - (tv - ylo) / (yhi - ylo) * plot.h
        pygame.draw.line(surf, (24, 38, 62), (plot.x, yy), (plot.right, yy))
        lab = (fmt_num(10 ** tv) if tv >= 0 else f"{10 ** tv:g}".replace(".", ",")) if log else fmt(tv)
        text(surf, lab, (plot.x - 6, yy), 11, T.DIM, anchor="midright")
    if zero_line and ylo < 0 < yhi:
        yy = py(0)
        pygame.draw.line(surf, T.MUTED, (plot.x, yy), (plot.right, yy))
    # x ekseni
    lo_t, hi_t, st = _nice(x0, x1)
    v = lo_t
    while v <= hi_t:
        if x0 <= v <= x1:
            xx = px(v)
            text(surf, f"{v:g}", (xx, plot.bottom + 3), 11, T.DIM, anchor="midtop")
        v += st
    text(surf, x_label, (plot.right, plot.bottom + 3), 11, T.DIM, anchor="topright")

    for ex, ecol in events:
        if x0 <= ex <= x1:
            xx = px(ex)
            pygame.draw.line(surf, ecol, (xx, plot.y), (xx, plot.bottom), 1)
            pygame.draw.polygon(surf, ecol, [(xx - 4, plot.y), (xx + 4, plot.y), (xx, plot.y + 6)])

    old_clip = surf.get_clip()
    surf.set_clip(plot.inflate(2, 2).clip(old_clip) if old_clip else plot.inflate(2, 2))
    for s in series:
        col = s["color"]
        if s.get("lo") and s.get("hi"):
            poly_top = [(px(x), py(y)) for x, y in zip(s["xs"], s["hi"]) if y is not None]
            poly_bot = [(px(x), py(y)) for x, y in zip(s["xs"], s["lo"]) if y is not None]
            if len(poly_top) > 1:
                band = pygame.Surface(plot.size, pygame.SRCALPHA)
                pts = [(x - plot.x, y - plot.y) for x, y in poly_top + poly_bot[::-1]]
                pygame.draw.polygon(band, (*col, 45), pts)
                surf.blit(band, plot.topleft)
        if s.get("area"):
            pts = [(px(x), py(y)) for x, y in zip(s["xs"], s["ys"]) if y is not None]
            if len(pts) > 1:
                band = pygame.Surface(plot.size, pygame.SRCALPHA)
                p2 = [(x - plot.x, y - plot.y) for x, y in pts]
                p2 = p2 + [(p2[-1][0], plot.h), (p2[0][0], plot.h)]
                pygame.draw.polygon(band, (*col, 40), p2)
                surf.blit(band, plot.topleft)
        seg = []
        for x, y in zip(s["xs"], s["ys"]):
            if y is None:
                if len(seg) > 1:
                    _poly(surf, col, seg, s.get("dashed"), s.get("width", 2))
                seg = []
            else:
                seg.append((px(x), py(y)))
        if len(seg) > 1:
            _poly(surf, col, seg, s.get("dashed"), s.get("width", 2))
        elif len(seg) == 1:
            pygame.draw.circle(surf, col, seg[0], 3)
    surf.set_clip(old_clip)

    if marker_x is not None and x0 <= marker_x <= x1:
        xx = px(marker_x)
        pygame.draw.line(surf, T.YELLOW, (xx, plot.y), (xx, plot.bottom), 1)

    # ipucu
    if ui.hover(plot):
        mx = ui.mouse[0]
        xv = x0 + (mx - plot.x) / plot.w * (x1 - x0)
        pygame.draw.line(surf, (90, 110, 140), (mx, plot.y), (mx, plot.bottom))
        lines = [f"Yıl {xv:.0f}"]
        for s in series:
            best, bd = None, 1e18
            for x, y in zip(s["xs"], s["ys"]):
                if y is not None and abs(x - xv) < bd:
                    best, bd = y, abs(x - xv)
            if best is not None:
                lines.append(f"{s['label']}: {fmt(best)} {unit}".strip())
                pygame.draw.circle(surf, s["color"], (mx, py(best)), 3)
        ui.tooltip("\n".join(lines))

    ly = plot.bottom + 18
    if legend and len(series) > 1:
        lx = plot.x
        for s in series:
            pygame.draw.line(surf, s["color"], (lx, ly + 7), (lx + 14, ly + 7), 3)
            r = text(surf, s["label"], (lx + 18, ly), 11, T.MUTED)
            lx = r.right + 14
            if lx > plot.right - 60:
                break
        ly += 16
    if source:
        text(surf, "Kaynak: " + source, (rect.x, rect.bottom - 14), 11, T.DIM, max_w=rect.w)


def _poly(surf, col, pts, dashed, width):
    if not dashed:
        pygame.draw.lines(surf, col, False, pts, width)
        return
    acc = 0.0
    on = True
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        seg = math.hypot(xb - xa, yb - ya)
        if seg == 0:
            continue
        t = 0.0
        while t < seg:
            step = min(6 - acc, seg - t)
            if on:
                pygame.draw.line(surf, col, (xa + (xb - xa) * t / seg, ya + (yb - ya) * t / seg),
                                 (xa + (xb - xa) * (t + step) / seg, ya + (yb - ya) * (t + step) / seg), width)
            t += step
            acc += step
            if acc >= 6:
                acc = 0
                on = not on


def diverging_bars(ui: UI, rect, items, title="", source="Simülasyon çıktısı (model tahmini)", limit=3.0):
    """items: [(etiket, log2 oran, renk, (lo, hi) | None)] — 0'ın solu azalma, sağı artış."""
    surf = ui.surf
    rect = pygame.Rect(rect)
    if title:
        text(surf, title, (rect.x, rect.y), 14, T.TEXT, bold=True)
    top = rect.y + (26 if title else 0)
    label_w = 190
    plot = pygame.Rect(rect.x + label_w, top, rect.w - label_w - 10, rect.bottom - top - 22)
    n = max(len(items), 1)
    rh = min(24, plot.h / n)
    cx = plot.centerx
    pygame.draw.line(surf, T.MUTED, (cx, plot.y), (cx, plot.y + rh * len(items)))
    for i, (lab, v, col, rng) in enumerate(items):
        y = plot.y + i * rh
        r = pygame.Rect(rect.x, y, rect.w, rh)
        text(surf, lab, (plot.x - 8, y + rh / 2), 12, T.TEXT, anchor="midright", max_w=label_w - 10)
        vv = max(-limit, min(limit, v)) if math.isfinite(v) else (limit if v > 0 else -limit)
        w = vv / limit * plot.w / 2
        br = pygame.Rect(min(cx, cx + w), y + 3, abs(w), rh - 6)
        pygame.draw.rect(surf, col, br, border_radius=3)
        if rng:
            lo, hi = [max(-limit, min(limit, q)) for q in rng]
            xl, xh = cx + lo / limit * plot.w / 2, cx + hi / limit * plot.w / 2
            pygame.draw.line(surf, T.TEXT, (xl, y + rh / 2), (xh, y + rh / 2), 1)
            pygame.draw.line(surf, T.TEXT, (xl, y + 5), (xl, y + rh - 5), 1)
            pygame.draw.line(surf, T.TEXT, (xh, y + 5), (xh, y + rh - 5), 1)
        if ui.hover(r):
            pct = (2 ** v - 1) * 100 if math.isfinite(v) else float("inf")
            msg = f"{lab}: deney/kontrol = {2 ** v:.2f}× ({pct:+.0f}%)" if math.isfinite(v) else f"{lab}: yalnız deneyde var"
            if rng:
                msg += f"\nBelirsizlik aralığı: {2 ** rng[0]:.2f}× – {2 ** rng[1]:.2f}×"
            ui.tooltip(msg)
    yb = plot.y + rh * len(items) + 4
    text(surf, "← azaldı", (cx - 6, yb), 11, T.RED, anchor="topright")
    text(surf, "arttı →", (cx + 6, yb), 11, T.GREEN)
    text(surf, f"(logaritmik; kenarlar = {2**limit:.0f}× / {2**-limit:.2f}×)", (plot.right, yb), 11, T.DIM,
         anchor="topright")
    if source:
        text(surf, "Kaynak: " + source, (rect.x, rect.bottom - 14), 11, T.DIM)


def pyramid(ui: UI, rect, levels, title="Biyokütle piramidi", compare=None):
    """levels: [(etiket, değer, renk)] alttan üste. compare: aynı sırada kontrol değerleri."""
    surf = ui.surf
    rect = pygame.Rect(rect)
    text(surf, title, (rect.x, rect.y), 14, T.TEXT, bold=True)
    top = rect.y + 26
    n = len(levels)
    h = (rect.bottom - top - 18) / max(n, 1)
    vals = [max(v, 1e-9) for _, v, _ in levels] + ([max(c, 1e-9) for c in compare] if compare else [])
    lmax = math.log10(max(vals))
    lmin = math.log10(min(vals)) - 0.5
    for i, (lab, v, col) in enumerate(levels):
        y = rect.bottom - 18 - (i + 1) * h
        f = (math.log10(max(v, 1e-9)) - lmin) / max(lmax - lmin, 1e-9)
        w = max(6, f * (rect.w - 20))
        r = pygame.Rect(rect.centerx - w / 2, y + 3, w, h - 6)
        pygame.draw.rect(surf, col, r, border_radius=4)
        if compare:
            fc = (math.log10(max(compare[i], 1e-9)) - lmin) / max(lmax - lmin, 1e-9)
            wc = max(6, fc * (rect.w - 20))
            rc = pygame.Rect(rect.centerx - wc / 2, y + 3, wc, h - 6)
            pygame.draw.rect(surf, T.CONTROL, rc, 1, border_radius=4)
        text(surf, f"{lab}  {fmt_num(v)} kg/km²", (rect.centerx, y + h / 2), 12, (10, 16, 28) if w > 220 else T.TEXT,
             anchor="center")
        if ui.hover(r):
            msg = f"{lab}: {fmt_num(v)} kg/km²"
            if compare:
                msg += f"\nKontrol (A): {fmt_num(compare[i])} kg/km²"
            ui.tooltip(msg)
    text(surf, "Logaritmik genişlik · çerçeve = kontrol ekosistemi (A)", (rect.x, rect.bottom - 14), 11, T.DIM)


def bar_chart(ui: UI, rect, items, title="", unit="", source="", color=T.BLUE, x_label=""):
    """items: [(x etiketi/değeri, sayı)] — dikey çubuklar (ör. yıllara göre kayıt sayısı)."""
    surf = ui.surf
    rect = pygame.Rect(rect)
    if title:
        text(surf, title, (rect.x, rect.y), 14, T.TEXT, bold=True)
        if unit:
            text(surf, unit, (rect.right, rect.y + 2), 12, T.MUTED, anchor="topright")
    top = rect.y + (24 if title else 4)
    plot = pygame.Rect(rect.x + 52, top + 6, rect.w - 60, rect.bottom - top - 6 - (34 if source else 20))
    pygame.draw.rect(surf, T.BG2, plot, border_radius=6)
    if not items:
        text(surf, "Veri yok", plot.center, 13, T.DIM, anchor="center")
        return
    vmax = max(c for _, c in items) or 1
    lo, hi, step = _nice(0, vmax)
    v = lo
    while v <= hi + 1e-9:
        yy = plot.bottom - (v - lo) / (hi - lo) * plot.h
        pygame.draw.line(surf, (24, 38, 62), (plot.x, yy), (plot.right, yy))
        text(surf, fmt_num(v), (plot.x - 6, yy), 11, T.DIM, anchor="midright")
        v += step
    n = len(items)
    bw = plot.w / n
    label_every = max(1, int(n / 10))
    for i, (x, c) in enumerate(items):
        h = c / (hi - lo) * plot.h
        r = pygame.Rect(plot.x + i * bw + 1, plot.bottom - h, max(1, bw - 2), h)
        hov = ui.hover(pygame.Rect(plot.x + i * bw, plot.y, bw, plot.h))
        pygame.draw.rect(surf, T.mix(color, (255, 255, 255), 0.3) if hov else color, r)
        if i % label_every == 0:
            text(surf, str(x), (r.centerx, plot.bottom + 3), 11, T.DIM, anchor="midtop")
        if hov:
            ui.tooltip(f"{x}: {fmt_num(c)} {unit}".strip())
    if x_label:
        text(surf, x_label, (plot.right, plot.bottom + 3), 11, T.DIM, anchor="topright")
    if source:
        text(surf, "Kaynak: " + source, (rect.x, rect.bottom - 14), 11, T.DIM, max_w=rect.w)


def hbars(ui: UI, rect, items, color=T.TEAL, unit=""):
    """items: [(etiket, sayı)] — yatay oran çubukları."""
    surf = ui.surf
    rect = pygame.Rect(rect)
    tot = sum(c for _, c in items) or 1
    rh = 20
    for i, (lab, c) in enumerate(items):
        y = rect.y + i * rh
        if y + rh > rect.bottom:
            break
        text(surf, lab, (rect.x, y + 2), 12, T.TEXT, max_w=rect.w * 0.40)
        bx = rect.x + rect.w * 0.42
        bwid = rect.w * 0.24
        pygame.draw.rect(surf, T.BG2, (bx, y + 5, bwid, 9), border_radius=4)
        pygame.draw.rect(surf, color, (bx, y + 5, max(2, bwid * c / tot), 9), border_radius=4)
        text(surf, f"{fmt_num(c)} (%{c / tot * 100:.0f})", (rect.right, y + 2), 11, T.MUTED, anchor="topright")
