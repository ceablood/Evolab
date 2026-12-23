"""UserInterfaceModule — hafif 'anlık mod' (immediate-mode) arayüz araç takımı."""
from __future__ import annotations

from collections import OrderedDict

import pygame

from . import theme as T

_text_cache: "OrderedDict[tuple, pygame.Surface]" = OrderedDict()


def render_text(text: str, size: int = 14, color=T.TEXT, bold: bool = False) -> pygame.Surface:
    key = (text, size, color, bold)
    s = _text_cache.get(key)
    if s is None:
        s = T.font(size, bold).render(text, True, color)
        _text_cache[key] = s
        if len(_text_cache) > 4000:
            _text_cache.popitem(last=False)
    else:
        _text_cache.move_to_end(key)
    return s


def text(surf, txt, pos, size=14, color=T.TEXT, bold=False, anchor="topleft", max_w=None) -> pygame.Rect:
    txt = str(txt)
    if max_w is not None:
        f = T.font(size, bold)
        if f.size(txt)[0] > max_w:
            while txt and f.size(txt + "…")[0] > max_w:
                txt = txt[:-1]
            txt += "…"
    s = render_text(txt, size, color, bold)
    r = s.get_rect(**{anchor: pos})
    surf.blit(s, r)
    return r


_wrap_cache: dict = {}


def wrap(txt: str, size: int, width: int, bold=False) -> list[str]:
    key = (txt, size, width, bold)
    if key in _wrap_cache:
        return _wrap_cache[key]
    f = T.font(size, bold)
    lines = []
    for para in str(txt).split("\n"):
        words = para.split(" ")
        line = ""
        for w in words:
            cand = (line + " " + w).strip()
            if f.size(cand)[0] <= width:
                line = cand
            else:
                if line:
                    lines.append(line)
                line = w
        lines.append(line)
    if len(_wrap_cache) > 2000:
        _wrap_cache.clear()
    _wrap_cache[key] = lines
    return lines


def paragraph(surf, txt, rect_or_pos, width, size=14, color=T.TEXT, line_h=None, bold=False) -> int:
    """Kaydırılmış metin çizer, kullanılan yüksekliği döndürür."""
    x, y = rect_or_pos[0], rect_or_pos[1]
    lh = line_h or int(size * 1.45)
    lines = wrap(txt, size, width, bold)
    for i, ln in enumerate(lines):
        text(surf, ln, (x, y + i * lh), size, color, bold)
    return len(lines) * lh


def panel(surf, rect, color=T.PANEL, radius=10, border=T.LINE):
    pygame.draw.rect(surf, color, rect, border_radius=radius)
    if border:
        pygame.draw.rect(surf, border, rect, 1, border_radius=radius)


