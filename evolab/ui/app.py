"""EvoLab ana uygulama: başlangıç ekranı → 3B Dünya → ekosistem paneli."""
from __future__ import annotations

import math
import threading
import time

import numpy as np
import pygame

from . import theme as T
from .gui import UI, text, paragraph, panel, chip, fmt_num, fmt_float, help_icon
from ..core.ecosystem import Settings
from ..core.education import CONCEPT_BY_KEY
from ..core.scenarios import ScenarioRun
from ..core.species_db import REGIONS, SPECIES, GROUP_NAMES
from ..core.timeline import SimulationSession

MODULES = [
    ("earth", "Küresel Dünya Gezgini", False),
    ("overview", "Ekosistem Gezgini", True),
    ("species", "Tür Veri Tabanı", True),
    ("evolution", "Evrim Laboratuvarı", True),
    ("foodweb", "Besin Ağı Analizi", True),
    ("biodiversity", "Biyoçeşitlilik Analizi", True),
    ("nasa", "NASA Uydu Merkezi", False),
    ("verify", "Veri Doğrulama Merkezi", False),
    ("climate", "İklim İzleme", True),
    ("experiment", "Deney Laboratuvarı", True),
    ("reports", "Araştırma Raporları", False),
    ("settings", "Ayarlar", False),
    ("learn", "Öğrenme Merkezi", False),
]
MODULE_TITLES = {k: t for k, t, _ in MODULES}
NEEDS_SESSION = {k for k, _, need in MODULES if need}

STEP_SIZES = [0.25, 1.0, 5.0]
STEP_LABELS = ["3 ay", "1 yıl", "5 yıl"]

SIDEBAR_W = 236
TOPBAR_H = 58
BOTTOM_H = 96


