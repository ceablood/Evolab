"""Panel modülleri: her biri app ve içerik dikdörtgenini alır, kendi alanını çizer."""
from __future__ import annotations

import math
import threading

import numpy as np
import pygame

from . import charts
from . import foodweb_view
from . import theme as T
from .gui import text, paragraph, panel, chip, bar, fmt_num, fmt_float, help_icon
from ..core import biodiversity as bio
from ..core.education import CONCEPTS, CONCEPT_BY_KEY, ASSUMPTIONS
from ..core.evolution import TRAITS, TRAIT_NAMES, TRAIT_UNITS, display as trait_display
from ..core.scenarios import SCENARIOS, ScenarioRun
from ..core.species_db import (SPECIES, GROUP_NAMES, IUCN_NAMES, CLASS_NAMES, HABITAT_NAMES, DATA_QUALITY,
                               REGIONS)

SRC_MODEL = "EvoLab simülasyonu — model tahmini (gözlem değildir)"


def card(app, rect, title=None, help_key=None):
    panel(app.screen, rect, T.PANEL)
    if title:
        text(app.screen, title, (rect.x + 16, rect.y + 12), 12, T.GREEN, bold=True)
        if help_key:
            if help_icon(app.ui, (rect.x + 22 + T.font(12, True).size(title)[0], rect.y + 10),
                         CONCEPT_BY_KEY[help_key].simple):
                app.open_concept(help_key)
    return pygame.Rect(rect.x + 16, rect.y + (38 if title else 14), rect.w - 32, rect.h - (50 if title else 28))


def pop_value(sp, N, B):
    return N if sp.counts_individuals else B


def pop_label(sp, v):
    return f"{fmt_num(v)} birey" if sp.counts_individuals else f"{fmt_num(v)} kg/km²"


def species_series(app, key, which="B"):
    sp = SPECIES[key]
    field = "N" if sp.counts_individuals else "B"
    return app.session.series(key, which, field, app.upto)


def event_marks(app):
    out = []
    for ev in app.session.events(app.engines()[1].t):
        if ev.kind == "user":
            out.append((ev.t, T.YELLOW))
        elif ev.kind == "scenario":
            out.append((ev.t, T.BLUE))
    return out


def trend(app, key, years=10):
    xs, ys = species_series(app, key)
    ys = [y for y in ys if y is not None]
    if len(ys) < 2:
        return 0.0
    k = max(0, len(ys) - 1 - years)
    a, b = ys[k], ys[-1]
    if a <= 0:
        return 1.0 if b > 0 else 0.0
    return b / a - 1


