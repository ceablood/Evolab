"""EducationalModule — her kavram için basit açıklama, ileri açıklama ve gerçek dünya örneği."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Concept:
    key: str
    title: str
    simple: str
    advanced: str
    example: str


CONCEPTS = [
    Concept("food_chain", "Besin zinciri",
            "Canlılar beslenmek için başka canlılara bağımlıdır: ot → zebra → aslan.",
            "Besin zinciri, enerji ve maddenin trofik düzeyler arasındaki aktarımını gösterir. Her basamakta "
            "enerjinin büyük kısmı solunumla ısıya dönüşür; ortalama yalnızca %5–20'si bir üst düzeye geçer.",
            "Antarktika'da: fitoplankton → kril → yengeçyiyen fok → katil balina."),
    Concept("food_web", "Besin ağı",
            "Doğada zincirler birbirine bağlıdır; çoğu hayvan birden fazla şey yer ve birden fazla hayvana av olur.",
            "Besin ağı, türler arası tüm beslenme ilişkilerinin yönlü grafiğidir. Ağın bağlantı yoğunluğu ve "
            "etkileşim güçlerinin dağılımı ekosistemin kararlılığını etkiler (May 1972; McCann 2000).",
            "Kutup tilkisi hem lemming, hem kuş, hem de leş yer: lemming azaldığında başka besinlere yönelebilir."),
    Concept("trophic_level", "Trofik düzey",
            "Bir canlının besin zincirindeki basamağı: bitkiler 1, otçullar 2, etçiller 3 ve üstü.",
            "Trofik düzey TL = 1 + Σ (av payı × avın trofik düzeyi) ile hesaplanır; hepçiller kesirli değer alır.",
            "Boz ayı hem meyve hem geyik yediği için yaklaşık 2,5–3 trofik düzeydedir."),
    Concept("keystone", "Anahtar tür",
            "Sayısı az olsa bile ekosistem üzerinde çok büyük etkisi olan türdür.",
            "Anahtar tür indeksi (Libralato vd. 2006), bir türün karışık trofik etkisinin büyüklüğünü biyokütlesine "
            "oranla ölçer: KS = log10(ε · (1 − p)).",
            "Deniz samurları kestaneleri yiyerek yosun ormanlarını korur; samurlar azalınca yosun ormanları çöker."),
    Concept("cascade", "Trofik çağlayan",
            "Bir yırtıcı yok olunca avı artar, avın yediği bitkiler azalır: etki basamak basamak aşağı iner.",
            "Tepeden aşağı (top-down) kontrolde yırtıcı biyokütlesindeki değişim, birbirini izleyen trofik "
            "düzeylerde zıt işaretli değişimlere yol açar (+, −, +).",
            "Yellowstone: kurtlar → wapiti ↓ → söğüt ↑ → kunduz ↑ (etkinin büyüklüğü tartışmalıdır)."),
    Concept("biodiversity", "Biyoçeşitlilik",
            "Bir yerdeki canlıların çeşitliliğidir: kaç tür var ve sayıları ne kadar dengeli.",
            "Biyoçeşitlilik genetik, tür ve ekosistem düzeylerinde ölçülür. Tür düzeyinde zenginlik (S) ve "
            "eşitlik birlikte değerlendirilir.",
            "Amazon'da 1 hektarda 300'den fazla ağaç türü sayılabilir; Avrupa ormanlarında bu sayı genellikle 10–20'dir."),
    Concept("shannon", "Shannon çeşitlilik indeksi",
            "Hem tür sayısını hem de türlerin ne kadar dengeli dağıldığını tek bir sayıyla gösterir.",
            "H' = −Σ pᵢ ln pᵢ. Tüm türler eşit bollukta olduğunda H' = ln S olur. Bu uygulamada pᵢ, hayvan "
            "biyokütlesindeki pay olarak alınır.",
            "İstilacı bir türün eklenmesi H'yi kısa vadede artırabilir; bu yüzden tek bir indeks yeterli değildir."),
    Concept("simpson", "Simpson çeşitlilik indeksi",
            "Rastgele seçilen iki bireyin farklı türlerden olma olasılığıdır.",
            "D = 1 − Σ pᵢ². Baskın türlere Shannon'dan daha duyarlıdır; 0 (tek tür) ile 1 arasında değişir.",
            "Bir otlakta biyokütlenin %90'ı tek bir otçula aitse Simpson indeksi düşük çıkar."),
    Concept("evenness", "Eşitlik (Pielou)",
            "Türlerin bolluklarının birbirine ne kadar yakın olduğu.",
            "J = H' / ln S. 1'e yakın değerler dengeli, 0'a yakın değerler tek türün baskın olduğu topluluğu gösterir.",
            "Göç mevsiminde Serengeti'de gnular baskın olduğu için eşitlik düşer."),
    Concept("carrying", "Taşıma kapasitesi",
            "Bir ortamın uzun süre besleyebileceği en fazla canlı miktarıdır.",
            "Kaynak sınırlaması, yoğunluğa bağlı ölüm ve üreme nedeniyle popülasyonlar bir denge düzeyine yaklaşır. "
            "Bu modelde üreticiler doygunlaşan büyüme, tüketiciler 'besin arenası' tüketim fonksiyonuyla sınırlanır.",
            "Avustralya'da kuraklık yıllarında kanguru sayıları yarıya kadar düşebilir."),
    Concept("competition", "Rekabet",
            "Aynı besini veya yaşam alanını kullanan türler birbirinin payını azaltır.",
            "Rekabetçi dışlama ilkesi (Gause): aynı sınırlı kaynağı aynı biçimde kullanan iki tür uzun süre "
            "birlikte var olamaz; nişler farklılaşmalıdır.",
            "Avustralya'da tavşanlar ve koyunlar, otlak için yerli keselilerle rekabet eder."),
    Concept("invasive", "İstilacı tür",
            "Başka bir yerden getirilip yeni yerinde hızla yayılan ve zarar veren türdür.",
            "İstilacı türler, anavatanlarındaki düşman/hastalıklardan kurtuldukları için (düşman serbestleşmesi "
            "hipotezi) ve yerli türler onlara karşı savunma geliştirmediği için başarılı olur.",
            "Şeker kamışı kurbağası, Birmanya pitonu, Avustralya'daki kızıl tilki ve kediler."),
    Concept("decomposer", "Ayrıştırıcılar",
            "Ölü bitki ve hayvanları parçalayıp toprağa besin olarak geri veren canlılardır.",
            "Bakteri, mantar ve detritivorlar ölü organik maddeyi mineralleştirir; azot ve fosfor bitkilerin "
            "yeniden kullanabileceği biçime dönüşür. Bu modelde ayrıştırma hızı bitki üretimini etkiler.",
            "Bir yaprağın ılıman ormanda ayrışması 1–3 yıl, tundrada on yıllar sürebilir."),
    Concept("natural_selection", "Doğal seçilim",
            "Ortama daha uygun özelliklere sahip bireyler daha çok yavru bırakır; bu özellikler zamanla yaygınlaşır.",
            "Seçilime tepki Breeder denklemiyle R = h² · S biçiminde öngörülür. Çok değişkenli durumda "
            "Δz̄ = G β (Lande 1979). Değişim kuşaklar boyunca birikir; bireyler evrimleşmez, popülasyonlar evrimleşir.",
            "Galapagos ispinozlarının gaga boyu 1977 kuraklığından sonra bir kuşakta ölçülebilir biçimde arttı."),
    Concept("heritability", "Kalıtım derecesi",
            "Bir özelliğin ne kadarının anne-babadan yavruya aktarıldığıdır.",
            "h² = V_A / V_P: eklemeli genetik varyansın fenotipik varyansa oranı. Morfolojik özelliklerde tipik "
            "olarak 0,3–0,6; davranış ve yaşam öyküsü özelliklerinde daha düşüktür.",
            "Sığırlarda süt verimi ~0,3; insan boyu ~0,8 kalıtım derecesine sahiptir."),
    Concept("drift", "Genetik sürüklenme",
            "Küçük popülasyonlarda şans eseri bazı özellikler kaybolabilir ya da yaygınlaşabilir.",
            "Her kuşakta ortalama, N(0, G/Ne) varyanslı rastgele bir değişim gösterir; genetik varyans G/(2Ne) "
            "hızıyla azalır. Ne (etkili popülasyon büyüklüğü) genellikle sayım büyüklüğünün ~%10'udur.",
            "Kuzey fil fokları 1890'larda ~20 bireye indi; bugün çok kalabalık olsalar da genetik çeşitlilikleri çok düşüktür."),
    Concept("bottleneck", "Popülasyon darboğazı",
            "Bir popülasyon aniden çok küçülürse genetik çeşitliliğinin bir kısmı kalıcı olarak kaybolur.",
            "Darboğaz sırasında Ne düşer; sürüklenme güçlenir, seçilimin etkinliği azalır ve akrabalı üreme artar.",
            "Çitaların genetik çeşitliliği, yaklaşık 10 000 yıl önceki bir darboğaz nedeniyle çok düşüktür."),
    Concept("adaptation", "Adaptasyon (uyum)",
            "Canlıların kuşaklar boyunca ortamlarına daha uygun hale gelmesidir.",
            "Çevre değiştiğinde optimum (θ) kayar; popülasyon ortalaması onu bir gecikmeyle izler. Bu gecikme "
            "'uyumsuzluk yükü' oluşturur ve hızlı çevre değişiminde nüfusu azaltabilir (Lynch & Lande 1993).",
            "Bergmann kuralı: aynı grup içinde soğuk iklimdeki türler/popülasyonlar genellikle daha iri yapılıdır."),
    Concept("extinction_risk", "Yok olma riski",
            "Bir türün belli bir sürede bir bölgeden tamamen kaybolma olasılığıdır.",
            "Popülasyon büyüme hızının ortalaması (μ) ve değişkenliği (σ²) kullanılarak, nüfusun bir eşik değerin "
            "altına inme olasılığı difüzyon yaklaşımıyla hesaplanır (Lande & Orzack 1988).",
            "IUCN Kırmızı Liste'nin E kriteri, nicel yok olma olasılığı analizlerine dayanır."),
    Concept("climate", "İklim değişikliği ve ekosistemler",
            "Sıcaklık ve yağış değişince bazı türler zorlanır, bazıları yayılır; besin ağı da değişir.",
            "Her türün bir ısıl tolerans aralığı vardır. Bu aralığın dışında metabolik stres artar, üretim düşer. "
            "Evrimsel uyum mümkündür ama kuşak süresi uzun türlerde yavaştır.",
            "Kitlesel mercan ağartmaları, deniz sıcaklığının birkaç hafta boyunca olağan maksimumun üzerinde "
            "kalmasıyla tetiklenir."),
    Concept("model", "Model ve belirsizlik",
            "Simülasyon, gerçeğin basitleştirilmiş bir kopyasıdır; sonuçları kesin tahmin değil, olası bir senaryodur.",
            "Model yapısı (hangi süreçler var), parametre belirsizliği ve rastlantısallık sonuçları etkiler. "
            "Kısa bir simülasyon gerçek dünyadaki evrimi kanıtlamaz; yalnızca varsayımların mantıksal sonuçlarını gösterir.",
            "İklim modelleri tek bir sonuç değil, olası sonuçların aralığını verir; ekoloji modelleri de öyle yorumlanmalıdır."),
]

CONCEPT_BY_KEY = {c.key: c for c in CONCEPTS}

ASSUMPTIONS = [
    ("Gerçek veri (literatür)",
     "Türlerin Türkçe ve bilimsel adları, ortalama vücut kütleleri, ömürleri, üreme yaşları, yavru sayıları, "
     "IUCN koruma kategorileri ve bölgelerin iklim değerleri (ortalama sıcaklık, yağış) yayımlanmış kaynaklardan "
     "yuvarlanarak alınmıştır."),
    ("Tahmini parametreler",
     "Biyokütle yoğunlukları (kg/km²), üretim/biyokütle (P/B) ve tüketim/biyokütle (Q/B) oranları yayımlanmış "
     "aralıklardan ve allometrik ölçekleme yasalarından (∝ kütle^−0,25) türetilmiştir. Yırtıcıları besleyecek kadar av "
     "bulunması için bazı av yoğunlukları otomatik olarak yükseltilir (Ecopath kütle dengesi)."),
    ("Basitleştirilmiş modeller",
     "Beslenme payları, etiket ve boyut kurallarıyla otomatik kurulur. Hastalık salgınları, besin tuzu geri beslemesi, "
     "göç, zehirlenme ve özellik–çevre ilişkileri (ör. 'sıcakta ince kürk') eğitim amaçlı basitleştirmelerdir."),
    ("Popülasyon modeli",
     "Ecopath/Ecosim yaklaşımı: başlangıç durumu kütle dengesiyle kalibre edilir; tüketim 'besin arenası' "
     "fonksiyonuyla hesaplanır: Q = a·v·B_av·B_avcı / (2v + a·B_avcı). Zaman adımı ~2 hafta, yıllık raporlama."),
    ("Evrim modeli",
     "Nicel genetik: Δz̄ = G(θ − z̄)/(ω² + P), genetik sürüklenme N(0, G/Ne), Ne = 0,1·N. Bireyler değil "
     "popülasyon ortalamaları kuşaklar boyunca değişir. Kuşak süresi uzun türler (fil, orangutan) çok yavaş evrimleşir."),
    ("Çeşitlilik hesapları",
     "Shannon, Simpson ve eşitlik hayvan biyokütlesi payları üzerinden hesaplanır (bitkiler ve ayrıştırıcılar hariç). "
     "Tür zenginliği tüm canlı türleri içerir."),
    ("Belirsizlik",
     "Yıllar arası üretim değişkenliği ve hastalık olayları rastlantısaldır; kontrol ve deney ekosistemleri aynı "
     "rastgele sayıları kullanır. 'Belirsizlik analizi' parametreleri ±%20–40 değiştirerek sonuç aralığını gösterir. "
     "Sonuçlar modelin varsayımlarına bağlıdır ve gerçek dünyadaki gelecek için kesin tahmin değildir."),
]