class App:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("EvoLab — Biyoçeşitlilik ve Evrim Simülasyonu")
        flags = pygame.SCALED | pygame.RESIZABLE
        self.screen = pygame.display.set_mode((T.W, T.H), flags)
        pygame.key.start_text_input()
        self.clock = pygame.time.Clock()
        self.ui = UI(self.screen)
        self.state = "start"
        self.earth = None
        self._earth_thread = threading.Thread(target=self._load_earth, daemon=True)
        self._earth_thread.start()
        # küre durumu
        self.g_lon, self.g_lat, self.g_r = 20.0, 15.0, 290.0
        self.g_target = None
        self.g_vel = (0.0, 0.0)
        self.g_drag = None
        self.g_cache = None
        self.g_hover = None
        self.g_selected = None
        self.layers = {"biomes": True, "regions": True, "grid": True, "shading": True, "gbif": True}
        # simülasyon durumu
        self.session: SimulationSession | None = None
        self.settings = Settings()
        self.selected: str | None = None
        self.running = False
        self.years_per_sec = 4.0
        self.step_idx = 1
        self.accum = 0.0
        self.view_idx: int | None = None
        self.module = "earth"
        self.module_t = 0.0
        self.gbif_jobs: dict = {}
        self.species_tab = 0
        self.experiment_tab = 0
        self.settings_tab = 0
        self.verify_sel = None
        self.modal: dict | None = None
        self.scenario_run: ScenarioRun | None = None
        self.scenario_results = None
        self.scene = None
        self.toasts: list[tuple[float, str]] = []
        self.uncertainty = None
        self.unc_progress = None
        self.species_filter = ""
        self.species_group = 0
        self.learn_key = "food_chain"
        self.scenario_key = "s1"
        self.env_draft = None
        self.evo_trait = 2
        self._fw_cache = None
        self.stars = [(np.random.randint(0, T.W), np.random.randint(0, T.H), np.random.random()) for _ in range(260)]

    def _load_earth(self):
        from .earth import Earth
        self.earth = Earth()

    # ================================================================ yardımcılar
    def toast(self, msg):
        self.toasts.append((time.time(), msg))

    @property
    def live(self) -> bool:
        return self.view_idx is None or (self.session and self.view_idx >= len(self.session.snapshots) - 1)

    @property
    def upto(self) -> int | None:
        return None if self.live else self.view_idx

    def engines(self):
        """Görüntülenen (A, B) motorları: canlı ya da zaman çizelgesindeki kontrol noktası."""
        s = self.session
        if self.live:
            return s.A, s.B
        cp = s.checkpoints[self.view_idx]
        if cp is None:
            return s.A, s.B
        return cp[0], cp[1]

    def foodweb(self, engine):
        key = (id(engine), engine.t, engine.n, tuple(engine.pop.present))
        if self._fw_cache and self._fw_cache[0] == key:
            return self._fw_cache[1]
        fw = engine.foodweb()
        self._fw_cache = (key, fw)
        return fw

    def set_module(self, key):
        if key != self.module:
            self.module = key
            self.module_t = self.ui.time

    # ---------------------------------------------------------------- GBIF işleri (arka plan)
    def gbif_profile(self, key):
        job = self.gbif_jobs.get(key) if key else None
        return job["profile"] if job and job["state"] == "done" else None

    def start_gbif(self, key, force=False):
        if not key or (key in self.gbif_jobs and self.gbif_jobs[key]["state"] == "loading"):
            return
        if key in self.gbif_jobs and self.gbif_jobs[key]["state"] == "done" and not force:
            return
        from ..data.gbif import fetch_profile
        job = {"state": "loading", "progress": 0.0, "profile": None, "error": None}
        self.gbif_jobs[key] = job
        sp = SPECIES[key]
        region = self.session.region if self.session else None

        def prog(p):
            job["progress"] = p

        def work():
            try:
                prof = fetch_profile(sp, region, prog)
                job["profile"] = prof
                job["state"] = "done" if prof.ok else "error"
                job["error"] = prof.error
            except Exception as e:  # beklenmeyen hatalar da kullanıcıya açıkça gösterilir
                job["state"] = "error"
                job["error"] = f"{type(e).__name__}: {e}"
            job["surface"] = None

        threading.Thread(target=work, daemon=True).start()

    def open_concept(self, key):
        self.modal = {"type": "concept", "key": key, "level": 0}

    def load_region(self, key, pre=None):
        self.session = SimulationSession(REGIONS[key], self.settings, pre=pre)
        self.region_key = key
        self.selected = None
        sp = [s for s in self.session.B.species if s.is_animal and not s.is_decomposer]
        if sp:
            self.selected = max(sp, key=lambda s: s.mass).key
        self.running = False
        self.view_idx = None
        self.accum = 0.0
        self.scenario_run = None
        self.uncertainty = None
        from .scene import EcosystemScene
        self.scene = EcosystemScene(key)
        self.state = "dash"
        self.set_module("overview")
        self.env_draft = None

    # ================================================================ döngü
    def run(self):
        while True:
            dt = self.clock.tick(60) / 1000.0
            events = pygame.event.get()
            for e in events:
                if e.type == pygame.QUIT:
                    pygame.quit()
                    return
            self.ui.begin(events, dt)
            if self.ui.keys and pygame.K_ESCAPE in self.ui.keys and self.modal:
                self.modal = None
                self.ui.keys.remove(pygame.K_ESCAPE)
            if self.state == "start":
                self.draw_start(dt)
            else:
                self.update_sim(dt)
                self.draw_dash(dt)
            self.draw_toasts()
            self.ui.draw_tooltip()
            pygame.mouse.set_cursor(pygame.SYSTEM_CURSOR_HAND if self.ui.cursor_hand else pygame.SYSTEM_CURSOR_ARROW)
            pygame.display.flip()

    # ================================================================ arka plan
    def draw_space(self):
        self.screen.fill(T.BG)
        tt = self.ui.time
        for x, y, b in self.stars:
            c = int(70 + 120 * b * (0.7 + 0.3 * math.sin(tt * (0.5 + b) + x)))
            self.screen.set_at((x, y), (c, c, min(255, c + 30)))

    def globe_surface(self, w, h, cx, cy, r, lon, lat, moving, highlight=None, selected=None):
        if self.earth is None:
            return None
        key = (w, h, round(cx), round(cy), round(r, 1), round(lon, 2), round(lat, 2), highlight, selected,
               tuple(self.layers.values()))
        if self.g_cache and self.g_cache[0] == key:
            return self.g_cache[1]
        scale = 0.5 if (moving and r > 180) else 1.0
        if scale < 1:
            s = self.earth.render(int(w * scale), int(h * scale), cx * scale, cy * scale, r * scale, lon, lat,
                                  highlight if self.layers["regions"] else None,
                                  selected if self.layers["regions"] else None, self.layers["shading"],
                                  self.layers["biomes"])
            s = pygame.transform.smoothscale(s, (w, h))
        else:
            s = self.earth.render(w, h, cx, cy, r, lon, lat, highlight if self.layers["regions"] else None,
                                  selected if self.layers["regions"] else None, self.layers["shading"],
                                  self.layers["biomes"])
        self.g_cache = (key, s)
        return s

    # ================================================================ başlangıç ekranı
    def draw_start(self, dt):
        ui, scr = self.ui, self.screen
        self.draw_space()
        self.g_lon = (self.g_lon + dt * 6) % 360
        cx, cy, r = 1010, 450, 330
        g = self.globe_surface(T.W, T.H, cx, cy, r, self.g_lon, 15, True)
        if g:
            scr.blit(g, (0, 0))
        else:
            text(scr, "3B Dünya yükleniyor…", (cx, cy), 16, T.MUTED, anchor="center")
        x = 110
        text(scr, "EvoLab", (x, 210), 72, T.TEXT, bold=True)
        text(scr, "Biyoçeşitlilik ve Evrim Simülasyonu", (x + 4, 300), 26, T.GREEN)
        paragraph(scr, "Bir bölge seç, bir türü ekle ya da çıkar ve ekosistemin kuşaklar boyunca nasıl "
                       "değiştiğini izle. Popülasyonlar, besin ağı, biyoçeşitlilik ve evrim bilimsel modellerle "
                       "hesaplanır.", (x + 4, 350), 520, 16, T.MUTED)
        if ui.button((x, 470, 240, 52), "Keşfe başla  →", "primary", size=17):
            self.state = "dash"
            self.set_module("earth")
        if ui.button((x + 256, 470, 200, 52), "Nasıl çalışır?", size=16):
            self.modal = {"type": "help"}
        if ui.button((x, 536, 120, 40), "Çıkış", "ghost"):
            pygame.event.post(pygame.event.Event(pygame.QUIT))
        panel(scr, pygame.Rect(x, 620, 520, 96), T.PANEL)
        text(scr, "TEMEL İLKE", (x + 18, 636), 12, T.GREEN, bold=True)
        paragraph(scr, "Her türün ekosisteminde bir rolü vardır. Tek bir türü çıkarmak ya da eklemek, besin ağı "
                       "üzerinden birçok türü, popülasyon dinamiklerini ve biyoçeşitliliği kuşaklar boyunca etkiler.",
                  (x + 18, 658), 484, 14, T.TEXT)
        text(scr, "Simülasyon sonuçları modelin varsayımlarına bağlıdır; gerçek dünya için kesin tahmin değildir.",
             (x, 840), 12, T.DIM)
        if self.modal:
            self.draw_modal()

    # ================================================================ küresel Dünya gezgini (modül)
    def draw_earth_module(self, rect, dt):
        ui, scr = self.ui, self.screen
        panel_w = 400
        area = pygame.Rect(rect.x, rect.y, rect.w - panel_w - 14, rect.h)
        pygame.draw.rect(scr, (5, 9, 20), area, border_radius=10)
        old_clip = scr.get_clip()
        scr.set_clip(area)
        for x, y, b in self.stars:
            if area.collidepoint(x, y):
                c = int(60 + 110 * b)
                scr.set_at((x, y), (c, c, min(255, c + 30)))
        cx, cy = area.w / 2, area.h / 2 + 10          # yüzey koordinatı
        scx, scy = area.x + cx, area.y + cy            # ekran koordinatı
        moving = False
        lp = pygame.Rect(area.x + 16, area.bottom - 228, 270, 212)
        blocked = lp.collidepoint(ui.mouse)
        if ui.hover(area) and not blocked:
            if ui.wheel:
                self.g_r = max(150, min(900, self.g_r * (1.12 ** ui.wheel)))
                moving = True
            if ui.pressed and not ui.consumed:
                self.g_drag = (ui.mouse, self.g_lon, self.g_lat, ui.mouse)
                self.g_target = None
        if self.g_drag and ui.down:
            (mx0, my0), lon0, lat0, last = self.g_drag
            k = 90 / self.g_r
            self.g_lon = lon0 - (ui.mouse[0] - mx0) * k
            self.g_lat = max(-80, min(80, lat0 + (ui.mouse[1] - my0) * k))
            self.g_vel = (-(ui.mouse[0] - last[0]) * k / max(dt, 1e-3), (ui.mouse[1] - last[1]) * k / max(dt, 1e-3))
            self.g_drag = ((mx0, my0), lon0, lat0, ui.mouse)
            moving = True
        elif self.g_drag and not ui.down:
            dist = math.hypot(ui.mouse[0] - self.g_drag[0][0], ui.mouse[1] - self.g_drag[0][1])
            self.g_drag = None
            if dist < 4 and self.earth:
                ll = self.earth.unproject(ui.mouse[0], ui.mouse[1], self.g_lon, self.g_lat, scx, scy, self.g_r)
                if ll:
                    reg = self.earth.region_at(*ll) or self._marker_at(ui.mouse, scx, scy)
                    if reg:
                        self.g_selected = reg
                        self.g_vel = (0, 0)
        else:
            vx, vy = self.g_vel
            if abs(vx) + abs(vy) > 0.5:
                self.g_lon += vx * dt
                self.g_lat = max(-80, min(80, self.g_lat + vy * dt))
                self.g_vel = (vx * 0.9, vy * 0.9)
                moving = True
            elif self.g_target:
                tl, ta = self.g_target
                dl = ((tl - self.g_lon + 180) % 360) - 180
                self.g_lon += dl * min(1, dt * 4)
                self.g_lat += (ta - self.g_lat) * min(1, dt * 4)
                moving = abs(dl) > 0.05 or abs(ta - self.g_lat) > 0.05
                if not moving:
                    self.g_target = None
            elif not self.g_selected:
                self.g_lon = (self.g_lon + dt * 3) % 360
                moving = True
        hover = None
        if self.earth and ui.hover(area) and not blocked:
            ll = self.earth.unproject(ui.mouse[0], ui.mouse[1], self.g_lon, self.g_lat, scx, scy, self.g_r)
            if ll:
                hover = self.earth.region_at(*ll) or self._marker_at(ui.mouse, scx, scy)
        self.g_hover = hover
        g = self.globe_surface(area.w, area.h, cx, cy, self.g_r, self.g_lon, self.g_lat, moving, hover,
                               self.g_selected)
        if g:
            scr.blit(g, area.topleft)
            self._draw_globe_overlays(scx, scy)
        else:
            text(scr, "3B Dünya hazırlanıyor…", (scx, scy), 18, T.MUTED, anchor="center")
        scr.set_clip(old_clip)
        if hover:
            ui.tooltip(f"{REGIONS[hover].name}\n{REGIONS[hover].climate} · tıklayarak seçin")
            ui.cursor_hand = True
        text(scr, "Sürükle: döndür · Tekerlek: yakınlaştır · Bölgeye tıkla: seç", (area.x + 16, area.y + 14), 13,
             T.MUTED)
        panel(scr, lp, T.PANEL)
        text(scr, "KATMANLAR", (lp.x + 14, lp.y + 12), 12, T.GREEN, bold=True)
        names = [("biomes", "Biyom renkleri (temsili)"), ("regions", "Ekosistem bölgeleri"),
                 ("grid", "Enlem/boylam ızgarası"), ("shading", "Işık ve atmosfer"),
                 ("gbif", "Tür gözlemleri (GBIF)")]
        for i, (k, lab) in enumerate(names):
            nv = ui.checkbox((lp.x + 14, lp.y + 38 + i * 32, 240, 26), lab, self.layers[k],
                             "Seçili türün gerçek GBIF gözlem kayıtları (Tür Veri Tabanı'ndan yüklenir)"
                             if k == "gbif" else None)
            if nv != self.layers[k]:
                self.layers[k] = nv
        prof = self.gbif_profile(self.selected)
        if self.layers["gbif"] and prof and prof.points:
            text(scr, f"● {SPECIES[self.selected].name}: {len(prof.points)} örnek GBIF kaydı", (area.x + 16,
                 area.y + 36), 12, (255, 214, 90))
        self._globe_panel(pygame.Rect(area.right + 14, rect.y, panel_w, rect.h))

    def _marker_at(self, pos, cx, cy):
        for k, r in REGIONS.items():
            x, y, vis, _ = self.earth.project(r.lat, r.lon, self.g_lon, self.g_lat, cx, cy, self.g_r)
            if vis and math.hypot(pos[0] - x, pos[1] - y) < 14:
                return k
        return None

    def _draw_globe_overlays(self, cx, cy):
        scr = self.screen
        E = self.earth
        if self.layers["grid"]:
            for lat in range(-60, 61, 30):
                pts = []
                for lon in range(-180, 181, 6):
                    x, y, vis, _ = E.project(lat, lon, self.g_lon, self.g_lat, cx, cy, self.g_r)
                    if vis:
                        pts.append((x, y))
                    elif len(pts) > 1:
                        pygame.draw.aalines(scr, (60, 90, 130), False, pts)
                        pts = []
                    else:
                        pts = []
                if len(pts) > 1:
                    pygame.draw.aalines(scr, (60, 90, 130), False, pts)
            for lon in range(-180, 180, 30):
                pts = []
                for lat in range(-90, 91, 5):
                    x, y, vis, _ = E.project(lat, lon, self.g_lon, self.g_lat, cx, cy, self.g_r)
                    if vis:
                        pts.append((x, y))
                    elif len(pts) > 1:
                        pygame.draw.aalines(scr, (60, 90, 130), False, pts)
                        pts = []
                    else:
                        pts = []
                if len(pts) > 1:
                    pygame.draw.aalines(scr, (60, 90, 130), False, pts)
        prof = self.gbif_profile(self.selected) if self.layers.get("gbif") else None
        if prof and prof.points:
            for lon, lat, _ in prof.points:
                x, y, vis, _d = E.project(lat, lon, self.g_lon, self.g_lat, cx, cy, self.g_r)
                if vis:
                    pygame.draw.circle(scr, (255, 214, 90), (x, y), 2)
        if not self.layers["regions"]:
            return
        t = self.ui.time
        for k, r in REGIONS.items():
            x, y, vis, depth = E.project(r.lat, r.lon, self.g_lon, self.g_lat, cx, cy, self.g_r)
            if not vis:
                continue
            sel = k == self.g_selected
            hov = k == self.g_hover
            pulse = 6 + 3 * math.sin(t * 3 + r.lon)
            pygame.draw.circle(scr, r.color, (x, y), 6 if not (sel or hov) else 8)
            pygame.draw.circle(scr, (255, 255, 255), (x, y), 6 if not (sel or hov) else 8, 2)
            pygame.draw.circle(scr, r.color, (x, y), 10 + pulse, 1)
            if depth > 0.25:
                text(scr, r.name.split(" (")[0], (x + 14, y - 9), 13, T.TEXT, bold=sel)

    def _globe_panel(self, rect):
        ui, scr = self.ui, self.screen
        panel(scr, rect, T.PANEL)
        x, y = rect.x + 24, rect.y + 18
        text(scr, "EKOSİSTEM BÖLGELERİ", (x, y), 12, T.GREEN, bold=True)
        y += 26
        for k, r in REGIONS.items():
            b = pygame.Rect(x, y, rect.w - 48, 34)
            if ui.button(b, "", "nav", active=k == self.g_selected):
                self.g_selected = k
                self.g_target = (r.lon, max(-60, min(60, r.lat)))
                self.g_vel = (0, 0)
            pygame.draw.circle(scr, r.color, (b.x + 16, b.centery), 6)
            text(scr, r.name, (b.x + 30, b.centery), 14, T.TEXT, anchor="midleft", max_w=b.w - 40)
            y += 36
        y += 8
        key = self.g_selected or self.g_hover
        if not key:
            paragraph(scr, "Bilgi görmek için küreden ya da listeden bir bölge seçin.", (x, y), rect.w - 48, 14, T.MUTED)
            return
        r = REGIONS[key]
        info = pygame.Rect(x - 8, y, rect.w - 32, rect.bottom - y - 76)
        panel(scr, info, T.PANEL)
        yy = info.y + 14
        text(scr, r.name, (x + 6, yy), 18, T.TEXT, bold=True, max_w=info.w - 20)
        yy += 28
        yy += paragraph(scr, r.description, (x + 6, yy), info.w - 24, 13, T.MUTED) + 6
        rows = [("İklim", r.climate), ("Ortalama sıcaklık", f"{fmt_float(r.temp, 1)} °C"),
                ("Yıllık yağış", f"{fmt_num(r.precip)} mm"), ("Ortam", "Denizel" if r.realm == "marine" else "Karasal"),
                ("Tür sayısı (modelde)", f"{len(r.densities)}")]
        for a, b in rows:
            text(scr, a, (x + 6, yy), 13, T.MUTED)
            text(scr, b, (info.right - 14, yy), 13, T.TEXT, anchor="topright", max_w=info.w - 160)
            yy += 22
        yy += 4
        text(scr, "Bitki örtüsü yoğunluğu", (x + 6, yy), 13, T.MUTED)
        from .gui import bar
        bar(scr, pygame.Rect(x + 6, yy + 20, info.w - 28, 8), r.veg_density)
        yy += 36
        names = [SPECIES[k].name for k in r.densities if SPECIES[k].is_animal and not SPECIES[k].is_decomposer]
        if yy + 34 < info.bottom:
            text(scr, "Örnek türler: " + ", ".join(names[:5]), (x + 6, yy), 12, T.DIM, max_w=info.w - 24)
        loaded = self.session is not None and self.session.region.key == self.g_selected
        label = "Yüklü ekosisteme git  →" if loaded else "Ekosistemi yükle  →"
        if ui.button((x - 8, rect.bottom - 64, rect.w - 32, 48), label, "primary", size=16,
                     enabled=self.g_selected is not None):
            if loaded:
                self.set_module("overview")
            elif self.session and self.session.modified:
                key = self.g_selected
                self.modal = {"type": "confirm", "title": "Yeni bölge yüklensin mi?",
                              "lines": ["Mevcut simülasyondaki değişiklikler ve zaman çizelgesi silinecek."],
                              "yes": "Yükle", "action": lambda: self.load_region(key)}
            else:
                self.load_region(self.g_selected)

    # ================================================================ simülasyon güncellemesi
    def update_sim(self, dt):
        s = self.session
        if not s or not self.running:
            return
        if not self.live:
            # geçmişe bakarken oynatılırsa o noktadan devam et
            s.restore(self.view_idx)
            self.view_idx = None
        step = STEP_SIZES[self.step_idx]
        self.accum += dt * self.years_per_sec
        t0 = time.perf_counter()
        while self.accum >= step and time.perf_counter() - t0 < 0.03:
            self.accum -= step
            if self.scenario_run and not self.scenario_run.done:
                self.scenario_run.advance(step)
                if self.scenario_run.done:
                    self.running = False
                    self.scenario_results = self.scenario_run.results()
                    self.toast("Senaryo tamamlandı — sonuçlar Senaryolar sayfasında.")
                    self.set_module("experiment")
                    self.experiment_tab = 1
                    break
            else:
                s.step(step)
        if self.accum > step * 4:
            self.accum = step * 4   # yavaş makinelerde birikmeyi sınırla

    # ================================================================ panel ekranı
    def draw_dash(self, dt):
        from . import modules
        ui, scr = self.ui, self.screen
        scr.fill(T.BG)
        modal_open = self.modal is not None
        ui.enabled = not modal_open
        has_sim = self.session is not None
        bottom = BOTTOM_H if has_sim else 0
        content = pygame.Rect(SIDEBAR_W + 14, TOPBAR_H + 12, T.W - SIDEBAR_W - 28, T.H - TOPBAR_H - bottom - 24)
        if self.module == "earth":
            self.draw_earth_module(content, dt)
        elif self.module in NEEDS_SESSION and not has_sim:
            modules.draw_need_region(self, content)
        else:
            getattr(modules, "draw_" + self.module)(self, content, dt)
        # yumuşak geçiş
        k = (self.ui.time - self.module_t) / 0.22
        if k < 1:
            veil = pygame.Surface(content.inflate(8, 8).size, pygame.SRCALPHA)
            veil.fill((*T.BG, int(255 * (1 - k) ** 2)))
            scr.blit(veil, content.inflate(8, 8).topleft)
        self.draw_sidebar()
        self.draw_topbar()
        if has_sim:
            self.draw_controls()
        ui.enabled = True
        if self.modal:
            self.draw_modal()

    def draw_sidebar(self):
        ui, scr = self.ui, self.screen
        r = pygame.Rect(0, 0, SIDEBAR_W, T.H)
        pygame.draw.rect(scr, T.BG2, r)
        pygame.draw.line(scr, T.LINE, r.topright, r.bottomright)
        text(scr, "EvoLab", (22, 14), 24, T.TEXT, bold=True)
        text(scr, "2.0", (112, 22), 12, T.GREEN, bold=True)
        text(scr, "Biyoçeşitlilik araştırma platformu", (23, 44), 11, T.MUTED)
        y = 72
        for n, (key, label, need) in enumerate(MODULES):
            if key == "learn":
                y += 6
            enabled = not need or self.session is not None
            if ui.button((10, y, SIDEBAR_W - 20, 38), f"{label}", "nav", active=self.module == key, size=13,
                         tip=None if enabled else "Önce Küresel Dünya Gezgini'nden bir bölge yükleyin"):
                self.set_module(key)
            if not enabled:
                pygame.draw.circle(scr, T.DIM, (SIDEBAR_W - 26, y + 19), 3)
            y += 41
        if self.session:
            reg = self.session.region
            y = T.H - 74
            pygame.draw.line(scr, T.LINE, (16, y), (SIDEBAR_W - 16, y))
            text(scr, "YÜKLÜ BÖLGE", (22, y + 10), 11, T.DIM, bold=True)
            pygame.draw.circle(scr, reg.color, (28, y + 40), 6)
            paragraph(scr, reg.name, (42, y + 30), SIDEBAR_W - 56, 12, T.TEXT)

    def draw_topbar(self):
        ui, scr = self.ui, self.screen
        r = pygame.Rect(SIDEBAR_W, 0, T.W - SIDEBAR_W, TOPBAR_H)
        pygame.draw.rect(scr, T.BG, r)
        pygame.draw.line(scr, T.LINE, (r.x, r.bottom), (r.right, r.bottom))
        title = MODULE_TITLES[self.module]
        text(scr, title, (r.x + 18, r.centery), 20, T.TEXT, bold=True, anchor="midleft")
        if self.session is None:
            text(scr, "Başlamak için bir ekosistem bölgesi seçin", (r.right - 18, r.centery), 13, T.MUTED,
                 anchor="midright")
            return
        A, B = self.engines()
        ind = B.indices()
        x = r.right - 16
        chips = [
            (f"Yıl {B.t:.0f}" + ("" if self.live else " (geçmiş)"), T.PANEL3 if self.live else (90, 70, 20)),
            (f"{fmt_float(ind['temperature'], 1)} °C", T.PANEL3),
            (f"Tür: {ind['richness']}", T.PANEL3),
            (f"Shannon H′ {fmt_float(ind['shannon'])}", T.PANEL3),
            ("Değiştirilmiş (B)" if self.session.modified else "Özgün ekosistem", T.GREEN_DARK if not self.session.modified else (80, 50, 20)),
        ]
        for label, col in chips:
            w = T.font(13).size(label)[0] + 18
            x -= w
            chip(scr, label, (x, r.centery - 11), col, size=13)
            x -= 8
        if self.scenario_run and not self.scenario_run.done:
            sc = self.scenario_run.scenario
            text(scr, f"Senaryo {sc.number} çalışıyor: {sc.title} ({self.session.t:.0f}/{sc.duration} yıl)",
                 (r.x + 260, r.centery), 13, T.YELLOW, anchor="midleft")

    def draw_controls(self):
        ui, scr = self.ui, self.screen
        s = self.session
        r = pygame.Rect(SIDEBAR_W, T.H - BOTTOM_H, T.W - SIDEBAR_W, BOTTOM_H)
        pygame.draw.rect(scr, T.BG2, r)
        pygame.draw.line(scr, T.LINE, r.topleft, r.topright)
        x, y = r.x + 16, r.y + 14
        started = len(s.snapshots) > 1
        if self.running:
            if ui.button((x, y, 120, 40), "Duraklat", "default", size=14, tip="Simülasyonu duraklat (Boşluk)"):
                self.running = False
        else:
            label = "Devam et" if started else "Başlat"
            if ui.button((x, y, 120, 40), label, "primary", size=14, tip="Simülasyonu çalıştır (Boşluk)"):
                self.running = True
        if pygame.K_SPACE in ui.keys and ui.focus is None and not self.modal:
            self.running = not self.running
        if ui.button((x + 128, y, 96, 40), "+1 adım", tip=f"Bir zaman adımı ilerle ({STEP_LABELS[self.step_idx]})"):
            if not self.live:
                s.restore(self.view_idx)
                self.view_idx = None
            if self.scenario_run and not self.scenario_run.done:
                self.scenario_run.advance(STEP_SIZES[self.step_idx])
            else:
                s.step(STEP_SIZES[self.step_idx])
        if ui.button((x + 232, y, 96, 40), "Sıfırla", "danger", tip="Bölgeyi baştan yükler; tüm değişiklikler silinir"):
            self.modal = {"type": "confirm", "title": "Simülasyon sıfırlansın mı?",
                          "lines": ["Kontrol ve deney ekosistemleri başlangıç durumuna döner.",
                                    "Tüm müdahaleler ve zaman çizelgesi silinir."],
                          "yes": "Sıfırla", "action": lambda: self.load_region(s.region.key, None)}
        text(scr, "Zaman adımı", (x + 344, y - 2), 11, T.DIM)
        self.step_idx = ui.segmented((x + 344, y + 14, 170, 28), STEP_LABELS, self.step_idx, 12)
        self.years_per_sec = ui.slider("speed", (x + 530, y + 28, 150, 14), self.years_per_sec, 0.5, 20,
                                       lambda v: f"{v:.1f} yıl/sn", 0.5, label="Hız")
        # zaman çizelgesi
        tl = pygame.Rect(x + 704, y + 24, r.right - (x + 704) - 150, 14)
        n = len(s.snapshots)
        cur = self.view_idx if self.view_idx is not None else n - 1
        text(scr, "Zaman çizelgesi", (tl.x, y - 2), 11, T.DIM)
        tmax = s.snapshots[-1].t
        for ev in s.events():
            if ev.kind in ("user", "extinction", "scenario") and tmax > 0:
                ex = tl.x + ev.t / tmax * tl.w
                col = {"user": T.YELLOW, "extinction": T.RED, "scenario": T.BLUE}[ev.kind]
                pygame.draw.line(scr, col, (ex, tl.y - 8), (ex, tl.y - 2), 2)
        if n > 1:
            v = ui.slider("timeline", tl, cur, 0, n - 1, None, 1)
            v = int(round(v))
            if v != cur:
                self.view_idx = v
                self.running = False
        else:
            ui.slider("timeline", tl, 0, 0, 1, None, 1)
        t_view = s.snapshots[cur].t
        text(scr, f"{t_view:.2f}".rstrip("0").rstrip(",.") + f" / {tmax:.0f} yıl", (tl.right, y - 2), 11, T.MUTED,
             anchor="topright")
        if not self.live:
            if ui.button((r.right - 140, y, 126, 40), "Buradan devam", "primary", size=13,
                         tip="Bu yıla dön; sonraki kayıtlar silinir ve simülasyon buradan devam eder"):
                s.restore(self.view_idx)
                self.view_idx = None
                self._fw_cache = None
            if ui.button((r.right - 140, y + 44, 126, 26), "Şimdiye dön", "ghost", size=12):
                self.view_idx = None
        else:
            text(scr, "● Canlı", (r.right - 76, y + 20), 13, T.GREEN if self.running else T.MUTED, anchor="center")

    # ================================================================ bildirimler
    def draw_toasts(self):
        now = time.time()
        self.toasts = [(t, m) for t, m in self.toasts if now - t < 4]
        y = T.H - BOTTOM_H - 60
        for t, m in self.toasts[-3:]:
            w = T.font(14).size(m)[0] + 30
            r = pygame.Rect(T.W - w - 24, y, w, 40)
            panel(self.screen, r, T.PANEL2, border=T.GREEN2)
            text(self.screen, m, r.center, 14, T.TEXT, anchor="center")
            y -= 48

    # ================================================================ pencereler
    def draw_modal(self):
        from . import dialogs
        dim = pygame.Surface((T.W, T.H), pygame.SRCALPHA)
        dim.fill((4, 8, 16, 170))
        self.screen.blit(dim, (0, 0))
        getattr(dialogs, "draw_" + self.modal["type"])(self)
