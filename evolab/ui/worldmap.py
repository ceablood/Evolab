"""Eşdikdörtgen dünya haritası: GBIF gözlem yoğunluğu ve model dağılımı karşılaştırması."""
from __future__ import annotations

import numpy as np
import pygame

from . import theme as T
from .gui import text

_base_cache: dict = {}
_density_cache: dict = {}


def _base(earth, size):
    key = size
    s = _base_cache.get(key)
    if s is None:
        tex = earth.tex.astype(np.float32) * 0.55
        surf = pygame.image.frombuffer(np.ascontiguousarray(tex.astype(np.uint8)).tobytes(),
                                       (tex.shape[1], tex.shape[0]), "RGB")
        s = pygame.transform.smoothscale(surf, size)
        _base_cache.clear()
        _base_cache[key] = s
    return s


def _density(prof, size):
    from ..data.gbif import density_surface_arrays
    key = (prof.species_key, prof.fetched_at, size)
    s = _density_cache.get(key)
    if s is None:
        arr = density_surface_arrays(prof)
        if arr is None:
            return None
        surf = pygame.image.frombuffer(np.ascontiguousarray(arr).tobytes(), (arr.shape[1], arr.shape[0]), "RGBA")
        s = pygame.transform.smoothscale(surf.convert_alpha(), size)
        if len(_density_cache) > 20:
            _density_cache.clear()
        _density_cache[key] = s
    return s


def draw_distribution(ui, rect, earth, prof, region, show_points=True):
    scr = ui.surf
    rect = pygame.Rect(rect)
    h = rect.w // 2
    if h > rect.h:
        h = rect.h
    m = pygame.Rect(rect.x, rect.y, h * 2, h)

    def xy(lon, lat):
        return m.x + (lon + 180) / 360 * m.w, m.y + (90 - lat) / 180 * m.h

    if earth is not None:
        scr.blit(_base(earth, m.size), m.topleft)
    else:
        pygame.draw.rect(scr, T.BG2, m)
    if prof is not None:
        d = _density(prof, m.size)
        if d is not None:
            scr.blit(d, m.topleft)
        if show_points:
            for lon, lat, _ in prof.points:
                pygame.draw.circle(scr, (255, 214, 90), xy(lon, lat), 2)
    if region is not None and region.outline:
        pts = [xy(lo, la) for lo, la in region.outline]
        pygame.draw.lines(scr, (80, 230, 255), True, pts, 2)
        cx = sum(p[0] for p in pts) / len(pts)
        cy = min(p[1] for p in pts)
        text(scr, "model bölgesi", (cx, cy - 4), 11, (80, 230, 255), anchor="midbottom")
    pygame.draw.rect(scr, T.LINE, m, 1)
    for lat in (-60, -30, 0, 30, 60):
        y = xy(0, lat)[1]
        pygame.draw.line(scr, (40, 60, 90), (m.x, y), (m.right, y))
    if ui.hover(m):
        lon = (ui.mouse[0] - m.x) / m.w * 360 - 180
        lat = 90 - (ui.mouse[1] - m.y) / m.h * 180
        ui.tooltip(f"{abs(lat):.1f}° {'K' if lat >= 0 else 'G'}, {abs(lon):.1f}° {'D' if lon >= 0 else 'B'}")
    return m
