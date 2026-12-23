"""EarthMapModule — numpy ile ortografik izdüşümlü, ışıklandırılmış döndürülebilir 3B küre."""
from __future__ import annotations

import math

import numpy as np
import pygame
from PIL import Image, ImageDraw, ImageFilter

from . import geodata
from ..core.species_db import REGIONS

TEX_W, TEX_H = 2048, 1024


def _xy(lon, lat):
    return ((lon + 180) / 360 * TEX_W, (90 - lat) / 180 * TEX_H)


def _draw_polys(draw: ImageDraw.ImageDraw, polys, fill):
    for pts in polys:
        for shift in (0, -360, 360):
            draw.polygon([_xy(lo + shift, la) for lo, la in pts], fill=fill)


def _mask(polys, blur=0.0) -> np.ndarray:
    img = Image.new("L", (TEX_W, TEX_H), 0)
    _draw_polys(ImageDraw.Draw(img), polys, 255)
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    return np.asarray(img, dtype=np.float32) / 255.0


def _noise(seed=3, octaves=5) -> np.ndarray:
    rng = np.random.default_rng(seed)
    out = np.zeros((TEX_H, TEX_W), dtype=np.float32)
    amp, total = 1.0, 0.0
    for o in range(octaves):
        h, w = 8 * 2 ** o, 16 * 2 ** o
        small = Image.fromarray((rng.random((h, w)) * 255).astype(np.uint8))
        big = np.asarray(small.resize((TEX_W, TEX_H), Image.BICUBIC), dtype=np.float32) / 255.0
        out += amp * big
        total += amp
        amp *= 0.55
    return out / total


def _lerp_stops(x: np.ndarray, stops) -> np.ndarray:
    xs = np.array([s[0] for s in stops], dtype=np.float32)
    cols = np.array([s[1] for s in stops], dtype=np.float32)
    out = np.zeros(x.shape + (3,), dtype=np.float32)
    for c in range(3):
        out[..., c] = np.interp(x, xs, cols[:, c])
    return out


def build_texture():
    land = _mask(geodata.LAND.values())
    water = _mask(geodata.WATER.values())
    land = np.clip(land - water, 0, 1)
    coast = _mask(geodata.LAND.values(), blur=10) * (1 - land)
    desert = _mask(geodata.DESERT.values(), blur=14) * land
    rain = _mask(geodata.RAINFOREST.values(), blur=10) * land
    ice = _mask([geodata.LAND["greenland"], geodata.LAND["antarctica"]], blur=2) * land
    noise = _noise()
    lat = np.linspace(90, -90, TEX_H, dtype=np.float32)[:, None] * np.ones((1, TEX_W), dtype=np.float32)
    alat = np.abs(lat + (noise - 0.5) * 8)
    biome = _lerp_stops(alat, [(0, (38, 104, 50)), (10, (70, 122, 52)), (18, (148, 148, 84)), (28, (176, 156, 104)),
                               (38, (102, 132, 66)), (52, (62, 106, 60)), (62, (46, 86, 62)), (70, (128, 126, 106)),
                               (77, (226, 232, 238)), (90, (242, 246, 250))])
    biome = biome * (1 - desert[..., None]) + np.array([210, 178, 122], np.float32) * desert[..., None]
    biome = biome * (1 - rain[..., None] * 0.8) + np.array([24, 92, 42], np.float32) * (rain[..., None] * 0.8)
    biome = biome * (1 - ice[..., None]) + np.array([236, 241, 246], np.float32) * ice[..., None]
    biome *= (0.82 + 0.36 * noise[..., None])
    deep = np.array([10, 34, 72], np.float32)
    shallow = np.array([28, 92, 138], np.float32)
    ocean = deep * (1 - coast[..., None]) + shallow * coast[..., None]
    ocean *= (0.92 + 0.16 * noise[..., None])
    polar_ice = np.clip((np.abs(lat) - 72) / 8, 0, 1) * (lat > 0)  # Arktik deniz buzu (temsili)
    ocean = ocean * (1 - polar_ice[..., None] * 0.85) + np.array([220, 230, 240], np.float32) * polar_ice[..., None] * 0.85
    tex = biome * land[..., None] + ocean * (1 - land[..., None])
    tex = np.clip(tex, 0, 255).astype(np.uint8)

    region_img = Image.new("L", (TEX_W, TEX_H), 0)
    d = ImageDraw.Draw(region_img)
    keys = list(REGIONS)
    for idx, k in enumerate(keys):
        _draw_polys(d, [REGIONS[k].outline], idx + 1)
    region_map = np.asarray(region_img, dtype=np.uint8)
    return tex, land > 0.5, region_map, keys


def rotation(lon0: float, lat0: float) -> np.ndarray:
    lo, la = math.radians(lon0), math.radians(lat0)
    ry = np.array([[math.cos(lo), 0, math.sin(lo)], [0, 1, 0], [-math.sin(lo), 0, math.cos(lo)]])
    rx = np.array([[1, 0, 0], [0, math.cos(-la), -math.sin(-la)], [0, math.sin(-la), math.cos(-la)]])
    return ry @ rx                       # görüş → dünya


