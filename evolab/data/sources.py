"""Veri kaynakları kataloğu ve erişim/kimlik doğrulama gereksinimleri.

API anahtarları yalnızca ortam değişkenlerinden ya da kullanıcının yerel
.evolab_data/config.json dosyasından okunur; kodda veya depoda tutulmaz.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass

from .http import data_dir


@dataclass(frozen=True)
class Source:
    key: str
    name: str
    institution: str
    use: str
    url: str
    docs: str
    auth: str                 # "none" | "key" | "account" | "manual"
    env_var: str | None
    how_to: str
    status: str               # "active" | "planned" | "import"


SOURCES = [
    Source("gbif", "GBIF Occurrence & Species API", "Global Biodiversity Information Facility",
           "Tür gözlem kayıtları, taksonomi, coğrafi dağılım, gözlem tarihleri, yoğunluk haritaları",
           "https://api.gbif.org/v1/", "https://www.gbif.org/developer/summary", "none", None,
           "Okuma için kimlik doğrulama gerekmez. Kayıtların lisansları (CC0, CC BY, CC BY-NC) kayıt bazında "
           "gösterilir ve atıf yapılır.", "active"),
    Source("gibs", "NASA GIBS (WMTS)", "NASA EOSDIS", "Uydu görüntüsü katmanları, MODIS NDVI/EVI, zamana bağlı haritalar",
           "https://gibs.earthdata.nasa.gov/wmts/", "https://nasa-gibs.github.io/gibs-api-docs/", "none", None,
           "Görselleştirme katmanları için anahtar gerekmez. Bir sonraki sürümde eklenecek.", "planned"),
    Source("firms", "NASA FIRMS", "NASA LANCE / FIRMS", "Aktif yangın tespitleri, konum, tarih",
           "https://firms.modaps.eosdis.nasa.gov/api/", "https://firms.modaps.eosdis.nasa.gov/", "key",
           "FIRMS_MAP_KEY", "Ücretsiz MAP_KEY gerekir: firms.modaps.eosdis.nasa.gov/api/map_key adresinden e-posta "
           "ile alınır, FIRMS_MAP_KEY ortam değişkenine yazılır.", "planned"),
    Source("appeears", "NASA AppEEARS (MODIS, Landsat, GEDI alt kümeleri)", "NASA LP DAAC / Earthdata",
           "NDVI/EVI zaman serileri, kanopi yüksekliği (GEDI), arazi örtüsü (Landsat)",
           "https://appeears.earthdatacloud.nasa.gov/api/", "https://earthdata.nasa.gov/data/tools/appeears",
           "account", "EARTHDATA_TOKEN", "Ücretsiz NASA Earthdata Login hesabı ve oturum belirteci gerekir "
           "(urs.earthdata.nasa.gov). İstekler kuyruğa alınır ve dakikalar sürebilir.", "planned"),
    Source("iucn", "IUCN Red List API v4", "IUCN", "Koruma durumu, tehdit kategorileri, popülasyon eğilimi",
           "https://api.iucnredlist.org/api/v4/", "https://api.iucnredlist.org/", "key", "IUCN_API_TOKEN",
           "Ücretsiz ancak başvuru ile verilen bir API belirteci gerekir; ticari olmayan kullanım koşulları geçerlidir. "
           "Belirteç yokken uygulamadaki IUCN kategorileri yayımlanmış değerlendirmelerden elle girilmiştir.",
           "planned"),
    Source("nuh", "Nuh'un Gemisi Ulusal Biyoçeşitlilik Veri Tabanı", "T.C. Tarım ve Orman Bakanlığı",
           "Türkiye tür kayıtları, endemik türler, envanter istatistikleri",
           "https://nuhungemisi.tarimorman.gov.tr/public/istatistik", "https://nuhungemisi.tarimorman.gov.tr/",
           "manual", None, "Belgelenmiş herkese açık bir API bulunmamaktadır. Planlanan iş akışı: kamuya açık istatistik "
           "sayfasından tablo CSV olarak indirilir ve EvoLab'a 'Veri içe aktar' ile yüklenir; kaynak ve tarih kayıt "
           "altına alınır.", "import"),
]


def _config() -> dict:
    p = data_dir() / "config.json"
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def credential_present(src: Source) -> bool | None:
    """Anahtar gerekiyorsa tanımlı olup olmadığı (değerin kendisi asla döndürülmez)."""
    if not src.env_var:
        return None
    return bool(os.environ.get(src.env_var) or _config().get(src.env_var))
