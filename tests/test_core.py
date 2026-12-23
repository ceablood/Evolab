import math

import numpy as np
import pytest

from evolab.core import biodiversity as bio
from evolab.core.ecosystem import EcosystemEngine, Settings
from evolab.core.population import Context
from evolab.core.scenarios import SCENARIOS, ScenarioRun
from evolab.core.species_db import REGIONS, SPECIES, compatibility
from evolab.core.timeline import SimulationSession

QUIET = Settings(noise=False, disease=False, immigration=False)
STATIC = Settings(noise=False, disease=False, immigration=False, evolution=False)


@pytest.mark.parametrize("region", list(REGIONS))
def test_baseline_is_mass_balanced_equilibrium(region):
    e = EcosystemEngine(region, QUIET)
    r, inflow, _ = e.pop.rates(e.B, Context(temperature=e.temperature, immigration=False))
    net = r + inflow / np.maximum(e.B, 1e-12)
    assert np.abs(net).max() < 1e-6, [s.key for s, x in zip(e.species, net) if abs(x) > 1e-6]


@pytest.mark.parametrize("region", list(REGIONS))
def test_baseline_is_stable(region):
    e = EcosystemEngine(region, STATIC)
    b0 = e.B.copy()
    for _ in range(40):
        e.step(1.0)
    assert not e.extinct_flag.any()
    assert np.allclose(e.B[1:], b0[1:], rtol=0.02)


def test_every_consumer_has_food():
    for rk in REGIONS:
        e = EcosystemEngine(rk, QUIET)
        for j, sp in enumerate(e.species):
            if sp.eats:
                assert e.pop.dc0[j].sum() > 0.99, (rk, sp.key)


def test_wolf_removal_triggers_trophic_cascade():
    a = EcosystemEngine("na_grassland", QUIET)
    b = EcosystemEngine("na_grassland", QUIET)
    b.remove("wolf")
    for _ in range(40):
        a.step(1.0)
        b.step(1.0)
    elk = lambda e: e.B[e.index("elk")]
    willow = lambda e: e.B[e.index("willow_aspen")]
    assert elk(b) > elk(a) * 1.1
    assert willow(b) < willow(a)


def test_cane_toad_harms_naive_predators():
    a = EcosystemEngine("australia", QUIET)
    b = EcosystemEngine("australia", QUIET)
    b.add("cane_toad", 100_000)
    for _ in range(30):
        a.step(1.0)
        b.step(1.0)
    q = lambda e: e.B[e.index("quoll")]
    assert q(b) < 0.2 * q(a)


def test_incompatible_realm_is_blocked():
    ok, msgs = compatibility(SPECIES["orca"], REGIONS["savanna"])
    assert not ok and msgs


def test_evolution_is_gradual_and_tracks_warming():
    e = EcosystemEngine("arctic", QUIET)
    i = e.index("lemming")
    z0 = e.evo.z[i, 2]
    e.set_environment(temp_offset=3.0)
    e.step(1.0)
    first = e.evo.z[i, 2] - z0
    for _ in range(30):
        e.step(1.0)
    total = e.evo.z[i, 2] - z0
    assert 0 < first < 0.5            # tek yılda küçük değişim
    assert total > first              # kuşaklar boyunca birikir
    assert total < 3.0                # optimuma anında ulaşmaz


def test_diversity_indices():
    p = np.array([0.25, 0.25, 0.25, 0.25])
    assert math.isclose(bio.shannon(p), math.log(4))
    assert math.isclose(bio.simpson(p), 0.75)
    assert math.isclose(bio.evenness(p), 1.0)


def test_extinction_probability_behaviour():
    declining = [1000 * 0.8 ** t for t in range(20)]
    stable = [1000 + (5 if t % 2 else -5) for t in range(20)]
    assert bio.extinction_probability(declining) > 0.9
    assert bio.extinction_probability(stable) < 0.05


def test_session_restore_and_identical_control():
    s = SimulationSession("savanna", Settings(seed=3))
    for _ in range(5):
        s.step(1.0)
    assert np.allclose(s.A.B, s.B.B)           # müdahale yokken A ve B aynı
    s.remove_species("lion")
    for _ in range(5):
        s.step(1.0)
    assert not np.allclose(s.A.B, s.B.B)
    assert s.restore(3)
    assert s.t == pytest.approx(3.0)
    assert len(s.snapshots) == 4


def test_scenarios_run_to_completion():
    sc = SCENARIOS[1]
    sess = SimulationSession(sc.region, Settings(), pre=sc.pre)
    run = ScenarioRun(sc, sess)
    while not run.done:
        run.advance(1.0)
    res = run.results()
    assert len(res) == len(sc.metrics)
    assert sess.t >= sc.duration
