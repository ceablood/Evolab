"""EcosystemEngine — popülasyon dinamiği, evrim, çevre, hastalık ve müdahaleleri birleştirir."""
from __future__ import annotations

import copy
from dataclasses import dataclass, field

import numpy as np

from . import biodiversity as bio
from .evolution import EvolutionModel
from .foodweb import mixed_trophic_impact, keystoneness, trophic_levels, removal_effects, neighbors
from .population import Context, PopulationModel
from .species_db import DETRITUS, REGIONS, SPECIES, Region, Species

MAXN = 64   # rastgele sayı blokları sabit boyutta çekilir: kontrol ve deney aynı sayıları kullanır


@dataclass
class Settings:
    kv: float = 3.0                # savunmasızlık (1 = tabandan, ≫2 = tepeden kontrol)
    immigration: bool = True
    disease: bool = True
    noise: bool = True
    evolution: bool = True
    seed: int = 42


@dataclass
class Event:
    t: float
    text: str
    kind: str = "info"           # info / user / extinction / disease / scenario
    engine: str = "B"


@dataclass
class Environment:
    temp_offset: float = 0.0       # °C (anlık)
    warming_rate: float = 0.0      # °C / yıl (kademeli)
    warming_max: float = 0.0       # üst sınır (°C)
    warming_start: float = 0.0
    precip_change: float = 0.0     # oran (−0.5 … +0.5)
    habitat_loss: float = 0.0      # 0 … 0.8

    def temperature(self, base: float, t: float) -> float:
        w = 0.0
        if self.warming_rate:
            w = min(self.warming_max, max(0.0, (t - self.warming_start) * self.warming_rate))
        return base + self.temp_offset + w


