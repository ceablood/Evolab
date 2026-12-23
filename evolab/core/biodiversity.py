"""BiodiversityAnalytics — çeşitlilik indeksleri, istikrar ve yerel yok olma riski.

  Shannon  H' = −Σ p_i ln p_i
  Simpson  D  = 1 − Σ p_i²
  Pielou eşitliği J = H' / ln S
  p_i: hayvan türlerinin toplam hayvan biyokütlesi içindeki payı (bitkiler, ayrıştırıcılar ve
       ölü organik madde hariç; biyokütle temelli hesap — varsayım olarak belirtilir).

  Yerel yok olma olasılığı (Lande & Orzack 1988; Dennis vd. 1991 difüzyon yaklaşımı):
     log-popülasyon değişimlerinin ortalaması μ ve varyansı σ² son yıllardan tahmin edilir,
     yarı-yok olma eşiğine uzaklık d = ln(N / N_q):
     P(T ≤ t) = Φ((−d − μt)/(σ√t)) + exp(−2μd/σ²) · Φ((−d + μt)/(σ√t))
"""
from __future__ import annotations

import math

import numpy as np

QUASI_EXTINCTION = 10      # birey
HORIZON = 50               # yıl


def shares(biomass: np.ndarray, animal_mask: np.ndarray) -> np.ndarray:
    b = np.where(animal_mask, np.maximum(biomass, 0), 0)
    tot = b.sum()
    return b / tot if tot > 0 else b


def shannon(p: np.ndarray) -> float:
    p = p[p > 0]
    return float(-(p * np.log(p)).sum())


def simpson(p: np.ndarray) -> float:
    return float(1 - (p ** 2).sum())


def evenness(p: np.ndarray) -> float:
    s = int((p > 0).sum())
    return shannon(p) / math.log(s) if s > 1 else 0.0


def _phi(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def extinction_probability(series: list[float], horizon: float = HORIZON,
                           threshold: float = QUASI_EXTINCTION) -> float | None:
    """Yıllık popülasyon serisinden yarı-yok olma olasılığı. Veri azsa None."""
    xs = [x for x in series if x is not None]
    if len(xs) < 6:
        return None
    n_now = xs[-1]
    if n_now <= threshold:
        return 1.0
    logs = np.log(np.maximum(np.array(xs[-25:]), 1e-9))
    d_log = np.diff(logs)
    mu = float(d_log.mean())
    var = float(d_log.var(ddof=1)) if len(d_log) > 1 else 0.0
    var = max(var, 1e-4)  # en az ~%1 çevresel değişkenlik
    d = math.log(n_now / threshold)
    sd = math.sqrt(var * horizon)
    a = _phi((-d - mu * horizon) / sd)
    expo = -2 * mu * d / var
    b = math.exp(min(expo, 50)) * _phi((-d + mu * horizon) / sd) if expo < 50 else 0.0
    return float(min(1.0, max(0.0, a + b)))


def risk_category(p: float | None, n: float) -> tuple[str, tuple]:
    if n < 2:
        return "Yerel olarak yok oldu", (150, 150, 160)
    if p is None:
        return "Hesaplanıyor…", (140, 158, 184)
    if p >= 0.5:
        return "Kritik risk", (229, 83, 75)
    if p >= 0.2:
        return "Yüksek risk", (240, 136, 62)
    if p >= 0.05:
        return "Orta risk", (230, 200, 80)
    return "Düşük risk", (76, 195, 138)


def stability(total_series: list[float], window: int = 20) -> float | None:
    xs = np.array(total_series[-window:], dtype=float)
    if len(xs) < 5 or xs.mean() <= 0:
        return None
    cv = xs.std() / xs.mean()
    return float(1 / (1 + 5 * cv))


def bray_curtis_similarity(a: np.ndarray, b: np.ndarray) -> float:
    n = min(len(a), len(b))
    a = np.concatenate([a[:n], np.zeros(max(0, len(b) - n))]) if len(a) < len(b) else a
    b = np.concatenate([b[:n], np.zeros(max(0, len(a) - n))]) if len(b) < len(a) else b
    s = (a + b).sum()
    return float(1 - np.abs(a - b).sum() / s) if s > 0 else 1.0


def indices(biomass: np.ndarray, individuals: np.ndarray, alive: np.ndarray, animal_mask: np.ndarray) -> dict:
    p = shares(biomass * alive, animal_mask & alive)
    return dict(
        richness=int(alive.sum()),
        animal_richness=int((alive & animal_mask).sum()),
        shannon=shannon(p),
        simpson=simpson(p),
        evenness=evenness(p),
        animal_biomass=float((biomass * (alive & animal_mask)).sum()),
    )
