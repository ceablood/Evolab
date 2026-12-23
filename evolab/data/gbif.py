"""GBIF servisi: taksonomi eşleştirme, gözlem kayıtları, bölge içi sayım, yoğunluk haritası.

Belgeler: https://www.gbif.org/developer/summary · https://techdocs.gbif.org/en/openapi/
Atıf: GBIF.org — her kaydın kendi lisansı (CC0 1.0, CC BY 4.0, CC BY-NC 4.0) vardır.
"""
from __future__ import annotations

import io
import re
import time
import urllib.parse
from collections import Counter
from dataclasses import dataclass, field

from .http import Fetched, fetch
from .provenance import DatasetRecord, registry
from .verification import verify

from concurrent.futures import ThreadPoolExecutor

API = "https://api.gbif.org/v1"
USABLE_RANKS = ("SPECIES", "SUBSPECIES", "VARIETY", "GENUS", "FAMILY", "ORDER")


def kingdom_of(sp) -> str | None:
    tax = (sp.taxonomy or "") + " " + sp.cls
    if "Cnidaria" in tax or "Echinodermata" in tax or sp.is_animal:
        return "Animalia"
    if "Fungi" in tax:
        return "Fungi"
    if "Plantae" in tax or "Chlorophyta" in tax:
        return "Plantae"
    return None
MAPS = "https://api.gbif.org/v2/map/occurrence/density"

NAME_OVERRIDES = {
    "dingo": "Canis lupus dingo",
    "coral": "Acropora Oken, 1815",          # bitki cinsi Acropora ile ad çakışmasını önler
    "soil_microbes": None,
    "marine_bacteria": None,
    "detritus": None,
}

LICENSES = {
    "http://creativecommons.org/publicdomain/zero/1.0/legalcode": "CC0 1.0",
    "http://creativecommons.org/licenses/by/4.0/legalcode": "CC BY 4.0",
    "http://creativecommons.org/licenses/by-nc/4.0/legalcode": "CC BY-NC 4.0",
    "CC0_1_0": "CC0 1.0", "CC_BY_4_0": "CC BY 4.0", "CC_BY_NC_4_0": "CC BY-NC 4.0",
}

BASIS = {
    "HUMAN_OBSERVATION": "İnsan gözlemi", "PRESERVED_SPECIMEN": "Müze örneği", "MACHINE_OBSERVATION": "Cihaz gözlemi",
    "OCCURRENCE": "Kayıt", "MATERIAL_SAMPLE": "Materyal örneği", "OBSERVATION": "Gözlem",
    "FOSSIL_SPECIMEN": "Fosil örneği", "LIVING_SPECIMEN": "Canlı örnek (koleksiyon)", "MATERIAL_CITATION": "Yayın atfı",
}


def query_name(sp) -> str | None:
    """Tür kaydından GBIF'te aranacak bilimsel adı çıkarır (topluluklar için cins/familya)."""
    if sp.key in NAME_OVERRIDES:
        return NAME_OVERRIDES[sp.key]
    s = sp.sci.split(",")[0].split("(")[0].strip()
    s = s.replace("spp.", "").strip()
    if not s or s == "—" or not re.match(r"^[A-Z][a-z]+", s):
        return None
    words = s.split()
    return " ".join(words[:3])


@dataclass
class GBIFProfile:
    species_key: str
    query: str | None
    ok: bool = False
    error: str | None = None
    match: dict = field(default_factory=dict)
    count: int = 0
    region_count: int | None = None
    years: list = field(default_factory=list)        # [(yıl, sayı)]
    basis: list = field(default_factory=list)
    licenses: list = field(default_factory=list)
    countries: list = field(default_factory=list)
    points: list = field(default_factory=list)       # [(lon, lat, yıl)]
    density_png: tuple | None = None                 # (batı_png_bayt, doğu_png_bayt)
    fetched_at: float = 0.0
    from_cache: bool = False
    stale: bool = False
    record: DatasetRecord | None = None

    @property
    def taxon_key(self):
        return self.match.get("usageKey")


def _wkt(outline) -> str:
    pts = list(outline)
    # GBIF dış halka için saat yönünün tersini bekler
    area = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]))
    if area < 0:
        pts = pts[::-1]
    pts = pts + [pts[0]]
    return "POLYGON((" + ",".join(f"{x:g} {y:g}" for x, y in pts) + "))"


def _facet(data, name):
    for f in data.get("facets", []):
        if f["field"] == name:
            return [(c["name"], c["count"]) for c in f["counts"]]
    return []


