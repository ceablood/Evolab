"""Veri katmanı testleri — ağ kullanmaz (doğrulama kuralları ve ad çıkarma)."""
from evolab.core.species_db import REGIONS, SPECIES
from evolab.data.gbif import GBIFProfile, _wkt, query_name
from evolab.data.verification import verify


def _prof(**kw):
    p = GBIFProfile("x", "X y", ok=True)
    p.match = dict(usageKey=1, matchType="EXACT", confidence=99, rank="SPECIES", status="ACCEPTED")
    for k, v in kw.items():
        setattr(p, k, v)
    return p


def test_query_names():
    assert query_name(SPECIES["wolf"]) == "Canis lupus"
    assert query_name(SPECIES["dingo"]) == "Canis lupus dingo"
    assert query_name(SPECIES["soil_microbes"]) is None
    assert query_name(SPECIES["sedge"]) == "Carex"


def test_native_with_regional_records_is_cross_checked():
    st, notes = verify(_prof(count=500, region_count=40), SPECIES["wolf"], REGIONS["na_grassland"])
    assert st == "cross_checked"


def test_native_without_regional_records_is_conflicting_not_absent():
    st, notes = verify(_prof(count=500, region_count=0), SPECIES["wolf"], REGIONS["na_grassland"])
    assert st == "conflicting"
    assert any("yokluk" in n or "olmadığı" in n for n in notes)


def test_fuzzy_match_is_partial_and_no_records_insufficient():
    p = _prof(count=10, region_count=1)
    p.match["matchType"] = "FUZZY"
    assert verify(p, SPECIES["wolf"], REGIONS["na_grassland"])[0] == "partial"
    assert verify(_prof(count=0), SPECIES["wolf"], REGIONS["na_grassland"])[0] == "insufficient"


def test_failed_fetch_is_insufficient():
    p = GBIFProfile("x", "X y", ok=False, error="URLError")
    assert verify(p, SPECIES["wolf"], REGIONS["na_grassland"])[0] == "insufficient"


def test_wkt_is_counter_clockwise_and_closed():
    w = _wkt(REGIONS["savanna"].outline)
    pts = [tuple(map(float, p.split())) for p in w[len("POLYGON(("):-2].split(",")]
    assert pts[0] == pts[-1]
    area = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(pts, pts[1:]))
    assert area > 0
