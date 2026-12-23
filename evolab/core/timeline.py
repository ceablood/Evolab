"""SimulationTimeline ve SimulationSession — kontrol (A) ve deney (B) ekosistemlerini birlikte yürütür.

A: özgün ekosistem (müdahale yok). B: kullanıcının değiştirdiği ekosistem.
İkisi aynı rastgele sayı tohumunu ve aynı çevre varsayımlarını paylaşır; böylece
farklar yalnızca kullanıcının müdahalelerinden kaynaklanır.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from . import biodiversity as bio
from .ecosystem import EcosystemEngine, Event, Settings
from .species_db import REGIONS, Region


@dataclass
class EngineSnapshot:
    B: np.ndarray
    N: np.ndarray
    alive: np.ndarray
    present: np.ndarray
    z: np.ndarray
    G: np.ndarray
    theta: np.ndarray
    gain: np.ndarray
    loss: np.ndarray
    indices: dict
    temperature: float


@dataclass
class Snapshot:
    t: float
    A: EngineSnapshot
    B: EngineSnapshot


def _snap(e: EcosystemEngine) -> EngineSnapshot:
    d = e.diag
    return EngineSnapshot(
        B=e.B.copy(), N=e.individuals(), alive=e.alive(), present=e.pop.present.copy(),
        z=e.evo.z.copy(), G=e.evo.G.copy(), theta=e.evo.theta.copy(),
        gain=d["gain"].copy(), loss=d["loss"].copy(), indices=e.indices(), temperature=e.temperature)


class SimulationSession:
    MAX_CHECKPOINTS = 2000

    def __init__(self, region: Region | str, settings: Settings | None = None, pre=None):
        if isinstance(region, str):
            region = REGIONS[region]
        self.region = region
        self.settings = settings or Settings()
        self.pre = pre                      # her iki ekosisteme de uygulanan başlangıç değişikliği (senaryo)
        self.reset()

    # ------------------------------------------------------------ yaşam döngüsü
    def reset(self):
        self.A = EcosystemEngine(self.region, self.settings, label="A")
        self.B = EcosystemEngine(self.region, self.settings, label="B")
        if self.pre:
            self.pre(self.A)
            self.pre(self.B)
            for e in (self.A, self.B):
                for ev in e.events:
                    ev.kind = "scenario"
        self.snapshots: list[Snapshot] = []
        self.checkpoints: list[tuple] = []
        self.modified = False
        self._record()

    def _record(self):
        self.snapshots.append(Snapshot(self.B.t, _snap(self.A), _snap(self.B)))
        self.checkpoints.append((self.A.clone(), self.B.clone(), self.modified))
        if len(self.checkpoints) > self.MAX_CHECKPOINTS:
            # eski kontrol noktalarını seyrelt (anlık görüntüler korunur)
            self.checkpoints[len(self.checkpoints) - self.MAX_CHECKPOINTS - 1] = None

    def step(self, years: float = 1.0):
        self.A.step(years)
        self.B.step(years)
        self._record()

    @property
    def t(self) -> float:
        return self.B.t

    def restore(self, index: int) -> bool:
        """Zaman çizelgesinde geri dönüp bu noktadan devam eder (sonrası silinir)."""
        cp = self.checkpoints[index]
        if cp is None:
            return False
        a, b, mod = cp
        self.A, self.B, self.modified = a.clone(), b.clone(), mod
        self.snapshots = self.snapshots[: index + 1]
        self.checkpoints = self.checkpoints[: index + 1]
        return True

    # ------------------------------------------------------------ müdahaleler (yalnız B)
    def _after_change(self):
        self.modified = True
        self.snapshots[-1] = Snapshot(self.B.t, _snap(self.A), _snap(self.B))
        self.checkpoints[-1] = (self.A.clone(), self.B.clone(), self.modified)

    def add_species(self, key: str, amount: float):
        self.B.add(key, amount)
        self._after_change()

    def remove_species(self, key: str):
        self.B.remove(key)
        self._after_change()

    def reduce_species(self, key: str, fraction: float):
        self.B.reduce(key, fraction)
        self._after_change()

    def set_environment(self, **kw):
        self.B.set_environment(**kw)
        self._after_change()

    # ------------------------------------------------------------ sorgular
    def events(self, upto: float | None = None) -> list[Event]:
        ev = [e for e in self.B.events] + [e for e in self.A.events if e.kind == "extinction"]
        if upto is not None:
            ev = [e for e in ev if e.t <= upto + 1e-9]
        return sorted(ev, key=lambda e: e.t)

    def series(self, key: str, which: str = "B", field: str = "N", upto: int | None = None):
        """Bir türün zaman serisi (yıllar, değerler). Tür henüz yoksa değer None."""
        eng = self.A if which == "A" else self.B
        idx = eng.index(key)
        snaps = self.snapshots[: (upto + 1) if upto is not None else None]
        xs, ys = [], []
        for s in snaps:
            es = s.A if which == "A" else s.B
            xs.append(s.t)
            if idx is None or idx >= len(es.B):
                ys.append(None)
            else:
                ys.append(float(getattr(es, field)[idx]))
        return xs, ys

    def trait_series(self, key: str, trait: int, which: str = "B", upto: int | None = None):
        eng = self.A if which == "A" else self.B
        idx = eng.index(key)
        snaps = self.snapshots[: (upto + 1) if upto is not None else None]
        xs, mean, sd = [], [], []
        for s in snaps:
            es = s.A if which == "A" else s.B
            xs.append(s.t)
            if idx is None or idx >= len(es.z):
                mean.append(None)
                sd.append(None)
            else:
                mean.append(float(es.z[idx, trait]))
                sd.append(float(np.sqrt(es.G[idx, trait] + eng.evo.VE[idx, trait])))
        return xs, mean, sd

    def index_series(self, name: str, which: str = "B", upto: int | None = None):
        snaps = self.snapshots[: (upto + 1) if upto is not None else None]
        xs = [s.t for s in snaps]
        ys = [(s.A if which == "A" else s.B).indices[name] for s in snaps]
        return xs, ys

    def extinction_risk(self, key: str, which: str = "B", upto: int | None = None) -> float | None:
        _, ys = self.series(key, which, "N", upto)
        ys = [y for y in ys if y is not None]
        if not ys:
            return None
        if ys[-1] < 2:
            return 1.0
        return bio.extinction_probability(ys)

    def stability(self, which: str = "B", upto: int | None = None) -> float | None:
        _, ys = self.index_series("animal_biomass", which, upto)
        return bio.stability(ys)

    def similarity(self, upto: int | None = None) -> float:
        s = self.snapshots[upto if upto is not None else -1]
        return bio.bray_curtis_similarity(s.A.B[1:], s.B.B[1:])