class EcosystemEngine:
    def __init__(self, region: Region | str, settings: Settings | None = None, label: str = "B"):
        if isinstance(region, str):
            region = REGIONS[region]
        self.region = region
        self.settings = settings or Settings()
        self.label = label
        species = [DETRITUS] + [SPECIES[k] for k in region.densities]
        b0 = np.array([1.0] + [region.densities[k] for k in region.densities], dtype=float)
        self.pop = PopulationModel(species, b0, region, kv=self.settings.kv)
        self.B = self.pop.b_star.copy()
        self.evo = EvolutionModel(self.pop.species, region)
        self.env = Environment()
        self.rng = np.random.default_rng(self.settings.seed)
        self.t = 0.0
        self.events: list[Event] = []
        self.extinct_flag = np.zeros(self.n, dtype=bool)
        self.diag = None
        self._refresh_diag()

    # ------------------------------------------------------------ temel özellikler
    @property
    def species(self) -> list[Species]:
        return self.pop.species

    @property
    def n(self) -> int:
        return self.pop.n

    def index(self, key: str) -> int | None:
        for i, s in enumerate(self.species):
            if s.key == key:
                return i
        return None

    @property
    def temperature(self) -> float:
        return self.env.temperature(self.region.temp, self.t)

    def individuals(self, b: np.ndarray | None = None) -> np.ndarray:
        """Birey sayısı (sayılabilir türler) veya başlangıca göre ölçeklenmiş eşdeğer (×10 000)."""
        b = self.B if b is None else b
        out = np.zeros(self.n)
        for i, s in enumerate(self.species):
            if s.counts_individuals:
                out[i] = b[i] * self.region.area / s.mass
            elif not s.is_detritus:
                out[i] = b[i] / max(self.pop.b_star[i], 1e-12) * 10_000
        return out

    def alive(self) -> np.ndarray:
        n = self.individuals()
        a = (self.B > 0) & (n >= 2) & self.pop.present
        a[0] = False
        return a

    def animal_mask(self) -> np.ndarray:
        return np.array([s.is_animal and not s.is_decomposer for s in self.species])

    # ------------------------------------------------------------ simülasyon
    def _context(self, noise_draw: np.ndarray) -> Context:
        n = self.n
        noise = np.ones(n)
        if self.settings.noise:
            sig = self.region.variability
            noise = np.exp(sig * noise_draw[:n] - sig ** 2 / 2)
            noise[~self.pop.is_prod] = 1
        precip = max(0.2, 1 + self.env.precip_change)
        precip_factor = precip ** 0.5 if self.region.realm == "land" else 1.0
        return Context(
            temperature=self.temperature,
            precip_factor=precip_factor,
            capacity_factor=max(0.05, 1 - self.env.habitat_loss),
            noise=noise,
            cam_mult=self.evo.camouflage_multiplier() if self.settings.evolution else None,
            t_opt=self.evo.t_opt() if self.settings.evolution else None,
            lag=self.evo.lag if self.settings.evolution else None,
            immigration=self.settings.immigration,
        )

    def step(self, years: float = 1.0):
        noise_draw = self.rng.normal(size=MAXN)
        dis_u = self.rng.random(MAXN)
        dis_s = self.rng.random(MAXN)
        drift = self.rng.normal(size=(MAXN, 6))
        n = self.n
        ctx = self._context(noise_draw * np.sqrt(years))
        self.B, self.diag = self.pop.integrate(self.B, years, ctx)
        self.t += years

        # ---- hastalık salgınları (yoğunluk ve stresle artan olasılık)
        if self.settings.disease:
            ratio = self.B / np.maximum(self.pop.b_star, 1e-12)
            stress = self.diag["stress"] / np.maximum(self.pop.pb, 1e-9)
            for i, s in enumerate(self.species):
                if not s.is_animal or s.is_decomposer or self.B[i] <= 0:
                    continue
                p = (0.01 + 0.04 * max(0.0, ratio[i] - 1) + 0.1 * min(stress[i], 1.0)) * years
                if dis_u[i] < p:
                    kill = 0.1 + 0.25 * dis_s[i]
                    self.B[i] *= 1 - kill
                    self.events.append(Event(self.t, f"{s.name}: hastalık salgını (popülasyonun %{kill*100:.0f}'i)",
                                             "disease", self.label))

        # ---- yerel yok oluş
        ind = self.individuals()
        for i, s in enumerate(self.species):
            if s.is_detritus:
                continue
            gone = (ind[i] < 2) if s.counts_individuals else (self.B[i] < 1e-4 * self.pop.b_star[i])
            if gone and self.B[i] > 0:
                self.B[i] = 0.0
            if gone and not self.extinct_flag[i] and self.pop.present[i]:
                self.extinct_flag[i] = True
                self.events.append(Event(self.t, f"{s.name} bu bölgede yerel olarak yok oldu", "extinction",
                                         self.label))
            elif not gone and self.extinct_flag[i]:
                self.extinct_flag[i] = False
                self.events.append(Event(self.t, f"{s.name} göçle bölgeye geri döndü", "info", self.label))

        # ---- evrim
        if self.settings.evolution:
            food = np.where(self.pop.intake_star > 0,
                            self.diag["intake"] / np.maximum(self.pop.intake_star, 1e-12), 1.0)
            pstar = self.pop.predrate_star
            pred = np.where(pstar > 0, self.diag["predmort"] / np.maximum(pstar, 1e-12),
                            1 + self.diag["predmort"] / np.maximum(self.pop.pb, 1e-9))
            self.evo.step(years, self.temperature, self.individuals(), self.alive(), food, pred, drift[:n])

    def _refresh_diag(self):
        ctx = self._context(np.zeros(MAXN))
        _, _, self.diag = self.pop.rates(self.B, ctx)

    # ------------------------------------------------------------ müdahaleler
    def remove(self, key: str):
        i = self.index(key)
        if i is None:
            return
        self.pop.present[i] = False
        self.B[i] = 0.0
        self.events.append(Event(self.t, f"{self.species[i].name} ekosistemden çıkarıldı", "user", self.label))
        self._refresh_diag()

    def reduce(self, key: str, fraction: float):
        i = self.index(key)
        if i is None:
            return
        self.B[i] *= 1 - fraction
        self.events.append(Event(self.t, f"{self.species[i].name} popülasyonu %{fraction*100:.0f} azaltıldı",
                                 "user", self.label))
        self._refresh_diag()

    def add(self, key: str, amount: float):
        """amount: sayılabilir türlerde birey sayısı, diğerlerinde kg/km² biyokütle."""
        sp = SPECIES[key]
        i = self.index(key)
        if i is None:
            i = self.pop.introduce(sp, self.B)
            self.B = np.append(self.B, 0.0)
            self.evo.add(sp)
            self.extinct_flag = np.append(self.extinct_flag, False)
        self.pop.present[i] = True
        b_add = amount * sp.mass / self.region.area if sp.counts_individuals else amount
        self.B[i] += b_add
        self.extinct_flag[i] = False
        what = f"{amount:,.0f} birey" if sp.counts_individuals else f"{amount:,.0f} kg/km²"
        self.events.append(Event(self.t, f"{sp.name} eklendi ({what})", "user", self.label))
        self._refresh_diag()
        return i

    def set_environment(self, **kw):
        for k, v in kw.items():
            setattr(self.env, k, v)
        parts = []
        if "temp_offset" in kw:
            parts.append(f"sıcaklık {kw['temp_offset']:+.1f} °C")
        if "warming_rate" in kw and kw["warming_rate"]:
            parts.append(f"ısınma {kw['warming_rate']:+.2f} °C/yıl (en çok {self.env.warming_max:+.1f})")
        if "precip_change" in kw:
            parts.append(f"yağış {kw['precip_change']*100:+.0f}%")
        if "habitat_loss" in kw:
            parts.append(f"yaşam alanı kaybı %{kw['habitat_loss']*100:.0f}")
        if parts:
            self.events.append(Event(self.t, "Çevre değişti: " + ", ".join(parts), "user", self.label))
        self._refresh_diag()

    # ------------------------------------------------------------ analiz
    def current_diet(self) -> np.ndarray:
        q = self.diag["q"] if self.diag is not None else None
        dc = self.pop.dc0.copy()
        if q is not None:
            tot = q.sum(axis=0)
            for j in range(self.n):
                if tot[j] > 0:
                    dc[j] = q[:, j] / tot[j]
        return dc

    def foodweb(self) -> dict:
        dc = self.current_diet()
        alive = self.alive()
        alive_det = alive.copy()
        alive_det[0] = True
        q = self.diag["q"]
        tl = trophic_levels(dc)
        mti = mixed_trophic_impact(dc, q, alive_det)
        ks = keystoneness(mti, self.B, alive)
        return dict(dc=dc, tl=tl, mti=mti, ks=ks, q=q, alive=alive)

    def predicted_removal(self, key: str) -> dict:
        i = self.index(key)
        fw = self.foodweb()
        return removal_effects(fw["mti"], fw["dc"], i, fw["alive"] | (np.arange(self.n) == 0))

    def links_of(self, key: str) -> tuple[list[Species], list[Species]]:
        i = self.index(key)
        dc = self.current_diet()
        prey, preds = neighbors(dc, i)
        return [self.species[k] for k in prey], [self.species[k] for k in preds]

    def indices(self) -> dict:
        d = bio.indices(self.B, self.individuals(), self.alive(), self.animal_mask())
        d["plant_biomass"] = float(self.B[self.pop.is_prod].sum())
        d["temperature"] = self.temperature
        return d

    def clone(self) -> "EcosystemEngine":
        memo = {id(s): s for s in SPECIES.values()}
        memo[id(self.region)] = self.region
        return copy.deepcopy(self, memo)
