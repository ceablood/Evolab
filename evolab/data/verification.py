"""Bağımsız veri doğrulama motoru.

Kurallar:
  * Yüzde ya da puan uydurulmaz; yalnızca beş nitel durum kullanılır.
  * Korelasyon nedensellik olarak yorumlanmaz.
  * Gözlem (GBIF), model tahmini ve simülasyon öngörüsü birbirinden ayrı tutulur.
  * Kayıt yokluğu, türün yokluğu olarak yorumlanmaz.
"""
from __future__ import annotations


def verify(prof, sp, region) -> tuple[str, list[str]]:
    notes: list[str] = []
    if prof.error and not prof.ok:
        return "insufficient", [f"Kaynağa erişilemedi: {prof.error}"]
    m = prof.match or {}
    mt, conf, rank = m.get("matchType"), m.get("confidence"), m.get("rank")
    if not m.get("usageKey") or mt == "NONE":
        return "insufficient", ["Bilimsel ad GBIF omurga taksonomisinde eşleşmedi."]
    notes.append(f"Taksonomi eşleşmesi: {mt}, güven {conf}, düzey {rank}, durum {m.get('status')}.")
    partial = False
    if mt != "EXACT" or (conf is not None and conf < 90):
        partial = True
        notes.append("Ad bulanık ya da üst taksona eşleşti; kayıtlar hedef türü tam temsil etmeyebilir.")
    if rank not in ("SPECIES", "SUBSPECIES") and sp.is_animal:
        partial = True
        notes.append("Bu model kaydı bir tür topluluğunu temsil ediyor; GBIF sorgusu bir üst takson için yapıldı.")
    if m.get("status") == "SYNONYM":
        notes.append(f"Ad eş anlamlı; kabul edilen ad: {m.get('species') or m.get('scientificName')}.")
    if prof.count == 0:
        return "insufficient", notes + ["Koordinatlı ve coğrafi sorunu olmayan gözlem kaydı yok."]
    notes.append(f"Küresel kayıt sayısı: {prof.count:,}".replace(",", "."))
    if prof.years:
        recent = sum(c for y, c in prof.years if y >= 2000)
        total = sum(c for _, c in prof.years)
        notes.append(f"Yıl bilgisi olan kayıtların {recent:,} / {total:,} tanesi 2000 ve sonrasına ait.".replace(",", "."))
    if partial:
        return "partial", notes
    from ..core.species_db import is_native
    native = is_native(sp, region) if region else True
    rc = prof.region_count
    if rc is None:
        notes.append("Bölge sınırı için sayım yapılamadı; yalnızca kaynak doğrulandı.")
        return "source_verified", notes
    if rc > 0 and native:
        notes.append(f"Modelin bu türü yerleştirdiği bölgenin yaklaşık sınırları içinde {rc:,} GBIF kaydı var: "
                     f"model varsayımı gözlemlerle tutarlı.".replace(",", "."))
        notes.append("Not: Kayıt sayısı popülasyon büyüklüğünü ya da eğilimini göstermez.")
        return "cross_checked", notes
    if rc == 0 and native:
        notes.append("Model türü bu bölgede yerli kabul ediyor, ancak yaklaşık bölge sınırları içinde koordinatlı GBIF "
                     "kaydı bulunamadı. Bu, örnekleme eksikliğinden ya da kaba bölge sınırından kaynaklanabilir; "
                     "kayıt olmaması türün olmadığı anlamına gelmez.")
        return "conflicting", notes
    if rc > 0 and not native:
        notes.append(f"Tür bu bölgenin yerlisi değil ama bölge sınırları içinde {rc:,} kayıt var (tanıtılmış "
                     "popülasyon, gezgin birey ya da hatalı kayıt olabilir).".replace(",", "."))
        return "cross_checked", notes
    notes.append("Tür bu bölgenin yerlisi değil ve bölgede kayıt yok: simülasyondaki ekleme varsayımsal bir "
                 "deneydir, gözlenmiş bir olay değildir.")
    return "source_verified", notes
