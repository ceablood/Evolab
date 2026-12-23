"""EvolutionEngine — nicel genetik ile kuşaklar boyunca kademeli özellik evrimi.

Her tür ve her özellik için popülasyon ortalaması z̄, eklemeli genetik varyans G
ve çevresel varyans V_E izlenir.

  Seçilime tepki (Lande 1976; hareketli optimum, Bürger & Lynch 1995):
      Δz̄ = G · (θ − z̄) / (ω² + P)          (kuşak başına)     P = G + V_E
  Genetik sürüklenme:
      z̄ ← z̄ + N(0, G / Ne)                   (kuşak başına)
  Genetik varyansın değişimi:
      ΔG = −G / (2 Ne) + V_m                   (sürüklenmeyle kayıp + mutasyonla kazanç)
  Uyumsuzluk (gecikme) yükü → popülasyon modelinde ek ölüm:
      L = Σ (θ − z̄)² / (2 (ω² + P))          (kuşak başına; yıla çevrilir)

θ (optimum) çevreye göre hesaplanır. Özellik–çevre ilişkileri (ör. soğukta daha
kalın kürk, Bergmann kuralı) yerleşik ekolojik genellemelere dayanan
BASİTLEŞTİRİLMİŞ eğitim modelleridir; nicel değerler tahmindir.
Bireyler anında evrimleşmez: değişim yalnızca kuşaklar boyunca birikir.
"""
from __future__ import annotations

import numpy as np

from .species_db import Species

TRAITS = ["size", "fur", "t_opt", "cam", "noct", "gen"]
TRAIT_NAMES = {
    "size": "Vücut büyüklüğü",
    "fur": "Kürk / tüy kalınlığı",
    "t_opt": "Sıcaklık toleransı (optimum)",
    "cam": "Kamuflaj",
    "noct": "Gece aktifliği",
    "gen": "Beslenme genişliği (genelcilik)",
}
TRAIT_UNITS = {"size": "% kütle değişimi", "fur": "indeks 0–1", "t_opt": "°C", "cam": "indeks 0–1",
               "noct": "0 = gündüz · 1 = gece", "gen": "indeks 0–1"}
# fenotipik varyans, kalıtım derecesi (h²), seçilim genişliği (ω²)
P0 = np.array([0.04, 0.01, 1.0, 0.01, 0.01, 0.01])
H2 = np.array([0.40, 0.40, 0.25, 0.30, 0.20, 0.15])
OMEGA2 = np.array([0.25, 0.15, 9.0, 0.30, 0.30, 0.30])
LAG_SCALE = 0.25         # uyumsuzluğun ölüm oranına çevrilme katsayısı (tahmini)
VM_FRAC = 1e-3           # mutasyonel varyans / çevresel varyans (Lynch 1988)
NE_FRAC = 0.1            # Ne/N (Frankham 1995)


def applicable(sp: Species) -> np.ndarray:
    m = np.zeros(len(TRAITS), dtype=bool)
    if sp.is_detritus:
        return m
    m[2] = True                          # sıcaklık optimumu herkes için
    if sp.is_animal and not sp.is_decomposer:
        m[[0, 3, 4, 5]] = True
        m[1] = sp.has_insulation
    return m


def initial_traits(sp: Species, region_temp: float) -> np.ndarray:
    fur = float(np.clip(0.5 + (10 - sp.t_opt) / 40, 0, 1)) if sp.has_insulation else 0.0
    gen = min(1.0, len(sp.eats) / 5)
    return np.array([0.0, fur, sp.t_opt, sp.cam, sp.noct, gen])


