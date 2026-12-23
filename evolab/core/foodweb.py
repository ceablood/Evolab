"""FoodWebEngine — beslenme bağlantıları, trofik düzeyler, karışık trofik etki ve anahtar tür analizi.

Yöntemler:
  * Beslenme payları (diet composition, DC): türün beslenme etiketlerine, avın
    yaşam alanı örtüşmesine, boyut sınırlarına ve avın bolluğuna göre kurulur
    (basitleştirilmiş model).
  * Trofik düzey: TL_j = 1 + Σ_i DC_ji · TL_i  (Odum & Heald 1975; Ecopath).
  * Karışık trofik etki (MTI): Ulanowicz & Puccia (1990); Ecopath'te kullanılan biçim.
  * Anahtar tür indeksi: Libralato vd. (2006) KS_i = log10(ε_i · (1 − p_i)).
"""
from __future__ import annotations

import numpy as np

from .species_db import Species, VERTEBRATE_TAGS, PLANT_TAGS


def can_eat(pred: Species, prey: Species, habitats: set | None = None) -> float:
    """Avcının bu avı ne ağırlıkla yiyebileceğini döndürür (0 = yemez)."""
    if pred.key == prey.key or not pred.eats:
        return 0.0
    if prey.is_detritus:
        return pred.eats.get("detritus", 0.0) + pred.eats.get("carrion", 0.0)
    if pred.realm != prey.realm and not (set(pred.habitats) & set(prey.habitats)):
        return 0.0
    shared = set(pred.habitats) & set(prey.habitats)
    if habitats is not None:
        shared &= habitats
    if not shared:
        return 0.0
    w = 0.0
    tags = prey.food_tags
    for tag, weight in pred.eats.items():
        if tag in tags:
            if tag in VERTEBRATE_TAGS or (tag in ("invert",) and prey.mass > 1e-3):
                # yırtıcı-yırtıcı (intraguild) avlanma: yalnızca av yarı kütleden küçükse
                # yırtıcı-yırtıcı (intraguild) avlanma: karada memeli/kuş yırtıcılar besin olarak
                # modellenmez; denizde ve balık/sürüngen/amfibi yırtıcılarda av yarı kütleden küçük olmalı
                if prey.group in ("carnivore", "apex"):
                    if prey.realm == "land" and prey.cls in ("mammal", "bird"):
                        continue
                    if prey.mass > 0.5 * pred.mass or prey.group == "apex":
                        continue
                if prey.group == "omnivore" and prey.cls in ("mammal", "bird") and prey.mass > 0.5 * pred.mass:
                    continue
                hi = pred.mass * pred.max_prey
                lo = pred.mass * (1e-6 if pred.realm == "marine" else 0.002)
                if prey.mass > hi or prey.mass < lo:
                    continue
            w = max(w, weight)
    return w


def build_diet(species: list[Species], biomass: np.ndarray, region_habitats: set) -> np.ndarray:
    """DC[j, i]: j avcısının beslenmesinde i avının payı (satır toplamı 1)."""
    n = len(species)
    dc = np.zeros((n, n))
    for j, pred in enumerate(species):
        if not pred.eats:
            continue
        # etiket → (av indeksleri, ağırlıkları)
        tag_groups: dict[str, list[int]] = {}
        for i, prey in enumerate(species):
            if biomass[i] <= 0:
                continue
            if can_eat(pred, prey, region_habitats) <= 0:
                continue
            if prey.is_detritus:
                for t in ("detritus", "carrion"):
                    if t in pred.eats:
                        tag_groups.setdefault(t, []).append(i)
                continue
            for tag in pred.eats:
                if tag in prey.food_tags:
                    tag_groups.setdefault(tag, []).append(i)
        total_w = sum(pred.eats[t] for t in tag_groups)
        if total_w <= 0:
            continue
        for tag, idxs in tag_groups.items():
            share = pred.eats[tag] / total_w
            # etiket içinde av bolluğuyla orantılı (kütle ağırlıklı, karekökle yumuşatılmış)
            # bolluk (karekök) × omurgalı avlarda av kütlesi tercihi (büyük avcı büyük av seçer)
            weights = np.array([np.sqrt(biomass[i]) * (np.sqrt(species[i].mass) if tag in VERTEBRATE_TAGS else 1.0)
                                for i in idxs])
            weights = weights / weights.sum()
            for i, wi in zip(idxs, weights):
                dc[j, i] += share * wi
    # karşılıklı avlanma döngülerini kır: büyük olan küçüğü yer
    for j in range(n):
        for i in range(j + 1, n):
            if dc[j, i] > 0 and dc[i, j] > 0:
                if species[j].mass >= species[i].mass:
                    dc[i, j] = 0
                else:
                    dc[j, i] = 0
    s = dc.sum(axis=1, keepdims=True)
    s[s == 0] = 1
    return dc / s