def bar(surf, rect, frac, color=T.GREEN, bg=T.BG2):
    pygame.draw.rect(surf, bg, rect, border_radius=rect.h // 2)
    f = max(0.0, min(1.0, frac))
    if f > 0:
        r = pygame.Rect(rect.x, rect.y, max(rect.h, int(rect.w * f)), rect.h)
        pygame.draw.rect(surf, color, r, border_radius=rect.h // 2)


def chip(surf, txt, pos, color=T.PANEL3, fg=T.TEXT, size=12) -> pygame.Rect:
    s = render_text(txt, size, fg)
    r = pygame.Rect(pos[0], pos[1], s.get_width() + 14, s.get_height() + 4)
    pygame.draw.rect(surf, color, r, border_radius=r.h // 2)
    surf.blit(s, (r.x + 7, r.y + 2))
    return r


def fmt_num(x: float | None, digits=0) -> str:
    if x is None:
        return "—"
    ax = abs(x)
    if ax >= 1e9:
        s = f"{x/1e9:.1f} milyar"
    elif ax >= 1e6:
        s = f"{x/1e6:.1f} milyon"
    elif ax >= 1e4:
        s = f"{x/1e3:.1f} bin"
    elif ax >= 100 or digits == 0:
        s = f"{x:,.0f}"
    else:
        s = f"{x:.{digits}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_float(x: float | None, digits=2) -> str:
    if x is None:
        return "—"
    return f"{x:.{digits}f}".replace(".", ",")


class UI:
    def __init__(self, surf: pygame.Surface):
        self.surf = surf
        self.mouse = (0, 0)
        self.down = False
        self.pressed = False       # bu karede basıldı
        self.released = False
        self.wheel = 0
        self.typed = ""
        self.keys: list[int] = []
        self.enabled = True
        self.active: str | None = None      # sürüklenen öğe
        self.focus: str | None = None       # metin kutusu
        self.scroll: dict[str, float] = {}
        self.tip: str | None = None
        self.clip: pygame.Rect | None = None
        self.consumed = False
        self.cursor_hand = False
        self.time = 0.0

    def begin(self, events, dt):
        self.time += dt
        self.pressed = self.released = False
        self.wheel = 0
        self.typed = ""
        self.keys = []
        self.tip = None
        self.consumed = False
        self.cursor_hand = False
        self.right_pressed = False
        for e in events:
            if e.type == pygame.MOUSEMOTION:
                self.mouse = e.pos
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                self.mouse = e.pos
                self.down = self.pressed = True
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 3:
                self.right_pressed = True
            elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
                self.down = False
                self.released = True
                self.active = None
            elif e.type == pygame.MOUSEWHEEL:
                self.wheel += e.y
            elif e.type == pygame.TEXTINPUT:
                self.typed += e.text
            elif e.type == pygame.KEYDOWN:
                self.keys.append(e.key)
        if self.pressed:
            self.focus = None

    # ------------------------------------------------------------ temel testler
    def hover(self, rect) -> bool:
        if not self.enabled:
            return False
        if self.clip is not None and not self.clip.collidepoint(self.mouse):
            return False
        return pygame.Rect(rect).collidepoint(self.mouse)

    def clicked(self, rect) -> bool:
        if self.pressed and not self.consumed and self.hover(rect):
            self.consumed = True
            return True
        return False

    def tooltip(self, txt):
        self.tip = txt

    def set_clip(self, rect):
        self.clip = pygame.Rect(rect) if rect else None
        self.surf.set_clip(self.clip)

    # ------------------------------------------------------------ bileşenler
    def button(self, rect, label, kind="default", enabled=True, active=False, tip=None, size=14, icon=None) -> bool:
        rect = pygame.Rect(rect)
        hov = enabled and self.hover(rect)
        if kind == "primary":
            bg, fg, br = (T.GREEN if not hov else T.mix(T.GREEN, (255, 255, 255), 0.15)), (6, 30, 20), None
        elif kind == "danger":
            bg, fg, br = ((70, 30, 34) if not hov else (95, 38, 42)), (255, 200, 196), (120, 52, 56)
        elif kind == "ghost":
            bg, fg, br = ((0, 0, 0, 0) if not hov else T.PANEL2), T.TEXT, None
        elif kind == "nav":
            bg = T.GREEN_DARK if active else (T.PANEL2 if hov else T.PANEL)
            fg = T.GREEN if active else (T.TEXT if hov else T.MUTED)
            br = None
        else:
            bg = T.PANEL3 if (hov or active) else T.PANEL2
            fg = T.TEXT
            br = T.GREEN if active else T.LINE
        if not enabled:
            bg, fg = T.PANEL, T.DIM
        if kind != "ghost" or hov:
            pygame.draw.rect(self.surf, bg, rect, border_radius=8)
        if br:
            pygame.draw.rect(self.surf, br, rect, 1, border_radius=8)
        if kind == "nav":
            if active:
                pygame.draw.rect(self.surf, T.GREEN, (rect.x, rect.y + 8, 3, rect.h - 16), border_radius=2)
            text(self.surf, label, (rect.x + 16, rect.centery), size, fg, bold=active, anchor="midleft")
        else:
            text(self.surf, label, rect.center, size, fg, bold=(kind == "primary"), anchor="center", max_w=rect.w - 10)
        if hov:
            self.cursor_hand = True
            if tip:
                self.tooltip(tip)
        return enabled and self.clicked(rect)

    def slider(self, uid, rect, value, lo, hi, fmt=None, step=None, color=T.GREEN, label=None) -> float:
        rect = pygame.Rect(rect)
        track = pygame.Rect(rect.x, rect.centery - 3, rect.w, 6)
        if self.hover(rect.inflate(0, 10)) and self.pressed and not self.consumed:
            self.active = uid
            self.consumed = True
        if self.active == uid and self.down:
            f = (self.mouse[0] - track.x) / max(track.w, 1)
            value = lo + max(0.0, min(1.0, f)) * (hi - lo)
            if step:
                value = round(value / step) * step
        f = (value - lo) / (hi - lo) if hi > lo else 0
        bar(self.surf, track, f, color)
        knob = (int(track.x + track.w * max(0, min(1, f))), track.centery)
        pygame.draw.circle(self.surf, T.TEXT, knob, 8)
        pygame.draw.circle(self.surf, color, knob, 5)
        if label:
            text(self.surf, label, (rect.x, rect.y - 18), 13, T.MUTED)
        if fmt:
            text(self.surf, fmt(value), (rect.right, rect.y - 18), 13, T.TEXT, anchor="topright")
        if self.hover(rect):
            self.cursor_hand = True
        return value

    def checkbox(self, rect, label, value, tip=None) -> bool:
        rect = pygame.Rect(rect)
        box = pygame.Rect(rect.x, rect.centery - 9, 18, 18)
        pygame.draw.rect(self.surf, T.GREEN if value else T.PANEL2, box, border_radius=5)
        pygame.draw.rect(self.surf, T.LINE, box, 1, border_radius=5)
        if value:
            pygame.draw.lines(self.surf, (6, 30, 20), False, [(box.x + 4, box.centery), (box.x + 8, box.bottom - 5),
                                                             (box.right - 4, box.y + 4)], 2)
        text(self.surf, label, (box.right + 8, rect.centery), 14, T.TEXT, anchor="midleft")
        if self.hover(rect):
            self.cursor_hand = True
            if tip:
                self.tooltip(tip)
        if self.clicked(rect):
            return not value
        return value

    def segmented(self, rect, options, index, size=13) -> int:
        rect = pygame.Rect(rect)
        n = len(options)
        w = rect.w / n
        pygame.draw.rect(self.surf, T.BG2, rect, border_radius=8)
        for i, opt in enumerate(options):
            r = pygame.Rect(int(rect.x + i * w) + 2, rect.y + 2, int(w) - 4, rect.h - 4)
            sel = i == index
            hov = self.hover(r)
            if sel:
                pygame.draw.rect(self.surf, T.PANEL3, r, border_radius=6)
            text(self.surf, opt, r.center, size, T.TEXT if sel else (T.TEXT if hov else T.MUTED), bold=sel,
                 anchor="center")
            if hov:
                self.cursor_hand = True
            if self.clicked(r):
                index = i
        return index

    def text_input(self, uid, rect, value, placeholder="") -> str:
        rect = pygame.Rect(rect)
        if self.clicked(rect):
            self.focus = uid
        focused = self.focus == uid
        pygame.draw.rect(self.surf, T.BG2, rect, border_radius=8)
        pygame.draw.rect(self.surf, T.GREEN if focused else T.LINE, rect, 1, border_radius=8)
        if focused:
            value += self.typed
            for k in self.keys:
                if k == pygame.K_BACKSPACE:
                    value = value[:-1]
                elif k == pygame.K_ESCAPE:
                    self.focus = None
        shown = value if value else placeholder
        text(self.surf, shown, (rect.x + 10, rect.centery), 14, T.TEXT if value else T.DIM, anchor="midleft",
             max_w=rect.w - 24)
        if focused and int(self.time * 2) % 2 == 0:
            tw = T.font(14).size(value)[0]
            x = rect.x + 10 + min(tw, rect.w - 24) + 1
            pygame.draw.line(self.surf, T.TEXT, (x, rect.y + 8), (x, rect.bottom - 8))
        return value

    def scroll_area(self, uid, rect, content_h) -> float:
        """Fare tekerleğiyle kaydırma; ofseti döndürür (içerik y'sinden çıkarılır)."""
        rect = pygame.Rect(rect)
        off = self.scroll.get(uid, 0.0)
        if self.hover(rect) and self.wheel:
            off -= self.wheel * 40
        off = max(0.0, min(off, max(0.0, content_h - rect.h)))
        self.scroll[uid] = off
        if content_h > rect.h:
            frac = rect.h / content_h
            bh = max(30, rect.h * frac)
            by = rect.y + (rect.h - bh) * (off / max(content_h - rect.h, 1))
            pygame.draw.rect(self.surf, T.PANEL3, (rect.right - 5, by, 4, bh), border_radius=2)
        return off

    def draw_tooltip(self):
        if not self.tip:
            return
        lines = wrap(self.tip, 13, 320)
        w = max(T.font(13).size(l)[0] for l in lines) + 20
        h = len(lines) * 18 + 12
        x, y = self.mouse[0] + 16, self.mouse[1] + 16
        sw, sh = self.surf.get_size()
        if x + w > sw - 4:
            x = self.mouse[0] - w - 10
        if y + h > sh - 4:
            y = self.mouse[1] - h - 10
        r = pygame.Rect(x, y, w, h)
        pygame.draw.rect(self.surf, (12, 20, 36), r, border_radius=8)
        pygame.draw.rect(self.surf, T.GREEN2, r, 1, border_radius=8)
        for i, ln in enumerate(lines):
            text(self.surf, ln, (x + 10, y + 6 + i * 18), 13, T.TEXT)


def help_icon(ui: UI, pos, tip: str) -> bool:
    """Küçük '?' simgesi; üzerine gelince ipucu, tıklanınca True."""
    r = pygame.Rect(pos[0], pos[1], 18, 18)
    hov = ui.hover(r)
    pygame.draw.circle(ui.surf, T.GREEN2 if hov else T.PANEL3, r.center, 9)
    text(ui.surf, "?", r.center, 12, T.TEXT, bold=True, anchor="center")
    if hov:
        ui.tooltip(tip + "  (açıklama için tıklayın)")
        ui.cursor_hand = True
    return ui.clicked(r)
