"""Bölgenin canlı, perspektifli (yarı 3B) ekosistem görünümü. Hayvan sayıları popülasyonla ölçeklenir."""
from __future__ import annotations

import math
import random

import numpy as np
import pygame

from . import theme as T
from .gui import text

STYLE = {
    "amazon": dict(sky=((40, 70, 60), (14, 30, 28)), ground=((24, 70, 34), (12, 40, 20)), plant="tree", water=True),
    "savanna": dict(sky=((230, 170, 100), (90, 120, 170)), ground=((170, 150, 80), (120, 110, 60)), plant="acacia",
                    water=False),
    "arctic": dict(sky=((170, 190, 215), (70, 100, 140)), ground=((210, 215, 220), (150, 160, 150)), plant="tuft",
                   water=False),
    "antarctic": dict(sky=((20, 60, 100), (4, 18, 40)), ground=((10, 40, 70), (4, 16, 34)), plant="none", marine=True),
    "australia": dict(sky=((240, 170, 110), (110, 140, 190)), ground=((190, 100, 60), (140, 70, 40)), plant="bush",
                      water=False),
    "coral": dict(sky=((20, 120, 160), (6, 40, 80)), ground=((200, 180, 140), (120, 110, 90)), plant="coral",
                  marine=True),
    "europe": dict(sky=((150, 190, 220), (70, 110, 160)), ground=((70, 120, 60), (40, 80, 40)), plant="tree",
                   water=False),
    "asia_tropical": dict(sky=((60, 90, 80), (20, 40, 36)), ground=((30, 80, 40), (14, 46, 24)), plant="tree",
                          water=True),
    "na_grassland": dict(sky=((160, 190, 220), (80, 120, 170)), ground=((150, 160, 90), (100, 120, 60)), plant="tuft",
                         water=True),
}


class Agent:
    __slots__ = ("key", "x", "d", "vx", "vd", "phase", "size", "color", "fly", "swim")

    def __init__(self, key, size, color, fly=False, swim=False):
        self.key = key
        self.x = random.random()
        self.d = random.random()
        self.vx = random.uniform(-1, 1) * 0.02
        self.vd = random.uniform(-1, 1) * 0.01
        self.phase = random.random() * 6.28
        self.size = size
        self.color = color
        self.fly = fly
        self.swim = swim