def fetch_profile(sp, region, progress=None) -> GBIFProfile:
    q = query_name(sp)
    prof = GBIFProfile(sp.key, q)
    if not q:
        prof.error = "Bu kayıt bir tür değil, bir topluluk/grup; GBIF'te tek bir taksona karşılık gelmiyor."
        return prof
    steps = 5

    def step(k):
        if progress:
            progress(k / steps)

    params = {"scientificName": q, "verbose": "false"}
    king = kingdom_of(sp)
    if king:
        params["kingdom"] = king
    if len(q.split()) == 1:
        params["rank"] = "FAMILY" if q.endswith("idae") or q.endswith("aceae") else "GENUS"
        params["strict"] = "true"
    m = fetch(f"{API}/species/match?{urllib.parse.urlencode(params)}", "GBIF", max_age=30 * 86400)
    step(1)
    if m.data is None:
        prof.error = m.error
        return prof
    prof.match = m.data
    key = m.data.get("usageKey")
    if not key or m.data.get("matchType") == "NONE" or m.data.get("rank") not in USABLE_RANKS:
        prof.ok = True
        prof.error = ("GBIF omurga taksonomisinde kullanılabilir bir eşleşme bulunamadı"
                      + (f" (yalnızca {m.data.get('rank')} düzeyinde)." if m.data.get("rank") else "."))
        prof.record = _record(prof, sp, region, m)
        return prof
    base = f"{API}/occurrence/search?taxonKey={key}&hasCoordinate=true&hasGeospatialIssue=false"
    jobs = {
        "summary": (base + "&limit=0&facet=year&facet=basisOfRecord&facet=license&facet=country&facetLimit=400", False),
        "sample": (base + "&limit=300", False),
        "west": (f"{MAPS}/0/0/0@1x.png?srs=EPSG:4326&taxonKey={key}&style=classic.point", True),
        "east": (f"{MAPS}/0/1/0@1x.png?srs=EPSG:4326&taxonKey={key}&style=classic.point", True),
    }
    if region is not None and region.outline:
        jobs["region"] = (base + f"&limit=0&geometry={urllib.parse.quote(_wkt(region.outline))}", False)
    with ThreadPoolExecutor(max_workers=3) as ex:
        futs = {k: ex.submit(fetch, u, "GBIF haritaları" if b else "GBIF", 7 * 86400, b) for k, (u, b) in jobs.items()}
        res = {}
        for n_done, k in enumerate(futs, start=2):
            res[k] = futs[k].result()
            step(min(n_done, steps))
    s = res["summary"]
    if s.data is None:
        prof.error = s.error
        return prof
    prof.count = int(s.data.get("count", 0))
    prof.years = sorted((int(y), c) for y, c in _facet(s.data, "YEAR"))
    prof.basis = _facet(s.data, "BASIS_OF_RECORD")
    prof.licenses = _facet(s.data, "LICENSE")
    prof.countries = _facet(s.data, "COUNTRY")[:10]
    if "region" in res and res["region"].data is not None:
        prof.region_count = int(res["region"].data.get("count", 0))
    pts = []
    o = res["sample"]
    if prof.count:
        if o.data:
            for rec in o.data.get("results", []):
                if rec.get("decimalLongitude") is not None:
                    pts.append((rec["decimalLongitude"], rec["decimalLatitude"], rec.get("year")))
    prof.points = pts
    tiles = [res["west"].data, res["east"].data]
    prof.density_png = tuple(tiles) if all(tiles) else None
    step(steps)
    prof.ok = True
    prof.fetched_at = min(x.fetched_at for x in (m, s))
    prof.from_cache = m.from_cache and s.from_cache
    prof.stale = m.stale or s.stale
    prof.record = _record(prof, sp, region, s)
    return prof


def _record(prof: GBIFProfile, sp, region, f: Fetched) -> DatasetRecord:
    m = prof.match
    yrs = [y for y, _ in prof.years]
    lic = ", ".join(f"{LICENSES.get(k, k)}: {c}" for k, c in prof.licenses) or "—"
    key = m.get("usageKey")
    rec = DatasetRecord(
        id=f"gbif:{sp.key}",
        source_institution="GBIF Sekretaryası ve veri yayımlayan kurumlar",
        dataset_name=f"GBIF gözlem kayıtları — {m.get('scientificName', prof.query)}",
        retrieval_date=time.strftime("%Y-%m-%d %H:%M", time.localtime(prof.fetched_at or time.time())),
        observation_period=f"{min(yrs)}–{max(yrs)}" if yrs else "—",
        coordinates="Küresel (tüm kayıtlar); bölge sayımı: " + (region.name if region else "—"),
        spatial_resolution="Kayıt bazında nokta koordinatı (WGS84); belirsizlik kayda göre değişir",
        temporal_resolution="Olay bazlı (gün/ay/yıl, kayda göre)",
        units="Gözlem kaydı sayısı (birey sayısı değildir)",
        processing_method="GBIF yorumlanmış kayıtlar; filtre: koordinatlı (hasCoordinate) ve coğrafi sorunsuz "
                          "(hasGeospatialIssue=false). Taksonomi GBIF omurgasıyla eşleştirildi.",
        quality_flags=dict(matchType=m.get("matchType"), confidence=m.get("confidence"), rank=m.get("rank"),
                           taxonomicStatus=m.get("status")),
        uncertainty="Örnekleme yanlılığı (erişilebilir alanlar ve popüler türler fazla temsil edilir); kayıt "
                    "olmaması türün olmadığı anlamına gelmez.",
        license=lic,
        attribution=f"GBIF.org ({time.strftime('%d %B %Y', time.localtime(prof.fetched_at or time.time()))}) GBIF "
                    f"Occurrence Search https://www.gbif.org/occurrence/search?taxon_key={key}",
        reference=f"https://www.gbif.org/species/{key}" if key else "https://www.gbif.org",
        kind="observation",
        subject=f"{sp.name} ({sp.sci})",
        from_cache=prof.from_cache,
        stale=prof.stale,
    )
    status, notes = verify(prof, sp, region)
    rec.verification = status
    rec.verification_notes = notes
    registry().put(rec)
    return rec


def density_surface_arrays(prof: GBIFProfile):
    """İki EPSG:4326 karosunu tek bir 1024×512 RGBA dizisine birleştirir."""
    if not prof.density_png:
        return None
    from PIL import Image
    import numpy as np
    w = Image.open(io.BytesIO(prof.density_png[0])).convert("RGBA")
    e = Image.open(io.BytesIO(prof.density_png[1])).convert("RGBA")
    full = Image.new("RGBA", (w.width + e.width, w.height))
    full.paste(w, (0, 0))
    full.paste(e, (w.width, 0))
    return np.asarray(full)
