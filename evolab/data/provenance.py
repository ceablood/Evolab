"""Kaynak kaydı (provenance): içe aktarılan her veri kümesinin kimliği ve meta verisi."""
from __future__ import annotations

import json
import threading
from dataclasses import asdict, dataclass, field

from .http import data_dir

STATUSES = {
    "source_verified": ("Kaynak doğrulandı", (76, 195, 138)),
    "cross_checked": ("Çapraz kontrol edildi", (88, 166, 255)),
    "partial": ("Kısmen doğrulandı", (230, 200, 80)),
    "insufficient": ("Yetersiz kanıt", (140, 158, 184)),
    "conflicting": ("Çelişkili gözlemler", (229, 83, 75)),
}

KINDS = {
    "observation": "Gözlem (gerçek kayıt)",
    "model": "Model tahmini",
    "prediction": "Simülasyon öngörüsü",
}


@dataclass
class DatasetRecord:
    id: str
    source_institution: str
    dataset_name: str
    retrieval_date: str
    observation_period: str
    coordinates: str                  # kapsanan alan (kutu ya da açıklama)
    spatial_resolution: str
    temporal_resolution: str
    units: str
    processing_method: str
    quality_flags: dict
    uncertainty: str
    license: str
    attribution: str
    reference: str                    # özgün veri kümesine bağlantı
    kind: str = "observation"
    subject: str = ""                 # ilgili tür / bölge
    verification: str = "insufficient"
    verification_notes: list = field(default_factory=list)
    from_cache: bool = False
    stale: bool = False


class Registry:
    def __init__(self):
        self._lock = threading.Lock()
        self.path = data_dir() / "registry.json"
        self.records: dict[str, DatasetRecord] = {}
        if self.path.exists():
            try:
                for d in json.loads(self.path.read_text(encoding="utf-8")):
                    self.records[d["id"]] = DatasetRecord(**d)
            except Exception:
                self.records = {}

    def put(self, rec: DatasetRecord):
        with self._lock:
            self.records[rec.id] = rec
            self.path.write_text(json.dumps([asdict(r) for r in self.records.values()], ensure_ascii=False, indent=1),
                                 encoding="utf-8")

    def all(self) -> list[DatasetRecord]:
        return sorted(self.records.values(), key=lambda r: r.retrieval_date, reverse=True)


REGISTRY: Registry | None = None


def registry() -> Registry:
    global REGISTRY
    if REGISTRY is None:
        REGISTRY = Registry()
    return REGISTRY