def trophic_levels(dc: np.ndarray) -> np.ndarray:
    n = dc.shape[0]
    a = np.eye(n) - dc
    try:
        return np.linalg.solve(a, np.ones(n))
    except np.linalg.LinAlgError:
        tl = np.ones(n)
        for _ in range(50):
            tl = 1 + dc @ tl
        return tl


def mixed_trophic_impact(dc: np.ndarray, q: np.ndarray, alive: np.ndarray) -> np.ndarray:
    """M[i, j]: i'nin biyokütlesindeki küçük bir artışın j üzerindeki net (doğrudan+dolaylı) etkisi.

    q: tüketim matrisi Q[i, j] = j'nin i'den yıllık tüketimi.
    """
    n = dc.shape[0]
    pred_tot = q.sum(axis=1, keepdims=True)
    pred_tot[pred_tot == 0] = 1
    fc = q / pred_tot                      # FC[i, j]: i'nin avlanma kaybında j'nin payı
    qmat = dc.T - fc                       # q_ij = DC_ji − FC_ij
    mask = alive.astype(float)
    qmat = qmat * mask[:, None] * mask[None, :]
    try:
        m = np.linalg.inv(np.eye(n) - qmat) - np.eye(n)
    except np.linalg.LinAlgError:
        m = qmat.copy()
    m = np.clip(m, -1, 1)
    return m


def keystoneness(mti: np.ndarray, biomass: np.ndarray, alive: np.ndarray, skip: int = 0) -> np.ndarray:
    n = mti.shape[0]
    eps = np.zeros(n)
    for i in range(n):
        row = np.delete(mti[i], i)
        eps[i] = np.sqrt((row ** 2).sum())
    living = biomass.copy()
    living[skip] = 0
    p = living / max(living.sum(), 1e-12)
    ks = np.log10(np.maximum(eps * (1 - p), 1e-6))
    ks[~alive] = -6
    ks[skip] = -6
    return ks


def neighbors(dc: np.ndarray, idx: int) -> tuple[list[int], list[int]]:
    """(avlar, avcılar) indeks listeleri."""
    prey = [int(i) for i in np.nonzero(dc[idx] > 1e-6)[0]]
    preds = [int(j) for j in np.nonzero(dc[:, idx] > 1e-6)[0]]
    return prey, preds


def removal_effects(mti: np.ndarray, dc: np.ndarray, idx: int, alive: np.ndarray, threshold: float = 0.02):
    """Bir tür çıkarıldığında beklenen yön: −MTI[idx, j] (basit doğrusal öngörü).

    Döndürür: {j: (etki, 'doğrudan'|'dolaylı')}
    """
    prey, preds = neighbors(dc, idx)
    direct = set(prey) | set(preds)
    out = {}
    for j in range(mti.shape[0]):
        if j == idx or not alive[j]:
            continue
        e = -mti[idx, j]
        if j in direct or abs(e) >= threshold:
            out[j] = (float(e), "doğrudan" if j in direct else "dolaylı")
    return out
