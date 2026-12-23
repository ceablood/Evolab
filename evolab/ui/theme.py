"""Görsel tema: koyu lacivert laboratuvar estetiği, doğal yeşil vurgular."""
import pygame

W, H = 1440, 900

BG = (8, 14, 28)
BG2 = (11, 20, 38)
PANEL = (16, 27, 48)
PANEL2 = (22, 36, 62)
PANEL3 = (30, 47, 78)
LINE = (38, 56, 88)
TEXT = (226, 234, 244)
MUTED = (140, 158, 184)
DIM = (92, 108, 134)
GREEN = (76, 195, 138)
GREEN2 = (46, 150, 104)
GREEN_DARK = (20, 64, 48)
RED = (229, 83, 75)
ORANGE = (240, 136, 62)
YELLOW = (230, 200, 80)
BLUE = (88, 166, 255)
PURPLE = (190, 140, 255)
TEAL = (64, 200, 200)
CONTROL = (150, 165, 190)   # A (kontrol) serisi
EXPERIMENT = GREEN          # B (deney) serisi

GROUP_COLORS = {
    "producer": (96, 190, 92),
    "herbivore": (100, 170, 245),
    "omnivore": (230, 190, 80),
    "carnivore": (240, 136, 62),
    "apex": (229, 83, 75),
    "decomposer": (168, 128, 92),
    "detritus": (120, 110, 100),
}

SERIES = [(76, 195, 138), (88, 166, 255), (240, 136, 62), (190, 140, 255), (230, 200, 80), (64, 200, 200),
          (229, 83, 75), (240, 120, 180), (150, 200, 90), (200, 160, 120)]

_fonts: dict = {}
FONT_NAMES = "segoeui,segoe ui,arial,dejavusans"


def font(size: int, bold: bool = False) -> pygame.font.Font:
    key = (size, bold)
    f = _fonts.get(key)
    if f is None:
        f = pygame.font.SysFont(FONT_NAMES, size, bold=bold)
        _fonts[key] = f
    return f


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