class Earth:
    def __init__(self):
        self.tex, self.land, self.region_map, self.region_keys = build_texture()
        self.tex_flat = self.tex.reshape(-1, 3).astype(np.float32)
        self.land_flat = self.land.reshape(-1)
        self.region_flat = self.region_map.reshape(-1)
        self._grid_cache = {}
        self._glow_cache = {}
        light = np.array([-0.45, 0.45, 0.77], dtype=np.float32)
        self.light = light / np.linalg.norm(light)
        half = self.light + np.array([0, 0, 1.0], dtype=np.float32)
        self.half = half / np.linalg.norm(half)

    def _grid(self, w, h, cx, cy, r):
        key = (w, h, round(cx), round(cy), round(r, 1))
        g = self._grid_cache.get(key)
        if g is None:
            x0, x1 = max(0, int(cx - r) - 1), min(w, int(cx + r) + 2)
            y0, y1 = max(0, int(cy - r) - 1), min(h, int(cy + r) + 2)
            xs = (np.arange(x0, x1, dtype=np.float32) + 0.5 - cx) / r
            ys = (np.arange(y0, y1, dtype=np.float32) + 0.5 - cy) / r
            X, Y = np.meshgrid(xs, ys)
            r2 = X * X + Y * Y
            mask = r2 < 1.0
            Z = np.sqrt(np.clip(1 - r2, 0, 1))
            v = np.stack([X[mask], -Y[mask], Z[mask]], axis=1)
            edge = np.clip((1 - np.sqrt(r2[mask])) * r / 1.5, 0, 1)
            g = (x0, x1, y0, y1, mask, v, edge)
            if len(self._grid_cache) > 6:
                self._grid_cache.clear()
            self._grid_cache[key] = g
        return g

    def render(self, w, h, cx, cy, r, lon0, lat0, highlight: str | None = None, selected: str | None = None,
               shading=True, biomes=True) -> pygame.Surface:
        x0, x1, y0, y1, mask, v, edge = self._grid(w, h, cx, cy, r)
        m = rotation(lon0, lat0).astype(np.float32)
        wv = v @ m.T
        lat = np.arcsin(np.clip(wv[:, 1], -1, 1))
        lon = np.arctan2(wv[:, 0], wv[:, 2])
        u = ((lon + np.float32(np.pi)) * np.float32(TEX_W / (2 * np.pi))).astype(np.int32) % TEX_W
        t = np.clip(((np.float32(np.pi / 2) - lat) * np.float32(TEX_H / np.pi)).astype(np.int32), 0, TEX_H - 1)
        flat = t * TEX_W + u
        col = self.tex_flat[flat]
        if not biomes:
            land = self.land_flat[flat]
            col = np.where(land[:, None], np.array([70, 110, 90], np.float32), np.array([14, 38, 70], np.float32))
        reg = self.region_flat[flat] if (highlight or selected) else None
        for key, tint, k in ((highlight, 0.35, 1), (selected, 0.5, 1)):
            if key and key in self.region_keys and reg is not None:
                rid = self.region_keys.index(key) + 1
                sel = reg == rid
                c = np.array(REGIONS[key].color, np.float32)
                col[sel] = col[sel] * (1 - tint) + c * tint
        if shading:
            diff = np.clip(v @ self.light, 0, 1)
            amb = 0.28
            col = col * (amb + (1 - amb) * diff)[:, None]
            land = self.land_flat[flat]
            spec = np.clip(v @ self.half, 0, 1) ** 90 * (~land) * 55
            col = col + spec[:, None]
            rim = (1 - v[:, 2]) ** 3
            col = col * (1 - rim[:, None] * 0.5) + np.array([90, 160, 255], np.float32) * (rim[:, None] * 0.5)
        col = np.clip(col, 0, 255)
        out = np.zeros((y1 - y0, x1 - x0, 4), dtype=np.uint8)
        out[mask, :3] = col.astype(np.uint8)
        out[mask, 3] = (edge * 255).astype(np.uint8)
        surf = pygame.image.frombuffer(out.tobytes(), (x1 - x0, y1 - y0), "RGBA").convert_alpha()
        full = pygame.Surface((w, h), pygame.SRCALPHA)
        full.blit(self.glow(r), (cx - r * 1.25, cy - r * 1.25))
        full.blit(surf, (x0, y0))
        return full

    def glow(self, r) -> pygame.Surface:
        key = round(r)
        g = self._glow_cache.get(key)
        if g is None:
            size = int(r * 2.5)
            yy, xx = np.mgrid[0:size, 0:size]
            d = np.sqrt((xx - size / 2) ** 2 + (yy - size / 2) ** 2) / r
            a = np.clip(1 - (d - 1) / 0.25, 0, 1) ** 2 * (d > 0.97) * 120
            arr = np.zeros((size, size, 4), np.uint8)
            arr[..., 0], arr[..., 1], arr[..., 2] = 80, 160, 255
            arr[..., 3] = a.astype(np.uint8)
            g = pygame.image.frombuffer(arr.tobytes(), (size, size), "RGBA").convert_alpha()
            if len(self._glow_cache) > 8:
                self._glow_cache.clear()
            self._glow_cache[key] = g
        return g

    @staticmethod
    def project(lat, lon, lon0, lat0, cx, cy, r):
        """(x, y, görünür_mü, derinlik) döndürür."""
        la, lo = math.radians(lat), math.radians(lon)
        p = np.array([math.cos(la) * math.sin(lo), math.sin(la), math.cos(la) * math.cos(lo)])
        v = rotation(lon0, lat0).T @ p
        return cx + v[0] * r, cy - v[1] * r, v[2] > 0, v[2]

    def unproject(self, x, y, lon0, lat0, cx, cy, r):
        nx, ny = (x - cx) / r, -(y - cy) / r
        r2 = nx * nx + ny * ny
        if r2 >= 1:
            return None
        v = np.array([nx, ny, math.sqrt(1 - r2)])
        w = rotation(lon0, lat0) @ v
        return math.degrees(math.asin(w[1])), math.degrees(math.atan2(w[0], w[2]))

    def region_at(self, lat, lon) -> str | None:
        u = int((lon + 180) / 360 * TEX_W) % TEX_W
        t = min(TEX_H - 1, max(0, int((90 - lat) / 180 * TEX_H)))
        rid = int(self.region_map[t, u])
        return self.region_keys[rid - 1] if rid else None