class EvolutionModel:
    def __init__(self, species: list[Species], region):
        self.region = region
        self.z = np.array([initial_traits(s, region.temp) for s in species])
        self.z0 = self.z.copy()
        self.mask = np.array([applicable(s) for s in species])
        self.G = np.tile(H2 * P0, (len(species), 1))
        self.G0 = self.G.copy()
        self.VE = np.tile((1 - H2) * P0, (len(species), 1))
        self.gen_time = np.array([s.generation_time for s in species])
        self.generations = np.zeros(len(species))
        self.theta = self.z.copy()
        self.lag = np.zeros(len(species))

    def add(self, sp: Species):
        self.z = np.vstack([self.z, initial_traits(sp, self.region.temp)])
        self.z0 = np.vstack([self.z0, initial_traits(sp, self.region.temp)])
        self.mask = np.vstack([self.mask, applicable(sp)])
        self.G = np.vstack([self.G, H2 * P0])
        self.G0 = np.vstack([self.G0, H2 * P0])
        self.VE = np.vstack([self.VE, (1 - H2) * P0])
        self.gen_time = np.append(self.gen_time, sp.generation_time)
        self.generations = np.append(self.generations, 0.0)
        self.theta = np.vstack([self.theta, self.z[-1]])
        self.lag = np.append(self.lag, 0.0)

    def optimum(self, temperature: float, food_ratio: np.ndarray, pred_ratio: np.ndarray) -> np.ndarray:
        """Çevreye göre her özelliğin optimum değeri θ (basitleştirilmiş eşlemeler)."""
        t0 = self.region.temp
        dt = temperature - t0
        scarcity = np.clip(1 - food_ratio, 0, 1)
        dpred = np.clip(pred_ratio - 1, -1, 2)
        th = self.z0.copy()
        th[:, 0] = np.clip(-0.03 * dt - 0.4 * scarcity + 0.1 * dpred, -0.7, 0.7)   # Bergmann + kıtlık + avlanma
        th[:, 1] = np.clip(self.z0[:, 1] - dt / 20, 0, 1)                         # sıcak → ince kürk
        th[:, 2] = self.z0[:, 2] + dt                                             # yeni iklime uyum
        th[:, 3] = np.clip(self.z0[:, 3] + 0.3 * dpred, 0, 1)                      # avlanma → kamuflaj
        th[:, 4] = np.clip(self.z0[:, 4] + 0.05 * dt + 0.2 * dpred, 0, 1)          # sıcak/avlanma → gece
        th[:, 5] = np.clip(self.z0[:, 5] + 0.4 * scarcity, 0, 1)                   # kıtlık → genelcilik
        return th

    def step(self, years: float, temperature: float, n_individuals: np.ndarray, alive: np.ndarray,
             food_ratio: np.ndarray, pred_ratio: np.ndarray, noise: np.ndarray):
        theta = self.optimum(temperature, food_ratio, pred_ratio)
        self.theta = theta
        n_gen = years / self.gen_time
        ne = np.clip(NE_FRAC * n_individuals, 2, 1e6)
        p = self.G + self.VE
        resp = self.G * (theta - self.z) / (OMEGA2 + p)
        # birden fazla kuşak varsa üstel yaklaşım (aşmayı önler)
        k = 1 - np.power(np.clip(1 - self.G / (OMEGA2 + p), 0, 1), n_gen[:, None])
        dz = (theta - self.z) * k
        drift = noise * np.sqrt(np.maximum(self.G * n_gen[:, None] / ne[:, None], 0))
        upd = self.mask & alive[:, None]
        self.z = np.where(upd, self.z + dz + drift, self.z)
        self.z[:, [1, 3, 4, 5]] = np.clip(self.z[:, [1, 3, 4, 5]], 0, 1)
        self.z[:, 0] = np.clip(self.z[:, 0], -1.5, 1.5)
        dg = n_gen[:, None] * (-self.G / (2 * ne[:, None]) + VM_FRAC * self.VE)
        self.G = np.where(upd, np.maximum(self.G + dg, 1e-6 * P0), self.G)
        self.generations = self.generations + np.where(alive, n_gen, 0)
        # uyumsuzluk yükü (t_opt hariç: o doğrudan sıcaklık stresinde hesaplanır)
        cols = [0, 1, 3, 4, 5]
        load = ((theta - self.z) ** 2 / (2 * (OMEGA2 + p)))[:, cols] * self.mask[:, cols]
        self.lag = np.minimum(LAG_SCALE * load.sum(axis=1) / self.gen_time, 1.0)
        self.response = resp
        return self.lag

    def camouflage_multiplier(self) -> np.ndarray:
        """Kamuflaj başlangıca göre arttıkça avlanma saldırı hızı azalır (en çok %50)."""
        d = (self.z[:, 3] - self.z0[:, 3]) * self.mask[:, 3]
        return np.clip(1 - 0.5 * d, 0.5, 1.5)

    def t_opt(self) -> np.ndarray:
        return self.z[:, 2]

    def display_value(self, idx: int, t: int) -> float:
        v = self.z[idx, t]
        if TRAITS[t] == "size":
            return (np.exp(v) - 1) * 100
        return v


def display(trait: str, value: float) -> float:
    if trait == "size":
        return (np.exp(value) - 1) * 100
    return value