# ================================================================ GENEL BAKIŞ
def draw_overview(app, rect, dt):
    ui, scr = app.ui, app.screen
    A, B = app.engines()
    reg = app.session.region
    left = pygame.Rect(rect.x, rect.y, 430, rect.h)
    c = card(app, pygame.Rect(left.x, left.y, left.w, 330), "ÇEVRE KOŞULLARI")
    y = c.y
    text(scr, reg.name, (c.x, y), 17, T.TEXT, bold=True, max_w=c.w)
    y += 26
    rows = [("İklim", reg.climate), ("Ortalama sıcaklık", f"{fmt_float(B.temperature, 1)} °C  (başlangıç {fmt_float(reg.temp, 1)})"),
            ("Yağış", f"{fmt_num(reg.precip * (1 + B.env.precip_change))} mm/yıl"),
            ("Toprak / zemin", reg.soil)]
    for a, b in rows:
        text(scr, a, (c.x, y), 13, T.MUTED)
        y += paragraph(scr, b, (c.x + 130, y), c.w - 130, 13, T.TEXT) + 4
    for lab, val in (("Bitki örtüsü yoğunluğu", reg.veg_density), ("Su erişimi", reg.water),
                     ("Yaşam alanı kalitesi", 1 - B.env.habitat_loss)):
        text(scr, lab, (c.x, y), 13, T.MUTED)
        bar(scr, pygame.Rect(c.x + 170, y + 5, c.w - 210, 8), val)
        text(scr, f"%{val*100:.0f}", (c.right, y), 12, T.TEXT, anchor="topright")
        y += 22
    x = c.x
    y += 4
    for h in reg.habitats:
        w = chip(scr, HABITAT_NAMES.get(h, h), (x, y), T.PANEL3, size=11).w
        x += w + 6
        if x > c.right - 90:
            x = c.x
            y += 24
    # çevre değişikliği
    c2 = card(app, pygame.Rect(left.x, left.y + 342, left.w, rect.h - 342), "ÇEVREYİ DEĞİŞTİR (yalnız B)", "climate")
    if app.env_draft is None:
        app.env_draft = dict(temp_offset=B.env.temp_offset, precip_change=B.env.precip_change,
                             habitat_loss=B.env.habitat_loss)
    d = app.env_draft
    y = c2.y + 26
    d["temp_offset"] = ui.slider("env_t", (c2.x, y, c2.w, 14), d["temp_offset"], -6, 6, lambda v: f"{v:+.1f} °C",
                                 0.5, T.ORANGE, "Sıcaklık değişimi")
    y += 50
    d["precip_change"] = ui.slider("env_p", (c2.x, y, c2.w, 14), d["precip_change"], -0.6, 0.6,
                                   lambda v: f"{v*100:+.0f} %", 0.05, T.BLUE, "Yağış değişimi")
    y += 50
    d["habitat_loss"] = ui.slider("env_h", (c2.x, y, c2.w, 14), d["habitat_loss"], 0, 0.8,
                                  lambda v: f"%{v*100:.0f}", 0.05, T.RED, "Yaşam alanı kaybı")
    y += 30
    changed = (abs(d["temp_offset"] - B.env.temp_offset) > 1e-9 or abs(d["precip_change"] - B.env.precip_change) > 1e-9
               or abs(d["habitat_loss"] - B.env.habitat_loss) > 1e-9)
    if ui.button((c2.x, c2.bottom - 40, c2.w, 40), "Değişikliği uygula…", "primary" if changed else "default",
                 enabled=changed and app.live):
        dd = dict(d)
        lines = [f"Deney ekosisteminde (B): sıcaklık {dd['temp_offset']:+.1f} °C, yağış {dd['precip_change']*100:+.0f}%, "
                 f"yaşam alanı kaybı %{dd['habitat_loss']*100:.0f}.",
                 "Olası sonuçlar: ısıl toleransının dışına çıkan türlerde stres ve ölüm, bitki üretiminin azalması, "
                 "besin ağı boyunca dolaylı etkiler. Türler kuşaklar boyunca kısmen uyum sağlayabilir; bu anında olmaz."]
        app.modal = {"type": "confirm", "title": "Çevre değişikliği uygulansın mı?", "lines": lines, "yes": "Uygula",
                     "action": lambda: (app.session.set_environment(**dd), app.toast("Çevre değişikliği uygulandı"))}
    if not app.live:
        text(scr, "Geçmiş görünümünde değişiklik yapılamaz.", (c2.x, c2.bottom - 60), 12, T.YELLOW)

    # sahne
    right = pygame.Rect(left.right + 14, rect.y, rect.right - left.right - 14, rect.h)
    sc = pygame.Rect(right.x, right.y, right.w, 300)
    if app.scene:
        app.scene.sync(B, B.alive())
        hk = app.scene.draw(scr, sc, dt if app.running else dt * 0.4, app.selected, ui)
        pygame.draw.rect(scr, T.LINE, sc, 1, border_radius=4)
        if hk:
            i = B.index(hk)
            ui.tooltip(f"{SPECIES[hk].name}\n{pop_label(SPECIES[hk], pop_value(SPECIES[hk], B.individuals()[i], B.B[i]))}"
                       "\n(Tıklayın: türü seç)")
            if ui.clicked(sc):
                app.selected = hk
    text(scr, "Canlı ekosistem görünümü — simge sayısı popülasyonun logaritmasıyla ölçeklenir (temsili)",
         (sc.x + 10, sc.bottom - 20), 11, (230, 236, 244))
    # grup biyokütlesi grafiği
    gc = card(app, pygame.Rect(right.x, sc.bottom + 12, right.w * 0.62, rect.bottom - sc.bottom - 12))
    groups = ["producer", "herbivore", "omnivore", "carnivore", "apex"]
    snaps = app.session.snapshots[: (app.upto + 1) if app.upto is not None else None]
    series = []
    for g in groups:
        idx = [i for i, s in enumerate(B.species) if s.group == g]
        xs = [s.t for s in snaps]
        ys = [float(sum(sn.B.B[i] for i in idx if i < len(sn.B.B))) for sn in snaps]
        series.append(dict(label=GROUP_NAMES[g], color=T.GROUP_COLORS[g], xs=xs, ys=ys))
    charts.line_chart(ui, gc, series, "Trofik gruplara göre biyokütle (deney, B)", "kg/km² · log", SRC_MODEL,
                      log=True, events=event_marks(app))
    # olay günlüğü
    ec = card(app, pygame.Rect(gc.right + 26, sc.bottom + 12, right.right - gc.right - 26,
                               rect.bottom - sc.bottom - 12), "OLAY GÜNLÜĞÜ")
    evs = list(reversed(app.session.events(B.t)))
    lh = 0
    off = ui.scroll_area("events", ec, sum(len(e.text) // 34 * 17 + 40 for e in evs))
    ui.set_clip(ec)
    y = ec.y - off
    if not evs:
        paragraph(scr, "Henüz olay yok. Simülasyonu başlatın veya bir müdahale yapın.", (ec.x, y), ec.w, 13, T.DIM)
    for e in evs[:80]:
        col = {"user": T.YELLOW, "extinction": T.RED, "disease": T.ORANGE, "scenario": T.BLUE}.get(e.kind, T.MUTED)
        text(scr, f"Yıl {e.t:.0f} · {e.engine}", (ec.x, y), 11, col, bold=True)
        y += 16
        y += paragraph(scr, e.text, (ec.x, y), ec.w - 8, 12, T.TEXT) + 8
    ui.set_clip(None)


# ================================================================ TÜRLER
GROUP_FILTERS = [None, "producer", "herbivore", "omnivore", "carnivore", "apex", "decomposer"]
GROUP_FILTER_LABELS = ["Tümü", "Bitki", "Otçul", "Hepçil", "Etçil", "Tepe", "Ayrışt."]


def draw_species(app, rect, dt):
    ui, scr = app.ui, app.screen
    A, B = app.engines()
    lw = 440
    lc = card(app, pygame.Rect(rect.x, rect.y, lw, rect.h), f"TÜRLER ({sum(B.alive())} canlı tür)")
    app.species_filter = ui.text_input("sp_q", (lc.x, lc.y, lc.w, 34), app.species_filter, "Ara…")
    app.species_group = ui.segmented((lc.x, lc.y + 42, lc.w, 28), GROUP_FILTER_LABELS, app.species_group, 11)
    q = app.species_filter.lower()
    gf = GROUP_FILTERS[app.species_group]
    rows = [(i, s) for i, s in enumerate(B.species) if not s.is_detritus and (gf is None or s.group == gf)
            and (not q or q in s.name.lower() or q in s.sci.lower())]
    lr = pygame.Rect(lc.x, lc.y + 80, lc.w, lc.h - 80 - 52)
    rh = 50
    off = ui.scroll_area("sp_list", lr, len(rows) * rh)
    ui.set_clip(lr)
    N = B.individuals()
    alive = B.alive()
    for k, (i, s) in enumerate(rows):
        row = pygame.Rect(lr.x, lr.y + k * rh - off, lr.w - 8, rh - 4)
        if row.bottom < lr.y or row.y > lr.bottom:
            continue
        sel = app.selected == s.key
        if sel or ui.hover(row):
            pygame.draw.rect(scr, T.PANEL3 if sel else T.PANEL2, row, border_radius=6)
        col = T.GROUP_COLORS[s.group] if alive[i] else T.DIM
        pygame.draw.circle(scr, col, (row.x + 14, row.y + 16), 6)
        name_col = T.TEXT if alive[i] else T.DIM
        text(scr, s.name, (row.x + 28, row.y + 5), 14, name_col, max_w=row.w - 170)
        removed = not B.pop.present[i]
        sub = "çıkarıldı" if removed else ("yerel olarak yok oldu" if not alive[i] else pop_label(s, pop_value(s, N[i], B.B[i])))
        text(scr, sub, (row.x + 28, row.y + 25), 12, T.RED if (removed or not alive[i]) else T.MUTED)
        tr = trend(app, s.key)
        if alive[i]:
            arrow, c = ("▲", T.GREEN) if tr > 0.05 else (("▼", T.RED) if tr < -0.05 else ("■", T.DIM))
            text(scr, f"{arrow} {tr*100:+.0f}%", (row.right - 8, row.y + 6), 12, c, anchor="topright")
        if s.home not in (B.region.key, "*"):
            chip(scr, "yabancı", (row.right - 66, row.y + 24), (90, 50, 30), size=10)
        elif s.is_animal and not s.is_decomposer:
            chip(scr, s.iucn, (row.right - 34, row.y + 24), _iucn_color(s.iucn), size=10)
        if ui.clicked(row):
            app.selected = s.key
    ui.set_clip(None)
    by = lc.bottom - 42
    if ui.button((lc.x, by, lc.w / 2 - 4, 40), "+ Tür ekle", "primary", enabled=app.live):
        app.modal = {"type": "add"}
    sel_i = B.index(app.selected) if app.selected else None
    can_rm = sel_i is not None and B.pop.present[sel_i] and not B.species[sel_i].is_detritus and app.live
    if ui.button((lc.x + lc.w / 2 + 4, by, lc.w / 2 - 4, 40), "− Çıkar / azalt", "danger", enabled=can_rm):
        app.modal = {"type": "remove", "key": app.selected}
    # profil
    pr = pygame.Rect(lc.right + 30, rect.y, rect.right - lc.right - 30, rect.h)
    if not app.selected or B.index(app.selected) is None:
        card(app, pr)
        text(scr, "Bir tür seçin", pr.center, 16, T.MUTED, anchor="center")
        return
    draw_profile(app, pr)


def _iucn_color(c):
    return {"LC": (40, 110, 70), "NT": (110, 110, 40), "VU": (140, 110, 30), "EN": (150, 70, 30),
            "CR": (150, 40, 40)}.get(c, T.PANEL3)


def draw_profile(app, pr):
    ui, scr = app.ui, app.screen
    A, B = app.engines()
    sp = SPECIES[app.selected]
    i = B.index(sp.key)
    N = B.individuals()
    c = card(app, pr)
    pygame.draw.circle(scr, T.GROUP_COLORS[sp.group], (c.x + 14, c.y + 16), 12)
    text(scr, sp.name, (c.x + 36, c.y), 22, T.TEXT, bold=True, max_w=c.w - 260)
    text(scr, sp.sci, (c.x + 36, c.y + 30), 14, T.MUTED)
    tags = [(GROUP_NAMES[sp.group], T.mix(T.GROUP_COLORS[sp.group], T.BG, 0.6)), (CLASS_NAMES.get(sp.cls, sp.cls), T.PANEL3)]
    if sp.is_animal:
        tags.append((f"IUCN: {IUCN_NAMES.get(sp.iucn, sp.iucn)}", _iucn_color(sp.iucn)))
    x = c.right
    for lab, col in reversed(tags):
        w = T.font(11).size(lab)[0] + 14
        x -= w
        chip(scr, lab, (x, c.y + 4), col, size=11)
        x -= 6
    y = c.y + 58
    colw = (c.w - 20) // 2
    y0 = y
    y += paragraph(scr, sp.role, (c.x, y), colw, 13, T.TEXT) + 10
    prey, preds = B.links_of(sp.key)
    facts = [
        ("Taksonomi", sp.taxonomy or "—"),
        ("Yaşam alanı", ", ".join(HABITAT_NAMES.get(h, h) for h in sp.habitats if h != "soil")),
        ("Beslenme", sp.diet),
        ("Ekolojik rol", GROUP_NAMES[sp.group]),
        ("Av(lar)ı", ", ".join(p.name for p in prey) or "—"),
        ("Avcıları", ", ".join(p.name for p in preds) or "yok"),
        ("Çevresel gereksinim", sp.requirements or f"İdeal sıcaklık {fmt_float(sp.t_opt, 0)} ± {fmt_float(sp.t_tol, 0)} °C"),
    ]
    if sp.mass > 0:
        facts.insert(1, ("Vücut kütlesi", f"{fmt_num(sp.mass, 3)} kg"))
    if sp.is_animal and sp.fecundity > 0:
        facts.insert(2, ("Üreme", f"{fmt_num(sp.fecundity, 1)} yavru/dişi/yıl · üreme yaşı {fmt_float(sp.maturity, 1)} yıl"))
    if sp.lifespan:
        facts.insert(3, ("Ortalama ömür", f"{fmt_float(sp.lifespan, 1)} yıl · kuşak süresi ≈ {fmt_float(sp.generation_time, 1)} yıl"))
    for a, b in facts:
        text(scr, a, (c.x, y), 12, T.MUTED)
        y += paragraph(scr, b, (c.x + 140, y), colw - 140, 12, T.TEXT) + 4
    # sağ sütun: durum
    rx = c.x + colw + 20
    ry = y0
    alive = B.alive()[i]
    val = pop_value(sp, N[i], B.B[i])
    ia = A.index(sp.key)
    aval = pop_value(sp, A.individuals()[ia], A.B[ia]) if ia is not None else 0
    text(scr, "POPÜLASYON (model)", (rx, ry), 11, T.GREEN, bold=True)
    text(scr, pop_label(sp, val) if alive else "yerel olarak yok", (rx, ry + 16), 22, T.TEXT if alive else T.RED,
         bold=True)
    if app.session.modified:
        text(scr, f"Kontrol (A): {pop_label(sp, aval)}", (rx, ry + 46), 12, T.MUTED)
    risk = app.session.extinction_risk(sp.key, "B", app.upto) if sp.is_animal else None
    label, col = bio.risk_category(risk, N[i] if alive else 0)
    rkx = c.right - 190
    text(scr, "50 YILDA YOK OLMA RİSKİ", (rkx, ry), 11, T.GREEN, bold=True)
    text(scr, label + (f" ({risk*100:.0f}%)" if risk is not None and alive else ""), (rkx, ry + 18), 15, col,
         bold=True, max_w=190)
    if help_icon(ui, (c.right - 20, ry - 2), CONCEPT_BY_KEY["extinction_risk"].simple):
        app.open_concept("extinction_risk")
    # büyüme / ölüm oranları
    d = B.diag
    if d is not None and alive:
        g = d["gain"][i]
        l = d["loss"][i]
        text(scr, f"Üretim/doğum hızı {fmt_float(g, 3)} /yıl · ölüm+kayıp {fmt_float(l, 3)} /yıl", (rx, ry + 68), 12,
             T.MUTED)
    xs, ys = species_series(app, sp.key, "B")
    series = [dict(label="Deney (B)", color=T.EXPERIMENT, xs=xs, ys=ys, area=True)]
    if app.session.modified:
        xa, ya = species_series(app, sp.key, "A")
        series.append(dict(label="Kontrol (A)", color=T.CONTROL, xs=xa, ys=ya, dashed=True))
    charts.line_chart(ui, pygame.Rect(rx, ry + 92, c.right - rx, 250), series, "Popülasyon zaman serisi",
                      "birey" if sp.counts_individuals else "kg/km²", SRC_MODEL, events=event_marks(app), ymin=0)
    # veri kalitesi
    qy = ry + 360
    text(scr, "VERİ KAYNAĞI VE KALİTESİ", (rx, qy), 11, T.GREEN, bold=True)
    qrows = [("Ad, bilimsel ad, kütle, ömür, üreme, IUCN", "gerçek"),
             ("Başlangıç yoğunluğu, P/B, Q/B oranları", "tahmini"),
             ("Beslenme payları, etkileşim güçleri, popülasyon gidişatı", "basitleştirilmiş")]
    qy += 20
    for a, k in qrows:
        colq = {"gerçek": T.GREEN, "tahmini": T.YELLOW, "basitleştirilmiş": T.ORANGE}[k]
        chip(scr, DATA_QUALITY[k], (rx, qy), T.mix(colq, T.BG, 0.65), size=10)
        text(scr, a, (rx + 200, qy + 2), 11, T.MUTED, max_w=c.right - rx - 200)
        qy += 22
    if sp.home not in (B.region.key, "*"):
        paragraph(scr, "Bu tür bu bölgenin yerlisi değildir; yerli türlerle etkileşimleri tahmini parametrelerle "
                       "modellenmiştir.", (rx, qy + 6), c.right - rx, 12, T.YELLOW)


# ================================================================ BESİN AĞI
def draw_foodweb(app, rect, dt):
    ui, scr = app.ui, app.screen
    A, B = app.engines()
    fw = app.foodweb(B)
    side_w = 340
    gr = pygame.Rect(rect.x, rect.y, rect.w - side_w - 14, rect.h)
    card(app, gr)
    ratio = None
    if app.session.modified:
        ratio = {}
        for i, s in enumerate(B.species):
            ia = A.index(s.key)
            if ia is not None and A.B[ia] > 0:
                ratio[i] = B.B[i] / A.B[ia]
    predicted = None
    if app.selected and B.index(app.selected) is not None:
        i = B.index(app.selected)
        if B.pop.present[i]:
            predicted = B.predicted_removal(app.selected)
        else:
            # çıkarılmış türler için: kontrol ekosisteminde hesaplanan etki
            if A.index(app.selected) is not None:
                pa = A.predicted_removal(app.selected)
                predicted = {B.index(A.species[k].key): v for k, v in pa.items() if B.index(A.species[k].key) is not None}
    clicked = foodweb_view.draw(ui, gr.inflate(-20, -20), B, fw, app.selected, ratio, predicted)
    if clicked:
        app.selected = clicked
    # yan panel
    sr = pygame.Rect(gr.right + 14, rect.y, side_w, rect.h)
    c = card(app, sr, "BESİN AĞI ANALİZİ", "food_web")
    y = c.y
    leg = [((90, 200, 120), "Seçilen türün besin kaynağı"), ((235, 95, 85), "Seçilen türün avcısı"),
           (T.ORANGE, "Dolaylı etkilenen tür"), (T.YELLOW, "Seçilen tür")]
    for col, lab in leg:
        pygame.draw.circle(scr, col, (c.x + 8, y + 8), 6, 3)
        text(scr, lab, (c.x + 22, y), 12, T.TEXT)
        y += 20
    text(scr, "Oklar: besinden tüketiciye enerji akışı. Kalınlık: akış miktarı.", (c.x, y + 2), 11, T.MUTED, max_w=c.w)
    y += 18
    text(scr, "▲/▼: kontrole göre değişim veya çıkarma öngörüsü", (c.x, y + 2), 11, T.MUTED, max_w=c.w)
    y += 28
    for g, col in T.GROUP_COLORS.items():
        if g == "detritus":
            continue
        pygame.draw.circle(scr, col, (c.x + 8, y + 8), 6)
        text(scr, GROUP_NAMES[g], (c.x + 22, y), 12, T.TEXT)
        y += 19
    y += 10
    pygame.draw.line(scr, T.LINE, (c.x, y), (c.right, y))
    y += 10
    if not app.selected or B.index(app.selected) is None:
        paragraph(scr, "Ağdaki bir türe tıklayın: besinleri, avcıları ve çıkarılırsa etkilenecek türler vurgulanır.",
                  (c.x, y), c.w, 13, T.MUTED)
        return
    i = B.index(app.selected)
    sp = B.species[i]
    text(scr, sp.name, (c.x, y), 16, T.TEXT, bold=True, max_w=c.w)
    y += 24
    ks = fw["ks"]
    order = [k for k in np.argsort(-ks) if fw["alive"][k]]
    rank = order.index(i) + 1 if i in order else None
    text(scr, f"Trofik düzey: {fmt_float(fw['tl'][i], 2)}", (c.x, y), 13, T.MUTED)
    y += 20
    text(scr, f"Anahtar tür sırası: {rank if rank else '—'} / {len(order)}", (c.x, y), 13, T.MUTED)
    if help_icon(ui, (c.x + 230, y), CONCEPT_BY_KEY["keystone"].simple):
        app.open_concept("keystone")
    y += 28
    if predicted:
        title = "Bu tür çıkarılırsa (öngörü):" if B.pop.present[i] else "Çıkarılmanın öngörülen etkileri:"
        text(scr, title, (c.x, y), 13, T.TEXT, bold=True)
        y += 22
        items = sorted(predicted.items(), key=lambda kv: -abs(kv[1][0]))[:10]
        for k, (e, kind) in items:
            col = T.GREEN if e > 0 else T.RED
            text(scr, ("▲ " if e > 0 else "▼ ") + B.species[k].name, (c.x, y), 12, col, max_w=c.w - 80)
            text(scr, kind, (c.right, y), 11, T.DIM, anchor="topright")
            y += 19
            if y > c.bottom - 60:
                break
    paragraph(scr, "Öngörü: karışık trofik etki (MTI) analizi, doğrusal yaklaşım.", (c.x, c.bottom - 30), c.w, 11, T.DIM)


# ================================================================ BİYOÇEŞİTLİLİK
def draw_biodiversity(app, rect, dt):
    ui, scr = app.ui, app.screen
    A, B = app.engines()
    s = app.session
    ia, ib = A.indices(), B.indices()
    tiles = [
        ("Tür zenginliği", f"{ib['richness']}", f"{ia['richness']}", "biodiversity", ib["richness"] - ia["richness"]),
        ("Shannon H′", fmt_float(ib["shannon"]), fmt_float(ia["shannon"]), "shannon", ib["shannon"] - ia["shannon"]),
        ("Simpson D", fmt_float(ib["simpson"]), fmt_float(ia["simpson"]), "simpson", ib["simpson"] - ia["simpson"]),
        ("Eşitlik J", fmt_float(ib["evenness"]), fmt_float(ia["evenness"]), "evenness", ib["evenness"] - ia["evenness"]),
    ]
    stab_b, stab_a = s.stability("B", app.upto), s.stability("A", app.upto)
    tiles.append(("İstikrar (20 yıl)", fmt_float(stab_b) if stab_b is not None else "—",
                  fmt_float(stab_a) if stab_a is not None else "—", "model",
                  (stab_b - stab_a) if (stab_a is not None and stab_b is not None) else 0))
    tiles.append(("A–B benzerliği", f"%{s.similarity(app.upto)*100:.0f}", "Bray–Curtis", "model", 0))
    tw = (rect.w - 5 * 12) / 6
    for k, (lab, vb, va, hk, delta) in enumerate(tiles):
        r = pygame.Rect(rect.x + k * (tw + 12), rect.y, tw, 96)
        panel(scr, r, T.PANEL)
        text(scr, lab, (r.x + 14, r.y + 10), 12, T.MUTED)
        if help_icon(ui, (r.right - 26, r.y + 8), CONCEPT_BY_KEY[hk].simple):
            app.open_concept(hk)
        text(scr, vb, (r.x + 14, r.y + 32), 26, T.TEXT, bold=True)
        if k < 5:
            col = T.GREEN if delta > 1e-6 else (T.RED if delta < -1e-6 else T.MUTED)
            text(scr, f"Kontrol (A): {va}", (r.x + 14, r.y + 70), 11, col if s.modified else T.DIM)
        else:
            text(scr, "1 = aynı topluluk", (r.x + 14, r.y + 70), 11, T.DIM)
    y = rect.y + 110
    h1 = (rect.h - 110) * 0.5 - 6
    half = (rect.w - 12) / 2
    xs, yb = s.index_series("shannon", "B", app.upto)
    _, ya = s.index_series("shannon", "A", app.upto)
    c1 = card(app, pygame.Rect(rect.x, y, half, h1))
    charts.line_chart(ui, c1, [dict(label="Deney (B)", color=T.EXPERIMENT, xs=xs, ys=yb),
                               dict(label="Kontrol (A)", color=T.CONTROL, xs=xs, ys=ya, dashed=True)],
                      "Shannon çeşitlilik indeksi H′ (hayvan biyokütlesi)", "", SRC_MODEL, events=event_marks(app),
                      fmt=lambda v: fmt_float(v, 2))
    xs, yb = s.index_series("simpson", "B", app.upto)
    _, ya = s.index_series("simpson", "A", app.upto)
    c2 = card(app, pygame.Rect(rect.x + half + 12, y, half, h1))
    charts.line_chart(ui, c2, [dict(label="Deney (B)", color=T.EXPERIMENT, xs=xs, ys=yb),
                               dict(label="Kontrol (A)", color=T.CONTROL, xs=xs, ys=ya, dashed=True)],
                      "Simpson çeşitlilik indeksi D", "", SRC_MODEL, events=event_marks(app),
                      fmt=lambda v: fmt_float(v, 2))
    y2 = y + h1 + 12
    h2 = rect.bottom - y2
    # piramit
    groups = ["producer", "herbivore", "omnivore", "carnivore", "apex"]
    levels, comp = [], []
    for g in groups:
        vb = sum(B.B[i] for i, sp in enumerate(B.species) if sp.group == g and B.pop.present[i])
        va = sum(A.B[i] for i, sp in enumerate(A.species) if sp.group == g)
        if vb > 0 or va > 0:
            levels.append((GROUP_NAMES[g], vb, T.GROUP_COLORS[g]))
            comp.append(va)
    c3 = card(app, pygame.Rect(rect.x, y2, half * 0.8, h2))
    charts.pyramid(ui, c3, levels, "Biyokütle piramidi (B)", comp if s.modified else None)
    # risk tablosu
    c4 = card(app, pygame.Rect(rect.x + half * 0.8 + 12, y2, rect.w - half * 0.8 - 12, h2), "YEREL YOK OLMA RİSKİ (B, 50 yıl)",
              "extinction_risk")
    N = B.individuals()
    rows = []
    for i, sp in enumerate(B.species):
        if not sp.is_animal or sp.is_decomposer or not B.pop.present[i]:
            continue
        p = s.extinction_risk(sp.key, "B", app.upto)
        rows.append((p if p is not None else -1, i, sp))
    rows.sort(key=lambda r: -r[0])
    cols = [0, 0.42, 0.62, 0.80]
    hdr = ["Tür", "Popülasyon", "Olasılık", "Kategori"]
    for k, hname in enumerate(hdr):
        text(scr, hname, (c4.x + cols[k] * c4.w, c4.y), 11, T.DIM, bold=True)
    lr = pygame.Rect(c4.x, c4.y + 20, c4.w, c4.h - 20)
    off = ui.scroll_area("risk", lr, len(rows) * 22)
    ui.set_clip(lr)
    for k, (p, i, sp) in enumerate(rows):
        yy = lr.y + k * 22 - off
        alive = B.alive()[i]
        lab, col = bio.risk_category(p if p >= 0 else None, N[i] if alive else 0)
        rr = pygame.Rect(lr.x, yy, lr.w, 22)
        if ui.hover(rr):
            pygame.draw.rect(scr, T.PANEL2, rr)
        if ui.clicked(rr):
            app.selected = sp.key
        text(scr, sp.name, (c4.x, yy + 3), 12, T.TEXT, max_w=c4.w * 0.4)
        text(scr, pop_label(sp, pop_value(sp, N[i], B.B[i])) if alive else "—", (c4.x + cols[1] * c4.w, yy + 3), 12,
             T.MUTED)
        text(scr, f"{p*100:.1f} %" if p >= 0 else "—", (c4.x + cols[2] * c4.w, yy + 3), 12, T.TEXT)
        text(scr, lab, (c4.x + cols[3] * c4.w, yy + 3), 12, col, max_w=c4.w * 0.2)
    ui.set_clip(None)


# ================================================================ EVRİM
def draw_evolution(app, rect, dt):
    ui, scr = app.ui, app.screen
    A, B = app.engines()
    s = app.session
    lw = 270
    lc = card(app, pygame.Rect(rect.x, rect.y, lw, rect.h), "TÜR SEÇ")
    animals = [(i, sp) for i, sp in enumerate(B.species) if sp.is_animal and not sp.is_decomposer]
    others = [(i, sp) for i, sp in enumerate(B.species) if sp.is_producer]
    items = animals + others
    off = ui.scroll_area("evo_list", lc, len(items) * 34)
    ui.set_clip(lc)
    for k, (i, sp) in enumerate(items):
        r = pygame.Rect(lc.x, lc.y + k * 34 - off, lc.w - 8, 30)
        sel = sp.key == app.selected
        if sel or ui.hover(r):
            pygame.draw.rect(scr, T.PANEL3 if sel else T.PANEL2, r, border_radius=6)
        pygame.draw.circle(scr, T.GROUP_COLORS[sp.group], (r.x + 12, r.centery), 5)
        text(scr, sp.name, (r.x + 24, r.centery), 13, T.TEXT if B.alive()[i] else T.DIM, anchor="midleft",
             max_w=r.w - 30)
        if ui.clicked(r):
            app.selected = sp.key
    ui.set_clip(None)
    key = app.selected
    if not key or B.index(key) is None:
        return
    i = B.index(key)
    sp = B.species[i]
    evo = B.evo
    main = pygame.Rect(lc.right + 30, rect.y, rect.right - lc.right - 30, rect.h)
    # üst bilgi
    hdr = card(app, pygame.Rect(main.x, main.y, main.w, 112))
    text(scr, f"{sp.name} — kalıtsal özelliklerin evrimi", (hdr.x, hdr.y), 18, T.TEXT, bold=True)
    N = B.individuals()[i]
    ne = max(2, 0.1 * N)
    gens = evo.generations[i]
    gvar = np.mean(evo.G[i][evo.mask[i]] / evo.G0[i][evo.mask[i]]) if evo.mask[i].any() else 1.0
    stats = [("Geçen kuşak", f"{fmt_float(gens, 1)}"), ("Kuşak süresi", f"{fmt_float(sp.generation_time, 1)} yıl"),
             ("Etkili popülasyon (Ne)", fmt_num(ne) if sp.counts_individuals else "çok büyük"),
             ("Genetik varyans (başlangıca göre)", f"%{gvar*100:.0f}"),
             ("Uyumsuzluk yükü", f"{fmt_float(evo.lag[i], 3)} /yıl")]
    x = hdr.x
    for a, b in stats:
        text(scr, a, (x, hdr.y + 32), 11, T.MUTED)
        text(scr, b, (x, hdr.y + 48), 16, T.TEXT, bold=True)
        x += hdr.w / len(stats)
    for k, (hk, lab) in enumerate((("natural_selection", "Doğal seçilim"), ("drift", "Genetik sürüklenme"),
                                    ("heritability", "Kalıtım"), ("bottleneck", "Darboğaz"), ("adaptation", "Uyum"))):
        if ui.button((hdr.x + k * 128, hdr.bottom - 4, 120, 24), "? " + lab, "ghost", size=11):
            app.open_concept(hk)
    if N < 50 and sp.counts_individuals and B.alive()[i]:
        text(scr, "⚠ Küçük popülasyon: genetik sürüklenme güçlü, çeşitlilik hızla kaybolabilir (darboğaz).",
             (hdr.right, hdr.y), 12, T.ORANGE, anchor="topright")
    # özellik ızgarası
    gy = hdr.bottom + 34
    gh = main.bottom - gy - 46
    cols, rows = 3, 2
    cw = (main.w - (cols - 1) * 12) / cols
    ch = (gh - (rows - 1) * 12) / rows
    for t, tr in enumerate(TRAITS):
        r = pygame.Rect(main.x + (t % cols) * (cw + 12), gy + (t // cols) * (ch + 12), cw, ch)
        cc = card(app, r)
        applicable = evo.mask[i, t]
        text(scr, TRAIT_NAMES[tr], (cc.x, cc.y - 4), 13, T.TEXT if applicable else T.DIM, bold=True)
        if not applicable:
            paragraph(scr, "Bu tür için modellenmiyor.", (cc.x, cc.y + 22), cc.w, 12, T.DIM)
            continue
        z, z0, th = evo.z[i, t], evo.z0[i, t], evo.theta[i, t]
        sd = math.sqrt(evo.G[i, t] + evo.VE[i, t])
        cur = trait_display(tr, z)
        ini = trait_display(tr, z0)
        opt = trait_display(tr, th)
        unit = TRAIT_UNITS[tr]
        text(scr, f"{fmt_float(cur, 2)}", (cc.x, cc.y + 16), 20, T.TEXT, bold=True)
        text(scr, f"başlangıç {fmt_float(ini, 2)} · optimum {fmt_float(opt, 2)} ({unit})", (cc.x + 70, cc.y + 22), 11,
             T.MUTED, max_w=cc.w - 70)
        diff = th - z
        if abs(diff) > 0.02 * max(1e-9, sd):
            direction = "artış" if diff > 0 else "azalış"
            text(scr, f"Seçilim yönü: {direction}", (cc.x, cc.y + 44), 11, T.YELLOW)
        else:
            text(scr, "Dengeleyici seçilim (optimumda)", (cc.x, cc.y + 44), 11, T.DIM)
        xs, mean, sdv = s.trait_series(key, t, "B", app.upto)
        disp = [trait_display(tr, m) if m is not None else None for m in mean]
        lo = [trait_display(tr, m - d) if m is not None else None for m, d in zip(mean, sdv)]
        hi = [trait_display(tr, m + d) if m is not None else None for m, d in zip(mean, sdv)]
        ser = [dict(label="Ortalama (B)", color=T.SERIES[t % len(T.SERIES)], xs=xs, ys=disp, lo=lo, hi=hi)]
        if s.modified:
            xa, ma, _ = s.trait_series(key, t, "A", app.upto)
            ser.append(dict(label="Kontrol (A)", color=T.CONTROL, xs=xa,
                            ys=[trait_display(tr, m) if m is not None else None for m in ma], dashed=True))
        charts.line_chart(ui, pygame.Rect(cc.x - 6, cc.y + 62, cc.w + 6, cc.h - 62), ser, "", "", None,
                          legend=False, fmt=lambda v: fmt_float(v, 2), events=event_marks(app))
    paragraph(scr, "Bant: popülasyon içi fenotipik dağılım (±1 standart sapma). Bunlar MODEL SONUÇLARIDIR; gözlenmiş "
                   "araştırma verisi değildir. Kısa bir simülasyon gerçek dünyadaki evrimi kanıtlamaz.",
              (main.x, main.bottom - 36), main.w, 12, T.DIM)


# ================================================================ KARŞILAŞTIRMA
def draw_compare(app, rect, dt):
    ui, scr = app.ui, app.screen
    A, B = app.engines()
    s = app.session
    lw = rect.w * 0.52
    c = card(app, pygame.Rect(rect.x, rect.y, lw, rect.h), "TÜR BAZINDA FARK: DENEY (B) / KONTROL (A)")
    items = []
    unc = app.uncertainty
    for i, sp in enumerate(B.species):
        if sp.is_detritus:
            continue
        ia = A.index(sp.key)
        va = A.B[ia] if ia is not None else 0
        vb = B.B[i]
        if va <= 0 and vb <= 0:
            continue
        v = math.log2(vb / va) if va > 0 and vb > 0 else (math.inf if va <= 0 else -math.inf)
        rng = None
        if unc and sp.key in unc:
            lo, md, hi = unc[sp.key]
            f = lambda q: math.log2(q) if q > 0 and math.isfinite(q) else (-9 if q <= 0 else 9)
            rng = (f(lo), f(hi))
        col = T.GREEN if v > 0.05 else (T.RED if v < -0.05 else T.DIM)
        items.append((sp.name, v, col, rng))
    items.sort(key=lambda it: -abs(it[1]) if math.isfinite(it[1]) else -99)
    if not s.modified:
        paragraph(scr, "Henüz müdahale yok: A ve B aynı. Türler sayfasından bir tür ekleyin/çıkarın ya da çevreyi "
                       "değiştirin, ardından simülasyonu çalıştırın.", (c.x, c.y), c.w, 14, T.MUTED)
    else:
        charts.diverging_bars(ui, pygame.Rect(c.x, c.y, c.w, c.h - 60), items[:24], "", SRC_MODEL)
    # belirsizlik
    by = c.bottom - 40
    if app.unc_progress is not None and app.unc_progress < 1:
        bar(scr, pygame.Rect(c.x, by + 14, c.w - 200, 10), app.unc_progress)
        text(scr, "Belirsizlik analizi çalışıyor…", (c.x, by - 6), 12, T.MUTED)
    elif ui.button((c.x, by, 300, 36), "Belirsizlik analizi (8 çalışma, 30 yıl)", enabled=s.modified and app.live,
                   tip="Parametreleri rastgele değiştirerek (±%10–40) 30 yıl sonrası için sonuç aralığını gösterir"):
        _start_uncertainty(app)
    if unc:
        text(scr, "Çizgiler: 30 yıl sonrası için olası aralık", (c.x + 320, by + 10), 11, T.DIM)
    # sağ: özet ve seçili tür
    rx = rect.x + lw + 14
    rw = rect.right - rx
    sc = card(app, pygame.Rect(rx, rect.y, rw, 250), "ÖZET (KONTROL ↔ DENEY)")
    ia, ib = A.indices(), B.indices()
    ext_a = sum(1 for i, sp in enumerate(A.species) if A.extinct_flag[i])
    ext_b = sum(1 for i, sp in enumerate(B.species) if B.extinct_flag[i] and B.pop.present[i])
    rows = [("Tür zenginliği", ia["richness"], ib["richness"], "{:.0f}"),
            ("Shannon H′", ia["shannon"], ib["shannon"], "{:.3f}"),
            ("Simpson D", ia["simpson"], ib["simpson"], "{:.3f}"),
            ("Hayvan biyokütlesi (kg/km²)", ia["animal_biomass"], ib["animal_biomass"], None),
            ("Bitki biyokütlesi (kg/km²)", ia["plant_biomass"], ib["plant_biomass"], None),
            ("Yerel yok oluşlar", ext_a, ext_b, "{:.0f}"),
            ("Sıcaklık (°C)", ia["temperature"], ib["temperature"], "{:.1f}")]
    text(scr, "Kontrol (A)", (sc.x + sc.w * 0.55, sc.y), 11, T.CONTROL, bold=True)
    text(scr, "Deney (B)", (sc.x + sc.w * 0.78, sc.y), 11, T.GREEN, bold=True)
    y = sc.y + 20
    for lab, a, b, f in rows:
        fa = f.format(a).replace(".", ",") if f else fmt_num(a)
        fb = f.format(b).replace(".", ",") if f else fmt_num(b)
        text(scr, lab, (sc.x, y), 13, T.MUTED)
        text(scr, fa, (sc.x + sc.w * 0.55, y), 13, T.TEXT)
        col = T.TEXT if abs(b - a) < 1e-9 else (T.GREEN if b > a else T.RED)
        text(scr, fb, (sc.x + sc.w * 0.78, y), 13, col, bold=True)
        y += 24
    pc = card(app, pygame.Rect(rx, rect.y + 262, rw, rect.h - 262))
    if app.selected and B.index(app.selected) is not None:
        sp = SPECIES[app.selected]
        xs, yb = species_series(app, app.selected, "B")
        xa, ya = species_series(app, app.selected, "A")
        charts.line_chart(ui, pc, [dict(label="Deney (B)", color=T.EXPERIMENT, xs=xs, ys=yb),
                                   dict(label="Kontrol (A)", color=T.CONTROL, xs=xa, ys=ya, dashed=True)],
                          f"{sp.name}: senkronize karşılaştırma", "birey" if sp.counts_individuals else "kg/km²",
                          SRC_MODEL, events=event_marks(app), ymin=0)
    else:
        text(scr, "Grafik için bir tür seçin", pc.center, 14, T.MUTED, anchor="center")


def _start_uncertainty(app):
    from ..core.uncertainty import ensemble
    app.unc_progress = 0.0
    app.uncertainty = None
    sess = app.session

    def prog(p):
        app.unc_progress = p

    def work():
        res = ensemble(sess, years=30, runs=8, progress=prog)
        app.uncertainty = res
        app.unc_progress = 1.0
        app.toast("Belirsizlik analizi tamamlandı")

    threading.Thread(target=work, daemon=True).start()


# ================================================================ SENARYOLAR
def draw_scenarios(app, rect, dt):
    ui, scr = app.ui, app.screen
    lw = 400
    lc = card(app, pygame.Rect(rect.x, rect.y, lw, rect.h), "HAZIR DENEYLER")
    y = lc.y
    for sc in SCENARIOS:
        r = pygame.Rect(lc.x, y, lc.w, 92)
        sel = app.scenario_key == sc.key
        pygame.draw.rect(scr, T.PANEL3 if sel else (T.PANEL2 if ui.hover(r) else T.BG2), r, border_radius=8)
        if sel:
            pygame.draw.rect(scr, T.GREEN, r, 1, border_radius=8)
        text(scr, f"SENARYO {sc.number}", (r.x + 12, r.y + 8), 11, T.GREEN, bold=True)
        text(scr, REGIONS[sc.region].name, (r.right - 12, r.y + 8), 11, T.MUTED, anchor="topright", max_w=200)
        text(scr, sc.title, (r.x + 12, r.y + 26), 15, T.TEXT, bold=True, max_w=r.w - 24)
        paragraph(scr, sc.summary, (r.x + 12, r.y + 50), r.w - 24, 12, T.MUTED)
        if ui.clicked(r):
            app.scenario_key = sc.key
        y += 100
    sc = next(x for x in SCENARIOS if x.key == app.scenario_key)
    dr = pygame.Rect(lc.right + 30, rect.y, rect.right - lc.right - 30, rect.h)
    c = card(app, dr)
    text(scr, f"Senaryo {sc.number}: {sc.title}", (c.x, c.y), 22, T.TEXT, bold=True)
    text(scr, REGIONS[sc.region].name + f" · {sc.duration} yıl", (c.x, c.y + 32), 13, T.MUTED)
    y = c.y + 62
    half = (c.w - 30) / 2
    text(scr, "HİPOTEZ", (c.x, y), 11, T.GREEN, bold=True)
    h1 = paragraph(scr, sc.hypothesis, (c.x, y + 18), half, 13, T.TEXT)
    text(scr, "ADIMLAR", (c.x + half + 30, y), 11, T.GREEN, bold=True)
    yy = y + 18
    for st in sc.steps:
        yy += paragraph(scr, "• " + st, (c.x + half + 30, yy), half, 13, T.TEXT) + 2
    y = max(y + 18 + h1, yy) + 14
    running = app.scenario_run is not None and app.scenario_run.scenario.key == sc.key
    finished = running and app.scenario_run.done
    if not running:
        if ui.button((c.x, y, 240, 44), "▶  Senaryoyu başlat", "primary"):
            app.modal = {"type": "confirm", "title": "Senaryo başlatılsın mı?", "warning": False,
                         "lines": [f"{REGIONS[sc.region].name} yüklenecek; mevcut simülasyon ve değişiklikler silinecek.",
                                   "Senaryo, kontrol (A) ve deney (B) ekosistemlerini birlikte çalıştırır."],
                         "yes": "Başlat", "action": lambda: _start_scenario(app, sc)}
        y += 60
    else:
        run = app.scenario_run
        prog = min(1, app.session.t / sc.duration)
        bar(scr, pygame.Rect(c.x, y + 8, c.w - 260, 10), prog)
        text(scr, f"Yıl {app.session.t:.0f} / {sc.duration}" + (" — tamamlandı" if finished else ""),
             (c.x + c.w - 250, y + 2), 13, T.TEXT)
        y += 34
    # ölçülen sonuçlar
    text(scr, "ÖLÇÜLEN SONUÇLAR", (c.x, y), 11, T.GREEN, bold=True)
    y += 20
    if running:
        res = app.scenario_run.results()
        cols = [0, 0.45, 0.62, 0.80]
        for k, h in enumerate(["Gösterge", "Kontrol (A)", "Deney (B)", "Fark"]):
            text(scr, h, (c.x + cols[k] * c.w, y), 11, T.DIM, bold=True)
        y += 20
        for rrow in res:
            f = rrow["fmt"]
            text(scr, rrow["label"] + (f" ({rrow['unit']})" if rrow["unit"] else ""), (c.x, y), 13, T.TEXT,
                 max_w=c.w * 0.44)
            text(scr, f.format(rrow["a"]).replace(",", ".") if "," in f else f.format(rrow["a"]).replace(".", ","),
                 (c.x + cols[1] * c.w, y), 13, T.MUTED)
            text(scr, f.format(rrow["b"]).replace(",", ".") if "," in f else f.format(rrow["b"]).replace(".", ","),
                 (c.x + cols[2] * c.w, y), 13, T.TEXT)
            ch = rrow["change"]
            if ch is None:
                txt, col = "—", T.DIM
            else:
                txt, col = f"{ch:+.0f}%", (T.GREEN if ch > 1 else (T.RED if ch < -1 else T.MUTED))
            text(scr, txt, (c.x + cols[3] * c.w, y), 13, col, bold=True)
            y += 22
        if finished:
            y += 6
            text(scr, "Sonuç", (c.x, y), 13, T.GREEN, bold=True)
            y += 20
            y += paragraph(scr, sc.explanation, (c.x, y), c.w, 13, T.TEXT) + 6
    else:
        y += paragraph(scr, "Senaryo çalıştırıldığında göstergeler burada kontrol ve deney için karşılaştırmalı "
                            "olarak listelenir.", (c.x, y), c.w, 13, T.DIM) + 6
    y = max(y + 6, c.bottom - 120)
    text(scr, "GERÇEK DÜNYA ÖRNEĞİ", (c.x, y), 11, T.ORANGE, bold=True)
    y += 18
    y += paragraph(scr, sc.real_world, (c.x, y), c.w, 13, T.TEXT) + 4
    paragraph(scr, "Not: Senaryo sonuçları modelin varsayımlarına bağlıdır; gerçek olaylardaki sayıların aynısını "
                   "üretmesi beklenmez.", (c.x, c.bottom - 18), c.w, 11, T.DIM)


def _start_scenario(app, sc):
    app.load_region(sc.region, pre=sc.pre)
    app.scenario_run = ScenarioRun(sc, app.session)
    app.scenario_key = sc.key
    app.module = "scenarios"
    app.running = True
    if sc.focus:
        app.selected = sc.focus[0]


# ================================================================ ÖĞREN
def draw_learn(app, rect, dt):
    ui, scr = app.ui, app.screen
    lw = 300
    lc = card(app, pygame.Rect(rect.x, rect.y, lw, rect.h), "KAVRAMLAR")
    off = ui.scroll_area("learn", lc, len(CONCEPTS) * 36)
    ui.set_clip(lc)
    for k, c in enumerate(CONCEPTS):
        r = pygame.Rect(lc.x, lc.y + k * 36 - off, lc.w - 8, 32)
        if ui.button(r, c.title, "nav", active=app.learn_key == c.key, size=13):
            app.learn_key = c.key
    ui.set_clip(None)
    c = CONCEPT_BY_KEY[app.learn_key]
    dr = pygame.Rect(lc.right + 30, rect.y, rect.right - lc.right - 30, rect.h)
    cc = card(app, dr)
    text(scr, c.title, (cc.x, cc.y), 26, T.TEXT, bold=True)
    y = cc.y + 52
    for title, body, col in (("Basit açıklama", c.simple, T.GREEN), ("İleri açıklama", c.advanced, T.BLUE),
                             ("Gerçek dünya örneği", c.example, T.ORANGE)):
        r = pygame.Rect(cc.x, y, cc.w, 10)
        h = len(_wrap_lines(body, 16, cc.w - 40)) * 24 + 56
        r.h = h
        pygame.draw.rect(scr, T.BG2, r, border_radius=10)
        pygame.draw.rect(scr, col, (r.x, r.y, 5, r.h), border_radius=3)
        text(scr, title, (r.x + 22, r.y + 14), 15, col, bold=True)
        paragraph(scr, body, (r.x + 22, r.y + 40), cc.w - 40, 16, T.TEXT, 24)
        y += h + 16


def _wrap_lines(t, size, w):
    from .gui import wrap
    return wrap(t, size, w)


# ================================================================ MODEL
def draw_model(app, rect, dt):
    ui, scr = app.ui, app.screen
    lw = rect.w * 0.62
    c = card(app, pygame.Rect(rect.x, rect.y, lw, rect.h), "MODEL VARSAYIMLARI VE VERİ KALİTESİ", "model")
    off = ui.scroll_area("assump", c, 1200)
    ui.set_clip(c)
    y = c.y - off
    for title, body in ASSUMPTIONS:
        text(scr, title, (c.x, y), 15, T.TEXT, bold=True)
        y += 24
        y += paragraph(scr, body, (c.x, y), c.w - 10, 13, T.MUTED) + 14
    ui.set_clip(None)
    sr = pygame.Rect(rect.x + lw + 14, rect.y, rect.right - rect.x - lw - 14, rect.h)
    s = card(app, sr, "SİMÜLASYON AYARLARI")
    st = app.settings
    y = s.y + 24
    st.kv = ui.slider("kv", (s.x, y, s.w, 14), st.kv, 1.5, 10, lambda v: f"{v:.1f}", 0.5, T.BLUE,
                      "Savunmasızlık (yırtıcı etkisinin gücü)")
    y += 30
    paragraph(scr, "Düşük: kaynak (aşağıdan) kontrol · Yüksek: yırtıcı (yukarıdan) kontrol. Ecosim varsayılanı 2; "
                   "EvoLab 3 kullanır.", (s.x, y), s.w, 11, T.DIM)
    y += 46
    st.immigration = ui.checkbox((s.x, y, s.w, 26), "Komşu alanlardan göç", st.immigration,
                                 "Yerli türler çevre bölgelerden çok küçük oranda (yılda B*'ın %0,1'i) göç alır")
    y += 32
    st.disease = ui.checkbox((s.x, y, s.w, 26), "Hastalık salgınları", st.disease,
                             "Yoğunluk ve stresle olasılığı artan rastlantısal salgınlar")
    y += 32
    st.noise = ui.checkbox((s.x, y, s.w, 26), "Yıllar arası iklim değişkenliği", st.noise)
    y += 32
    st.evolution = ui.checkbox((s.x, y, s.w, 26), "Evrim (nicel genetik)", st.evolution)
    y += 40
    st.seed = int(ui.slider("seed", (s.x, y + 18, s.w, 14), st.seed, 1, 99, lambda v: f"{v:.0f}", 1, T.PURPLE,
                            "Rastgele sayı tohumu"))
    y += 60
    paragraph(scr, "Ayarlar bir sonraki yeniden başlatmada uygulanır.", (s.x, y), s.w, 12, T.MUTED)
    if ui.button((s.x, s.bottom - 44, s.w, 44), "Ayarlarla yeniden başlat", "primary"):
        key = app.session.region.key
        app.modal = {"type": "confirm", "title": "Yeniden başlatılsın mı?",
                     "lines": ["Simülasyon yeni ayarlarla baştan yüklenecek; tüm değişiklikler silinecek."],
                     "yes": "Yeniden başlat", "action": lambda: app.load_region(key)}
