"""Açılır pencereler: tür ekleme/çıkarma, onay uyarıları, kavram açıklamaları, yardım."""
from __future__ import annotations

import math

import numpy as np
import pygame

from . import theme as T
from .gui import text, paragraph, panel, chip, fmt_num, fmt_float, bar
from ..core.education import CONCEPT_BY_KEY
from ..core.foodweb import can_eat
from ..core.species_db import SPECIES, REGIONS, GROUP_NAMES, IUCN_NAMES, CLASS_NAMES, compatibility, is_native


def _frame(app, w, h, title):
    r = pygame.Rect((T.W - w) // 2, (T.H - h) // 2, w, h)
    panel(app.screen, r, T.PANEL, radius=14, border=T.GREEN2)
    text(app.screen, title, (r.x + 24, r.y + 20), 20, T.TEXT, bold=True)
    if app.ui.button((r.right - 46, r.y + 14, 32, 32), "×", "ghost", size=20):
        app.modal = None
    return r


def draw_help(app):
    r = _frame(app, 720, 520, "EvoLab nasıl çalışır?")
    steps = [
        ("1. Dünya'yı keşfet", "3B küreyi sürükleyerek döndür, bir ekosistem bölgesi seç."),
        ("2. Ekosistemi yükle", "Bölgenin iklimi, türleri ve besin ağı yüklenir. İki kopya oluşur: "
                                "A (kontrol, hiç değişmez) ve B (deney)."),
        ("3. Müdahale et", "Türler sayfasından bir türü çıkar, popülasyonunu azalt ya da başka bir bölgeden tür "
                           "ekle. Çevreyi (sıcaklık, yağış, yaşam alanı) değiştirebilirsin."),
        ("4. Simülasyonu başlat", "Popülasyonlar her ~2 haftalık adımda, evrim ise kuşaklar boyunca hesaplanır."),
        ("5. Analiz et", "Besin ağı, biyoçeşitlilik indeksleri, evrim grafikleri ve A/B karşılaştırmasını incele."),
        ("6. Senaryoları dene", "Altı hazır deney ölçülebilir sonuçlar ve gerçek dünya örnekleri sunar."),
    ]
    y = r.y + 64
    for a, b in steps:
        text(app.screen, a, (r.x + 28, y), 15, T.GREEN, bold=True)
        y += 22
        y += paragraph(app.screen, b, (r.x + 28, y), r.w - 56, 14, T.TEXT) + 10
    if app.ui.button((r.right - 150, r.bottom - 56, 126, 40), "Anladım", "primary"):
        app.modal = None


def draw_confirm(app):
    m = app.modal
    lines = m.get("lines", [])
    h = 190 + sum(len(l) // 70 + 1 for l in lines) * 22
    r = _frame(app, 640, h, m["title"])
    y = r.y + 64
    if m.get("warning", True):
        pygame.draw.rect(app.screen, (70, 50, 20), (r.x + 24, y, r.w - 48, 4), border_radius=2)
        y += 14
    for ln in lines:
        y += paragraph(app.screen, ln, (r.x + 28, y), r.w - 56, 14, T.TEXT) + 6
    if app.ui.button((r.right - 290, r.bottom - 58, 120, 40), "Vazgeç"):
        app.modal = None
    if app.ui.button((r.right - 158, r.bottom - 58, 134, 40), m.get("yes", "Onayla"), m.get("kind", "primary")):
        action = m["action"]
        app.modal = None
        action()


def draw_concept(app):
    m = app.modal
    c = CONCEPT_BY_KEY[m["key"]]
    r = _frame(app, 680, 460, c.title)
    y = r.y + 62
    for title, body, col in (("Basit açıklama", c.simple, T.GREEN), ("İleri açıklama", c.advanced, T.BLUE),
                             ("Gerçek dünya örneği", c.example, T.ORANGE)):
        pygame.draw.rect(app.screen, col, (r.x + 24, y + 2, 4, 18), border_radius=2)
        text(app.screen, title, (r.x + 36, y), 15, col, bold=True)
        y += 26
        y += paragraph(app.screen, body, (r.x + 36, y), r.w - 70, 14, T.TEXT) + 16
    if app.ui.button((r.right - 140, r.bottom - 56, 116, 40), "Kapat", "primary"):
        app.modal = None


# ---------------------------------------------------------------- tür ekleme
def draw_add(app):
    m = app.modal
    ui, scr = app.ui, app.screen
    s = app.session
    region = s.region
    r = _frame(app, 1040, 700, "Tür ekle")
    left = pygame.Rect(r.x + 24, r.y + 62, 380, r.h - 86)
    m["query"] = ui.text_input("add_q", (left.x, left.y, left.w, 38), m.get("query", ""), "Tür ara (ör. kurt, tavşan)…")
    q = m["query"].lower().strip()
    cands = []
    for sp in SPECIES.values():
        if sp.is_detritus or not sp.is_animal or sp.is_decomposer:
            continue
        i = s.B.index(sp.key)
        if i is not None and s.B.pop.present[i] and s.B.B[i] > 0:
            continue
        if q and q not in sp.name.lower() and q not in sp.sci.lower():
            continue
        cands.append(sp)
    cands.sort(key=lambda sp: (not is_native(sp, region), not compatibility(sp, region)[0], sp.name))
    list_r = pygame.Rect(left.x, left.y + 48, left.w, left.h - 48)
    pygame.draw.rect(scr, T.BG2, list_r, border_radius=8)
    rh = 46
    off = ui.scroll_area("add_list", list_r, len(cands) * rh)
    ui.set_clip(list_r)
    for k, sp in enumerate(cands):
        row = pygame.Rect(list_r.x + 4, list_r.y + 4 + k * rh - off, list_r.w - 14, rh - 4)
        if row.bottom < list_r.y or row.y > list_r.bottom:
            continue
        ok, _ = compatibility(sp, region)
        sel = m.get("key") == sp.key
        if sel or ui.hover(row):
            pygame.draw.rect(scr, T.PANEL3 if sel else T.PANEL2, row, border_radius=6)
        pygame.draw.circle(scr, T.GROUP_COLORS[sp.group], (row.x + 14, row.centery), 6)
        text(scr, sp.name, (row.x + 28, row.y + 5), 14, T.TEXT if ok else T.DIM, max_w=row.w - 40)
        origin = "yerli (geri getirme)" if is_native(sp, region) else (
            "anavatanı: " + (REGIONS[sp.home].name if sp.home in REGIONS else "geniş yayılış"))
        text(scr, f"{sp.sci} · {origin}", (row.x + 28, row.y + 24), 11, T.MUTED, max_w=row.w - 40)
        if ui.clicked(row):
            m["key"] = sp.key
            m["amount"] = None
    ui.set_clip(None)
    # ayrıntı
    dr = pygame.Rect(left.right + 20, left.y, r.right - left.right - 44, left.h)
    key = m.get("key")
    if not key:
        paragraph(scr, "Soldan bir tür seçin. Türün ekolojik özellikleri, bu bölgede neleri yiyebileceği ve onu "
                       "kimlerin avlayabileceği burada gösterilir.", (dr.x, dr.y + 10), dr.w, 14, T.MUTED)
        return
    sp = SPECIES[key]
    ok, warns = compatibility(sp, region)
    y = dr.y
    text(scr, sp.name, (dr.x, y), 20, T.TEXT, bold=True)
    y += 28
    text(scr, sp.sci + "  ·  " + CLASS_NAMES.get(sp.cls, sp.cls) + "  ·  " + GROUP_NAMES[sp.group], (dr.x, y), 13,
         T.MUTED)
    y += 26
    y += paragraph(scr, sp.role, (dr.x, y), dr.w, 13, T.TEXT) + 8
    facts = [("Beslenme", sp.diet), ("Ortalama kütle", f"{fmt_num(sp.mass, 2)} kg"),
             ("Ömür", f"{fmt_float(sp.lifespan, 0)} yıl"), ("Üreme", f"{fmt_num(sp.fecundity, 1)} yavru/yıl, "
                                                               f"{fmt_float(sp.maturity, 1)} yaşında"),
             ("İdeal sıcaklık", f"{fmt_float(sp.t_opt, 0)} °C (±{fmt_float(sp.t_tol, 0)})"),
             ("IUCN", IUCN_NAMES.get(sp.iucn, sp.iucn))]
    for a, b in facts:
        text(scr, a, (dr.x, y), 13, T.MUTED)
        text(scr, b, (dr.x + 130, y), 13, T.TEXT, max_w=dr.w - 130)
        y += 21
    hab = set(region.habitats) | {"soil"}
    eng = s.B
    food = [o.name for o in eng.species if o.key != sp.key and not o.is_detritus and eng.pop.present[eng.index(o.key)]
            and can_eat(sp, o, hab) > 0]
    if can_eat(sp, eng.species[0], hab) > 0:
        food.append("leş/ölü madde")
    preds = [o.name for o in eng.species if o.eats and eng.pop.present[eng.index(o.key)] and can_eat(o, sp, hab) > 0]
    y += 6
    y += paragraph(scr, "Bu bölgede besinleri: " + (", ".join(food) if food else "YOK — besin bulamayacak"),
                   (dr.x, y), dr.w, 13, T.GREEN if food else T.RED) + 4
    y += paragraph(scr, "Bu bölgedeki olası avcıları: " + (", ".join(preds) if preds else "yok (doğal avcısı yok)"),
                   (dr.x, y), dr.w, 13, T.ORANGE if not preds else T.TEXT) + 8
    for w in warns:
        pygame.draw.circle(scr, T.YELLOW if ok else T.RED, (dr.x + 6, y + 9), 4)
        y += paragraph(scr, w, (dr.x + 18, y), dr.w - 18, 13, T.YELLOW if ok else T.RED) + 4
    if not ok:
        return
    # başlangıç popülasyonu
    unit = "birey" if sp.counts_individuals else "kg/km²"
    default = 100 if sp.counts_individuals else 100
    if m.get("amount") is None:
        m["amount"] = 2.0  # log10
    y = max(y + 10, dr.bottom - 110)
    m["amount"] = ui.slider("add_amount", (dr.x, y + 22, dr.w - 10, 14), m["amount"], 0.3, 6.0, None, 0.05,
                            label="Başlangıç popülasyonu")
    amount = round(10 ** m["amount"])
    text(scr, f"{fmt_num(amount)} {unit}", (dr.right - 10, y + 2), 14, T.TEXT, bold=True, anchor="topright")
    if ui.button((dr.right - 210, dr.bottom - 46, 200, 44), "Ekle…", "primary"):
        lines = [f"{sp.name} ({fmt_num(amount)} {unit}) deney ekosistemine (B) eklenecek. Kontrol (A) değişmeyecek."]
        if not is_native(sp, region):
            lines.append("Olası sonuçlar: yerli türlerle besin ve alan rekabeti, avcısı yoksa hızlı çoğalma, "
                         "saf avların hızla azalması, besin ağında zincirleme etkiler.")
        else:
            lines.append("Yerli bir türü geri getirmek, eksik ekolojik işlevi yeniden kazandırabilir; etkiler "
                         "popülasyon büyüdükçe birkaç kuşakta ortaya çıkar.")
        lines += warns
        app.modal = {"type": "confirm", "title": "Tür eklensin mi?", "lines": lines, "yes": "Ekle",
                     "action": lambda: _do_add(app, sp.key, amount)}


def _do_add(app, key, amount):
    app.session.add_species(key, amount)
    app.selected = key
    app._fw_cache = None
    app.toast(f"{SPECIES[key].name} eklendi")


# ---------------------------------------------------------------- tür çıkarma / azaltma
def draw_remove(app):
    m = app.modal
    ui, scr = app.ui, app.screen
    s = app.session
    eng = s.B
    key = m["key"]
    sp = SPECIES[key]
    i = eng.index(key)
    r = _frame(app, 900, 640, f"{sp.name}: çıkar veya azalt")
    fw = app.foodweb(eng)
    y = r.y + 62
    x = r.x + 28
    ks = fw["ks"]
    alive = fw["alive"]
    order = [k for k in np.argsort(-ks) if alive[k]]
    rank = order.index(i) + 1 if i in order else None
    prey = [eng.species[k].name for k in np.nonzero(fw["dc"][i] > 0.01)[0]]
    preds = [eng.species[k].name for k in np.nonzero(fw["dc"][:, i] > 0.01)[0]]
    text(scr, "EKOLOJİK ÖNEM", (x, y), 12, T.GREEN, bold=True)
    y += 22
    rows = [("Rol", sp.role), ("Trofik düzey", fmt_float(fw["tl"][i], 1)),
            ("Anahtar tür sıralaması", f"{rank}. / {len(order)} (Libralato indeksi)" if rank else "—"),
            ("Besinleri", ", ".join(prey) or "—"), ("Avcıları", ", ".join(preds) or "—")]
    for a, b in rows:
        text(scr, a, (x, y), 13, T.MUTED)
        y += paragraph(scr, b, (x + 170, y), r.w - 230, 13, T.TEXT) + 4
    y += 6
    text(scr, "ÖNGÖRÜLEN ETKİLER (çıkarılırsa, karışık trofik etki analizi)", (x, y), 12, T.GREEN, bold=True)
    y += 22
    pred = eng.predicted_removal(key)
    items = sorted(pred.items(), key=lambda kv: -abs(kv[1][0]))[:8]
    col_w = (r.w - 60) // 2
    for n_, (k, (e, kind)) in enumerate(items):
        cx = x + (n_ % 2) * col_w
        cy = y + (n_ // 2) * 24
        arrow = "▲ artabilir" if e > 0 else "▼ azalabilir"
        c = T.GREEN if e > 0 else T.RED
        text(scr, eng.species[k].name, (cx, cy), 13, T.TEXT, max_w=col_w - 150)
        text(scr, f"{arrow} ({kind})", (cx + col_w - 20, cy), 12, c, anchor="topright")
    y += ((len(items) + 1) // 2) * 24 + 8
    paragraph(scr, "Öngörüler doğrusal bir yaklaşımdır (Ulanowicz & Puccia 1990); gerçek simülasyon sonucu doğrusal "
                   "olmayan etkiler nedeniyle farklı olabilir.", (x, y), r.w - 56, 12, T.DIM)
    # seçenekler
    by = r.bottom - 150
    pygame.draw.line(scr, T.LINE, (r.x + 20, by - 10), (r.right - 20, by - 10))
    m["mode"] = ui.segmented((x, by, 380, 34), ["Tamamen çıkar", "Popülasyonu azalt"], m.get("mode", 0), 13)
    if m["mode"] == 1:
        m["frac"] = ui.slider("rm_frac", (x + 400, by + 18, 260, 14), m.get("frac", 0.5), 0.1, 0.95,
                              lambda v: f"%{v*100:.0f} azalt", 0.05, label="Azaltma oranı")
    if ui.button((r.right - 330, r.bottom - 58, 120, 40), "Vazgeç"):
        app.modal = None
    if ui.button((r.right - 196, r.bottom - 58, 172, 40), "Devam…", "danger"):
        if m["mode"] == 0:
            lines = [f"{sp.name} deney ekosisteminden (B) tamamen çıkarılacak ve dışarıdan göçle geri gelmeyecek.",
                     "Olası sonuçlar: besinlerinin artması, avcılarının azalması ve besin ağı boyunca dolaylı "
                     "etkiler. Bu tür anahtar bir türse etkiler çok büyük olabilir."]
            act = lambda: (s.remove_species(key), app.toast(f"{sp.name} çıkarıldı"))
        else:
            f = m.get("frac", 0.5)
            lines = [f"{sp.name} popülasyonu deney ekosisteminde (B) %{f*100:.0f} azaltılacak.",
                     "Tür toparlanabilir ya da (küçük popülasyonlarda) yok olma riski artabilir."]
            act = lambda: (s.reduce_species(key, f), app.toast(f"{sp.name} %{f*100:.0f} azaltıldı"))
        app.modal = {"type": "confirm", "title": "Değişiklik uygulansın mı?", "lines": lines, "yes": "Uygula",
                     "kind": "danger", "action": act}
