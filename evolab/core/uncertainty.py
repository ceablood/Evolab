"""Belirsizlik analizi: parametreleri rastgele değiştirerek deney/kontrol farkının aralığını tahmin eder."""
from __future__ import annotations

import numpy as np

from .timeline import SimulationSession


def _jitter(engines, rng):
    """Aynı parametre değişikliğini kontrol ve deneye uygular (ortak indekslerde)."""
    n = min(e.n for e in engines)
    f_v = np.exp(rng.normal(0, 0.35, size=(n, n)))      # savunmasızlık ~ ±%40
    f_m0 = np.exp(rng.normal(0, 0.2, size=n))           # diğer ölümler ~ ±%20
    f_r = np.exp(rng.normal(0, 0.1, size=n))            # üretkenlik ~ ±%10
    seed = int(rng.integers(1, 10**9))
    for e in engines:
        e.pop.v[:n, :n] *= f_v
        e.pop.a[:n, :n] *= f_v
        e.pop.m0[:n] *= f_m0
        e.pop.r[:n] *= f_r
        e.rng = np.random.default_rng(seed)


def ensemble(session: SimulationSession, years: int = 30, runs: int = 8, seed: int = 7, progress=None) -> dict:
    """Her tür için B/A oranının dağılımı: {anahtar: (min, medyan, maks)}."""
    rng = np.random.default_rng(seed)
    ratios: dict[str, list[float]] = {}
    for r in range(runs):
        a = session.A.clone()
        b = session.B.clone()
        _jitter([a, b], rng)
        for _ in range(years):
            a.step(1.0)
            b.step(1.0)
        for i, sp in enumerate(b.species):
            if sp.is_detritus:
                continue
            ia = a.index(sp.key)
            va = a.B[ia] if ia is not None else 0.0
            vb = b.B[i]
            if va <= 0 and vb <= 0:
                ratio = 1.0
            elif va <= 0:
                ratio = float("inf")
            else:
                ratio = vb / va
            ratios.setdefault(sp.key, []).append(ratio)
        if progress:
            progress((r + 1) / runs)
    out = {}
    for k, xs in ratios.items():
        arr = np.array(xs)
        out[k] = (float(arr.min()), float(np.median(arr)), float(arr.max()))
    return out
