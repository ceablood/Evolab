# 🧬 EvoLab — Biyoçeşitlilik ve Evrim Simülasyonu

EvoLab, ekosistemlerin nasıl çalıştığını, türlerin birbirine nasıl bağlı olduğunu ve bir türü
**çıkarmanın ya da eklemenin** biyoçeşitliliği ve evrimi kuşaklar boyunca nasıl değiştirdiğini
gösteren, etkileşimli ve bilimsel temelli bir masaüstü simülasyonudur (Python, Türkçe arayüz).

> **Temel ilke:** Her türün ekosisteminde bir rolü vardır.

## Kurulum ve çalıştırma

Python 3.11 veya daha yeni bir sürüm gerekir.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py
```

Testleri çalıştırmak için: `.venv\Scripts\python -m pip install pytest` ve ardından `.venv\Scripts\python -m pytest`.

## Kullanım akışı

1. **Başlangıç ekranı.** "Keşfe başla" ile devam edilir.
2. **Etkileşimli 3B Dünya.** Küre sürükleyerek döndürülür, tekerlekle yakınlaştırılır. Katmanlar açılıp kapatılabilir.
3. **Bölge seçimi.** Dokuz ekosistem vardır: Amazon, Afrika savanı, Arktik tundra, Antarktika, Avustralya Outback, mercan resifi, Avrupa ormanları, Asya tropikal ormanları ve Kuzey Amerika çayırları.
4. **Ekosistem paneli.** İklim, sıcaklık, yağış, bitki örtüsü, su, toprak, yaşam alanları, türler ve biyoçeşitlilik gösterilir.
5. **Tür ekleme ve çıkarma.** Tür aranır, ekolojik özellikleri incelenir ve başlangıç popülasyonu seçilir. Değişiklik uygulanmadan önce olası sonuçlar bir uyarıyla gösterilir.
6. **Simülasyon.** Başlat, duraklat, devam et, sıfırla ve tek adım ilerle düğmeleri vardır. Zaman adımı (3 ay, 1 yıl ya da 5 yıl) ve hız ayarlanabilir. Zaman çizelgesiyle geçmişe dönülüp oradan devam edilebilir.
7. **Analiz.** Besin ağı, biyoçeşitlilik, evrim laboratuvarı ve A/B karşılaştırması sayfalarından yapılır.
8. **Senaryolar.** Ölçülebilir sonuçları olan altı hazır deney vardır.

Her bölge iki kopya olarak yüklenir:
- **A (kontrol):** hiç değiştirilmez.
- **B (deney):** kullanıcının müdahalelerini alır.

İki kopya aynı rastgele sayıları ve aynı çevre varsayımlarını paylaşır. Bu yüzden aralarındaki fark yalnızca müdahaleden kaynaklanır.

## Mimari

Simülasyon mantığı (`evolab/core`) görsel arayüzden (`evolab/ui`) tamamen ayrıdır.

| Modül | Dosya | Görev |
|---|---|---|
| SpeciesDatabaseModule | `core/species_db.py` | 9 bölge, 130'dan fazla tür, iklim ve yaşam alanı verisi |
| PopulationDynamicsEngine | `core/population.py` | Ecopath kütle dengesi ve Ecosim "besin arenası" dinamiği |
| EvolutionEngine | `core/evolution.py` | Nicel genetik: seçilim, sürüklenme, genetik varyans |
| FoodWebEngine | `core/foodweb.py` | Beslenme bağlantıları, trofik düzey, MTI, anahtar tür indeksi |
| BiodiversityAnalytics | `core/biodiversity.py` | Shannon, Simpson, eşitlik, istikrar, yok olma riski |
| EcosystemEngine | `core/ecosystem.py` | Çevre, hastalık, göç, yok oluş ve müdahaleleri birleştirir |
| SimulationTimeline | `core/timeline.py` | A/B oturumu, anlık görüntüler, geri dönüp devam etme |
| ScenarioManager | `core/scenarios.py` | 6 deney ve ölçülen göstergeler |
| EducationalModule | `core/education.py` | 21 kavram için basit açıklama, ileri açıklama ve gerçek örnek |
| — | `core/uncertainty.py` | Parametre belirsizliği analizi |
| EarthMapModule | `ui/earth.py`, `ui/geodata.py` | numpy ile ışıklandırılmış 3B küre |
| RegionSelectionModule | `ui/app.py` (küre ekranı) | Bölge işaretleri, vurgulama, bilgi paneli |
| UserInterfaceModule | `ui/gui.py`, `ui/app.py`, `ui/modules.py`, `ui/dialogs.py` | Arayüz |
| — | `ui/charts.py`, `ui/foodweb_view.py`, `ui/scene.py` | Grafikler, besin ağı diyagramı, canlı ekosistem görünümü |

## Bilimsel model

- **Popülasyonlar** biyokütle (kg/km²) olarak hesaplanır ve tür kütlesine bölünerek birey sayısına çevrilir.
  - Tüketim: `Q = a·v·B_av·B_avcı / (2v + a·B_avcı)` (Walters vd. 1997).
  - Başlangıç durumu Ecopath kütle dengesiyle kalibre edilir. Bu nedenle müdahale yapılmazsa ekosistem kararlı bir dengeden başlar. Bu durum testlerle doğrulanır.
  - Üretim ve tüketim oranları allometriktir (kütle^−0,25).
  - Sıcaklık stresi, detritus ve besin tuzu döngüsü, göç, hastalık ve zehirli istilacı türler modele dahildir.
- **Evrim:** `Δz̄ = G(θ − z̄)/(ω² + P)` (Lande 1976), genetik sürüklenme `N(0, G/Ne)` ile ve `Ne = 0,1·N` alınarak hesaplanır.
  - İzlenen özellikler: vücut büyüklüğü, kürk kalınlığı, sıcaklık toleransı, kamuflaj, gece aktifliği ve beslenme genişliği.
  - Bireyler anında evrimleşmez; değişim kuşak süresine bağlı olarak birikir.
- **Biyoçeşitlilik:** tür zenginliği, Shannon H′, Simpson D, Pielou eşitliği, istikrar ve A–B Bray–Curtis benzerliği. Yok olma riski Lande & Orzack (1988) difüzyon yaklaşımıyla hesaplanır.
- **Besin ağı:** trofik düzeyler, karışık trofik etki (Ulanowicz & Puccia 1990) ve anahtar tür indeksi (Libralato vd. 2006).

### Veri kalitesi

Uygulama her değerin hangi gruba girdiğini açıkça gösterir:

- **Gerçek veri (literatür):** tür adları, bilimsel adlar, kütle, ömür, üreme, IUCN kategorileri ve iklim değerleri.
- **Tahmini parametreler:** biyokütle yoğunlukları ile P/B ve Q/B oranları.
- **Basitleştirilmiş modeller:** beslenme payları, etkileşim güçleri ve özellik–çevre ilişkileri.

Simülasyon sonuçları gözlem değil, model tahminidir. Kısa bir simülasyon gerçek dünyadaki evrimi kanıtlamaz.

## Senaryolar

1. **Tepe yırtıcıyı çıkar** (Kuzey Amerika, gri kurt): wapiti ↑, söğüt ↓, kunduz ↓.
2. **Rakip tür ekle** (Avustralya, Avrupa tavşanı): kanguru ↓, spinifex ↓.
3. **Önemli bir otçulu azalt** (Serengeti, gnu %70).
4. **Doğal avcısı olmayan tür** (Avustralya, şeker kamışı kurbağası): kuollu ve varan yerel olarak yok olur.
5. **Küresel ısınma** (Büyük Set Resifi, +2,5 °C): mercanlar çöker, algler yayılır.
6. **Restorasyon** (kurtsuz çayıra 30 kurt): wapiti ↓, söğüt ve kunduz ↑.

## EvoLab 2.0 — gerçek veri katmanı (1. parça)

- **Kalıcı yan menü (12 bölüm + Öğrenme Merkezi):** Küresel Dünya Gezgini, Ekosistem Gezgini, Tür Veri Tabanı, Evrim Laboratuvarı, Besin Ağı Analizi, Biyoçeşitlilik Analizi, NASA Uydu Merkezi, Veri Doğrulama Merkezi, İklim İzleme, Deney Laboratuvarı, Araştırma Raporları, Ayarlar.
- **GBIF entegrasyonu** (`evolab/data/gbif.py`, anahtar gerekmez). Her tür için şu bilgiler getirilir:
  - GBIF omurga taksonomisi
  - koordinatlı gözlem kayıtları
  - yıllara göre kayıt sayısı
  - kayıt türü ve lisans dağılımı
  - model bölgesi içindeki kayıt sayısı
  - küresel yoğunluk haritası

  Gözlemler 3B kürede ayrı bir katman olarak da gösterilir.
- **Kaynak kaydı ve doğrulama** (`evolab/data/provenance.py`, `evolab/data/verification.py`).
  - Her veri kümesi için kurum, tarih, dönem, çözünürlük, birim, işleme yöntemi, kalite bayrakları, belirsizlik, lisans ve atıf saklanır.
  - Doğrulama yalnızca beş nitel durum kullanır: kaynak doğrulandı, çapraz kontrol edildi, kısmen doğrulandı, yetersiz kanıt, çelişkili gözlemler.
  - Uydurma yüzde ya da puan yoktur.
- **Performans ve güvenilirlik** (`evolab/data/http.py`): 7 günlük disk önbelleği, geçici hatalarda yeniden deneme, ağ hatasında tarihli eski önbelleğe dönüş ve veri alma günlüğü.
- **API anahtarları** (FIRMS, IUCN, Earthdata) yalnızca ortam değişkenlerinden okunur ve hiçbir yerde gösterilmez. Gereksinimler Ayarlar → Veri kaynakları sayfasında listelenir.

## Yol haritası (EvoLab 2.0 — sonraki parçalar)

- NASA GIBS, MODIS, Landsat, GEDI ve FIRMS uydu katmanları.
- IUCN Red List entegrasyonu (belirteçle).
- Nuh'un Gemisi için CSV içe aktarma iş akışı.
- Uydu ve gözlem verilerinin çapraz doğrulaması.
- PDF ve CSV rapor üretici, grafik dışa aktarma.

Gerçek verinin kullanılamadığı yerlerde sahte veri gösterilmeyecek.