class EcosystemScene:
    def __init__(self, region_key):
        self.region_key = region_key
        self.style = STYLE.get(region_key, STYLE["europe"])
        self.agents: list[Agent] = []
        self.plants: list[tuple] = []
        self._bg = None
        self._bg_size = None
        random.seed(hash(region_key) % 1000)
        self._plant_seed = [(random.random(), random.random(), random.random()) for _ in range(80)]

    def _background(self, size):
        if self._bg is not None and self._bg_size == size:
            return self._bg
        w, h = size
        s = pygame.Surface(size)
        sky_top, sky_bot = self.style["sky"]
        g_top, g_bot = self.style["ground"]
        horizon = int(h * 0.38)
        for y in range(h):
            if y < horizon:
                c = T.mix(sky_top, sky_bot, y / horizon) if self.style.get("marine") else T.mix(sky_bot, sky_top, y / horizon)
            else:
                c = T.mix(g_bot, g_top, (y - horizon) / (h - horizon))
            pygame.draw.line(s, c, (0, y), (w, y))
        if not self.style.get("marine"):
            # uzak tepeler
            pts = [(0, horizon)]
            for x in range(0, w + 20, 20):
                pts.append((x, horizon - 18 - 14 * math.sin(x / 70) - 8 * math.sin(x / 23)))
            pts.append((w, horizon))
            pygame.draw.polygon(s, T.mix(g_bot, sky_bot, 0.5), pts)
            if self.style.get("water"):
                pygame.draw.ellipse(s, (60, 110, 150), (w * 0.55, horizon + 30, w * 0.5, 50))
        else:
            for i in range(14):
                x = (i * 97) % w
                pygame.draw.line(s, T.mix(sky_top, (255, 255, 255), 0.15), (x, 0), (x + 60, horizon), 2)
        self._bg = s
        self._bg_size = size
        return s

    def sync(self, engine, alive):
        """Ajanları güncel popülasyonlara göre ekle/çıkar."""
        want: dict[str, int] = {}
        meta = {}
        n_ind = engine.individuals()
        for i, s in enumerate(engine.species):
            if not s.is_animal or s.is_decomposer or not alive[i]:
                continue
            n = n_ind[i]
            k = int(max(1, min(9, round(math.log10(max(n, 1)) * 1.6))))
            want[s.key] = k
            size = 3 + min(14, max(0, math.log10(max(s.mass, 1e-6) * 1000) * 1.6))
            meta[s.key] = (size, T.GROUP_COLORS.get(s.group, T.MUTED), s.cls == "bird",
                           s.realm == "marine" or s.cls == "fish")
        have: dict[str, list[Agent]] = {}
        for a in self.agents:
            have.setdefault(a.key, []).append(a)
        new_agents = []
        for key, k in want.items():
            cur = have.get(key, [])
            new_agents += cur[:k]
            for _ in range(k - len(cur)):
                size, col, fly, swim = meta[key]
                new_agents.append(Agent(key, size, col, fly, swim))
        self.agents = new_agents
        veg = 0.0
        p_idx = [i for i, s in enumerate(engine.species) if s.is_producer]
        if p_idx:
            veg = float(np.mean([engine.B[i] / max(engine.pop.b_star[i], 1e-9) for i in p_idx]))
        self.veg = veg

    def draw(self, surf, rect, dt, highlight=None, ui=None):
        rect = pygame.Rect(rect)
        bg = self._background(rect.size)
        surf.blit(bg, rect.topleft)
        horizon = rect.y + rect.h * 0.38
        marine = self.style.get("marine")
        # bitkiler (bitki örtüsü yoğunluğuyla ölçeklenir)
        n_pl = int(max(0, min(1.6, getattr(self, "veg", 1.0))) * 40)
        items = []
        for k in range(n_pl):
            px, pd, pr = self._plant_seed[k]
            items.append((pd, "plant", px, pr))
        for a in self.agents:
            a.x += a.vx * dt
            a.d += a.vd * dt
            a.phase += dt * 4
            if a.x < 0 or a.x > 1:
                a.vx = -a.vx
                a.x = min(1, max(0, a.x))
            if a.d < 0 or a.d > 1:
                a.vd = -a.vd
                a.d = min(1, max(0, a.d))
            if random.random() < 0.01:
                a.vx = random.uniform(-1, 1) * 0.03
                a.vd = random.uniform(-1, 1) * 0.015
            items.append((a.d, "agent", a, None))
        items.sort(key=lambda t: t[0])
        old = surf.get_clip()
        surf.set_clip(rect)
        hover_key = None
        for d, kind, a, extra in items:
            scale = 0.45 + 0.75 * d
            y = horizon + 10 + d * (rect.bottom - horizon - 20)
            if kind == "plant":
                x = rect.x + a * rect.w
                self._plant(surf, x, y, scale, extra)
            else:
                x = rect.x + a.x * rect.w
                yy = y - (rect.h * 0.35 * (0.5 + 0.5 * math.sin(a.phase * 0.3)) if a.fly else 0)
                if marine:
                    yy = rect.y + 20 + a.d * (rect.h - 40)
                bob = math.sin(a.phase) * 1.5
                r = a.size * scale
                col = a.color
                if highlight and a.key == highlight:
                    pygame.draw.circle(surf, T.YELLOW, (x, yy + bob), r + 4, 2)
                if not (a.fly or marine):
                    pygame.draw.ellipse(surf, T.mix(self.style["ground"][0], (0, 0, 0), 0.35),
                                        (x - r, y + r * 0.2, 2 * r, r * 0.5))
                pygame.draw.circle(surf, T.mix(col, (0, 0, 0), 0.25), (x, yy + bob), r)
                pygame.draw.circle(surf, col, (x - r * 0.2, yy + bob - r * 0.2), r * 0.8)
                if ui is not None and ui.hover(pygame.Rect(x - r - 2, yy - r - 2, 2 * r + 4, 2 * r + 4)):
                    hover_key = a.key
        surf.set_clip(old)
        return hover_key

    def _plant(self, surf, x, y, s, r):
        kind = self.style["plant"]
        if kind == "tree":
            h = 50 * s * (0.7 + r * 0.6)
            pygame.draw.line(surf, (70, 50, 30), (x, y), (x, y - h), max(1, int(4 * s)))
            pygame.draw.circle(surf, T.mix((30, 100, 40), (10, 50, 20), r), (x, y - h), 20 * s)
            pygame.draw.circle(surf, T.mix((50, 130, 60), (20, 70, 30), r), (x - 6 * s, y - h - 6 * s), 13 * s)
        elif kind == "acacia":
            h = 40 * s
            pygame.draw.line(surf, (80, 60, 40), (x, y), (x, y - h), max(1, int(3 * s)))
            pygame.draw.ellipse(surf, (90, 120, 50), (x - 26 * s, y - h - 8 * s, 52 * s, 14 * s))
        elif kind == "bush":
            pygame.draw.circle(surf, (110, 120, 60), (x, y - 6 * s), 10 * s)
        elif kind == "tuft":
            for k in range(4):
                pygame.draw.line(surf, (120, 140, 80), (x, y), (x + (k - 1.5) * 4 * s, y - 12 * s), 2)
        elif kind == "coral":
            col = T.mix((240, 120, 150), (250, 200, 120), r)
            for k in range(3):
                pygame.draw.line(surf, col, (x, y), (x + (k - 1) * 10 * s, y - 22 * s), max(1, int(4 * s)))
                pygame.draw.circle(surf, col, (x + (k - 1) * 10 * s, y - 22 * s), 4 * s)
