"""SpeciesDatabaseModule — bölgeler, türler ve ekolojik özellikler.

Veri kalitesi etiketleri (bkz. DATA_QUALITY):
  * "gerçek"      : literatürden alınmış değerler (bilimsel ad, vücut kütlesi,
                    ömür, üreme yaşı, IUCN kategorisi, iklim değerleri).
  * "tahmini"     : yayımlanmış aralıklardan seçilmiş yaklaşık değerler
                    (biyokütle yoğunlukları, üretim/biyokütle oranları).
  * "basitleştirilmiş": eğitim amaçlı model varsayımları (beslenme payları,
                    savunmasızlık, özellik-çevre ilişkileri).
"""
from __future__ import annotations

from dataclasses import dataclass, field

# ---------------------------------------------------------------- sınıflar

GROUP_NAMES = {
    "producer": "Üretici (bitki/alg)",
    "herbivore": "Otçul",
    "omnivore": "Hepçil",
    "carnivore": "Etçil",
    "apex": "Tepe yırtıcı",
    "decomposer": "Ayrıştırıcı",
    "detritus": "Ölü organik madde",
}

CLASS_NAMES = {
    "plant": "Bitki / alg", "mammal": "Memeli", "bird": "Kuş", "reptile": "Sürüngen",
    "amphibian": "Amfibi", "fish": "Balık", "insect": "Böcek", "invert": "Omurgasız",
    "microbe": "Mikroorganizma", "detritus": "Detritus",
}

IUCN_NAMES = {
    "LC": "Düşük endişe", "NT": "Tehdide yakın", "VU": "Hassas", "EN": "Tehlikede",
    "CR": "Kritik tehlikede", "NE": "Değerlendirilmedi", "DD": "Yetersiz veri",
}

HABITAT_NAMES = {
    "canopy": "Ağaç tepesi (kanopi)", "understory": "Orman altı", "forest_floor": "Orman tabanı",
    "river": "Nehir", "floodplain": "Taşkın ovası", "grassland": "Otlak", "woodland": "Seyrek ağaçlık",
    "riverine": "Nehir kenarı", "waterhole": "Su birikintisi", "tundra": "Tundra", "wetland": "Sulak alan",
    "coast": "Kıyı", "sea_ice": "Deniz buzu", "open_ocean": "Açık okyanus", "shrubland": "Çalılık",
    "rocky": "Kayalık", "reef": "Resif", "lagoon": "Lagün", "open_water": "Açık su", "seagrass": "Deniz çayırı",
    "deciduous_forest": "Yaprak döken orman", "coniferous_forest": "İğne yapraklı orman",
    "meadow": "Çayır", "stream": "Dere", "peat_swamp": "Turbalık bataklık", "riparian": "Dere kenarı",
    "soil": "Toprak",
}

VERTEBRATE_TAGS = {"mammal", "bird", "reptile", "amphibian", "fish", "seal", "penguin"}
PLANT_TAGS = {"grass", "browse", "fruit", "seed", "lichen", "algae", "phyto", "seagrass", "coral"}

DATA_QUALITY = {
    "gerçek": "Gerçek veri (literatür)",
    "tahmini": "Tahmini parametre",
    "basitleştirilmiş": "Basitleştirilmiş eğitim modeli",
}


@dataclass(frozen=True)
class Species:
    key: str
    name: str
    sci: str
    cls: str                 # plant, mammal, bird, reptile, amphibian, fish, insect, invert, microbe
    group: str               # producer, herbivore, omnivore, carnivore, apex, decomposer
    mass: float              # yetişkin ortalama kütle (kg); üreticilerde 0
    lifespan: float          # yıl
    maturity: float          # üreme yaşı (yıl)
    fecundity: float         # dişi başına yılda yavru
    habitats: tuple
    eats: dict               # etiket -> beslenmedeki ağırlık
    diet: str
    role: str
    t_opt: float             # ideal çevre sıcaklığı (°C)
    t_tol: float             # stres olmadan tolere edilen sapma (°C)
    home: str                # anavatan bölge anahtarı
    iucn: str = "LC"
    realm: str = "land"      # land / marine
    tags: tuple = ()
    requirements: str = ""
    pb: float = 0.0          # üreticiler için üretim/biyokütle (1/yıl)
    pack: bool = False       # grup halinde avlanır (büyük av)
    max_prey: float = 1.2    # av kütlesi / avcı kütlesi üst sınırı
    toxic: bool = False
    noct: float = 0.3        # gece aktifliği 0..1
    cam: float = 0.5         # kamuflaj 0..1
    taxonomy: str = ""

    # -- türetilmiş özellikler
    @property
    def is_producer(self) -> bool:
        return self.group == "producer"

    @property
    def is_decomposer(self) -> bool:
        return self.group == "decomposer"

    @property
    def is_detritus(self) -> bool:
        return self.group == "detritus"

    @property
    def is_animal(self) -> bool:
        return self.cls in ("mammal", "bird", "reptile", "amphibian", "fish", "insect", "invert")

    @property
    def counts_individuals(self) -> bool:
        """Birey sayısı anlamlı mı? (bitki/mikrop/böcek toplulukları biyokütleyle gösterilir)"""
        return self.cls in ("mammal", "bird", "reptile", "amphibian", "fish") and self.mass >= 0.01

    @property
    def food_tags(self) -> set:
        t = set(self.tags)
        if self.cls in VERTEBRATE_TAGS:
            t.add(self.cls)
        if self.cls in ("insect", "invert"):
            t.add(self.cls)
        return t

    @property
    def metabolic_type(self) -> str:
        if self.cls in ("mammal", "bird"):
            return "endotherm"
        if self.cls in ("reptile", "amphibian", "fish"):
            return "ectotherm"
        if self.cls in ("insect", "invert"):
            return "invertebrate"
        if self.cls == "microbe":
            return "microbe"
        return "producer"

    @property
    def generation_time(self) -> float:
        """Ortalama kuşak süresi (yıl): üreme yaşı + kalan ömrün üçte biri (yaklaşık)."""
        if self.is_producer or self.cls == "microbe":
            return max(0.1, self.maturity or 1.0)
        return max(0.1, self.maturity + (self.lifespan - self.maturity) / 3.0)

    @property
    def has_insulation(self) -> bool:
        return self.cls in ("mammal", "bird")

    @property
    def herbivory_share(self) -> float:
        tot = sum(self.eats.values()) or 1.0
        return sum(w for t, w in self.eats.items() if t in PLANT_TAGS) / tot


@dataclass
class Region:
    key: str
    name: str
    lat: float
    lon: float
    climate: str
    temp: float              # ortalama sıcaklık (°C) — gerçek (iklim normalleri, yaklaşık)
    precip: float            # yıllık yağış (mm) — gerçek (yaklaşık)
    veg_density: float       # 0..1
    water: float             # 0..1
    soil: str
    habitats: tuple
    description: str
    densities: dict          # tür anahtarı -> biyokütle yoğunluğu (kg/km²) — tahmini
    area: float = 10_000.0   # simüle edilen temsili alan (km²)
    realm: str = "land"
    variability: float = 0.1 # yıllar arası üretim değişkenliği (log-sd)
    outline: list = field(default_factory=list)  # vurgulama için (lon, lat) çokgeni
    color: tuple = (76, 195, 138)

    @property
    def species_keys(self) -> list:
        return list(self.densities.keys())


def S(**kw) -> Species:
    kw["habitats"] = tuple(kw["habitats"])
    kw["tags"] = tuple(kw.get("tags", ()))
    return Species(**kw)


# ---------------------------------------------------------------- türler
# Not: kütle, ömür, üreme yaşı, bilimsel ad ve IUCN kategorileri yaygın
# kaynaklardan (IUCN Kırmızı Liste, AnAge, Animal Diversity Web) yuvarlanmıştır.

SPECIES: dict[str, Species] = {}


def _add(*items: Species) -> None:
    for s in items:
        SPECIES[s.key] = s


DETRITUS = S(key="detritus", name="Ölü organik madde ve leşler", sci="—", cls="detritus", group="detritus",
             mass=0, lifespan=0, maturity=0, fecundity=0, habitats=["soil"], eats={}, diet="—",
             role="Ölü bitki ve hayvanlardan oluşan madde havuzu; ayrıştırıcıların ve leşçillerin besin kaynağı.",
             t_opt=15, t_tol=60, home="*", tags=["detritus", "carrion"])
_add(DETRITUS)

# ---- genel ayrıştırıcılar
_add(
    S(key="soil_microbes", name="Toprak mantarları ve bakteriler", sci="Fungi & Bacteria (topluluk)", cls="microbe",
      group="decomposer", mass=0, lifespan=0.05, maturity=0.01, fecundity=0, habitats=["soil", "forest_floor", "grassland",
      "tundra", "shrubland", "woodland", "deciduous_forest", "coniferous_forest", "meadow", "riparian", "wetland", "floodplain",
      "peat_swamp"], eats={"detritus": 1.0}, diet="Ölü organik madde",
      role="Ölü maddeyi parçalayıp bitkilerin kullanacağı besin tuzlarını (azot, fosfor) toprağa geri kazandırır.",
      t_opt=15, t_tol=30, home="*", requirements="Nem ve organik madde", taxonomy="Fungi / Bacteria"),
    S(key="marine_bacteria", name="Deniz bakterileri ve detritivorlar", sci="Marine bacteria (topluluk)", cls="microbe",
      group="decomposer", mass=0, lifespan=0.02, maturity=0.01, fecundity=0, habitats=["open_ocean", "reef", "lagoon",
      "open_water", "seagrass", "sea_ice", "coast"], eats={"detritus": 1.0}, realm="marine", diet="Batan organik parçacıklar",
      role="'Mikrobiyal döngü' ile çözünmüş ve partikül organik maddeyi yeniden besin tuzlarına dönüştürür.",
      t_opt=10, t_tol=25, home="*", taxonomy="Bacteria / Archaea"),
)

# ================================================================ AMAZON
_add(
    S(key="amz_foliage", name="Yağmur ormanı yaprak örtüsü", sci="Çok sayıda ağaç türü (ör. Cecropia, Inga)", cls="plant",
      group="producer", mass=0, lifespan=50, maturity=2, fecundity=0, habitats=["canopy", "understory"], eats={},
      tags=["browse"], diet="Fotosentez", role="Birincil üretici; ormanın enerji tabanı ve yaşam alanı yapısı.",
      t_opt=27, t_tol=5, home="amazon", pb=1.2, requirements="Yüksek yağış, sıcak ve kararlı iklim", taxonomy="Plantae"),
    S(key="amz_fruit", name="Meyve ve tohumlar", sci="Ficus spp., palmiyeler ve diğerleri", cls="plant", group="producer",
      mass=0, lifespan=30, maturity=1, fecundity=0, habitats=["canopy", "understory", "forest_floor"], eats={},
      tags=["fruit", "seed"], diet="Fotosentez", role="Meyveciller için temel besin; tohum dağılımı hayvanlara bağlıdır.",
      t_opt=27, t_tol=5, home="amazon", pb=3.0, taxonomy="Plantae"),
    S(key="amz_aquatic", name="Su bitkileri ve çayırlar (várzea)", sci="Paspalum, Echinochloa spp.", cls="plant",
      group="producer", mass=0, lifespan=2, maturity=0.3, fecundity=0, habitats=["river", "floodplain"], eats={},
      tags=["grass", "algae"], diet="Fotosentez", role="Taşkın ovası otları; kapibara ve balıkların besini.",
      t_opt=28, t_tol=5, home="amazon", pb=3.0, taxonomy="Plantae"),
    S(key="leafcutter_ant", name="Yaprak kesen karınca", sci="Atta cephalotes", cls="insect", group="herbivore",
      mass=1e-5, lifespan=0.3, maturity=0.1, fecundity=0, habitats=["canopy", "understory", "forest_floor"],
      eats={"browse": 1.0}, diet="Kestiği yapraklarla mantar yetiştirir", taxonomy="Hymenoptera · Formicidae",
      role="Neotropikteki en büyük otçullardan; toprağı havalandırır ve besin döngüsünü hızlandırır.",
      t_opt=27, t_tol=5, home="amazon", requirements="Sıcak, nemli orman toprağı"),
    S(key="amz_termite", name="Termitler", sci="Nasutitermes spp.", cls="insect", group="decomposer", mass=5e-6,
      lifespan=1, maturity=0.2, fecundity=0, habitats=["forest_floor", "canopy"], eats={"detritus": 1.0},
      diet="Ölü odun ve yaprak", role="Ölü odunu ayrıştırır, toprağı zenginleştirir.", t_opt=27, t_tol=6,
      home="amazon", taxonomy="Blattodea · Termitidae"),
    S(key="howler", name="Kızıl uluyan maymun", sci="Alouatta seniculus", cls="mammal", group="herbivore", mass=7,
      lifespan=20, maturity=4, fecundity=0.5, habitats=["canopy"], eats={"browse": 0.6, "fruit": 0.4},
      diet="Yaprak ve meyve", role="Tohum dağıtıcı; harpi kartalının başlıca avlarından.", t_opt=26, t_tol=7,
      home="amazon", noct=0.1, cam=0.3, taxonomy="Primates · Atelidae", requirements="Kesintisiz orman örtüsü"),
    S(key="sloth", name="Üç parmaklı tembel hayvan", sci="Bradypus variegatus", cls="mammal", group="herbivore", mass=4,
      lifespan=30, maturity=3, fecundity=0.8, habitats=["canopy"], eats={"browse": 1.0}, diet="Yaprak",
      role="Yavaş metabolizmalı yaprak yiyici; kürkünde algler ve güveler yaşar.", t_opt=27, t_tol=5,
      home="amazon", noct=0.5, cam=0.9, taxonomy="Pilosa · Bradypodidae"),
    S(key="capybara", name="Kapibara", sci="Hydrochoerus hydrochaeris", cls="mammal", group="herbivore", mass=50,
      lifespan=9, maturity=1.5, fecundity=4, habitats=["river", "floodplain"], eats={"grass": 1.0},
      diet="Su kenarı otları", role="Dünyanın en büyük kemirgeni; jaguar, anakonda ve kaymanların avı.",
      t_opt=27, t_tol=7, home="amazon", noct=0.4, cam=0.3, taxonomy="Rodentia · Caviidae",
      requirements="Kalıcı su kaynağı"),
    S(key="tapir", name="Güney Amerika tapiri", sci="Tapirus terrestris", cls="mammal", group="herbivore", mass=225,
      lifespan=30, maturity=3, fecundity=0.5, habitats=["forest_floor", "river", "floodplain"],
      eats={"browse": 0.5, "fruit": 0.5}, diet="Yaprak, meyve, su bitkileri", iucn="VU",
      role="Büyük tohumları uzak mesafelere taşıyan 'orman bahçıvanı'.", t_opt=26, t_tol=7, home="amazon",
      noct=0.7, cam=0.4, taxonomy="Perissodactyla · Tapiridae"),
    S(key="peccary", name="Beyaz dudaklı pekari", sci="Tayassu pecari", cls="mammal", group="omnivore", mass=35,
      lifespan=13, maturity=1.5, fecundity=2, habitats=["forest_floor", "floodplain"],
      eats={"fruit": 0.7, "browse": 0.1, "invert": 0.1, "insect": 0.1}, diet="Meyve, tohum, kök, omurgasızlar",
      iucn="VU", role="Sürü halinde toprağı karıştırır; jaguarın ana avı.", t_opt=26, t_tol=7, home="amazon",
      taxonomy="Artiodactyla · Tayassuidae"),
    S(key="toucan", name="Beyaz gerdanlı tukan", sci="Ramphastos tucanus", cls="bird", group="omnivore", mass=0.6,
      lifespan=20, maturity=3, fecundity=2.5, habitats=["canopy"], eats={"fruit": 0.8, "insect": 0.2},
      diet="Meyve, böcek, yumurta", iucn="VU", role="Önemli tohum dağıtıcı.", t_opt=27, t_tol=6, home="amazon",
      noct=0.0, cam=0.2, taxonomy="Piciformes · Ramphastidae"),
    S(key="cane_toad", name="Şeker kamışı kurbağası", sci="Rhinella marina", cls="amphibian", group="carnivore",
      mass=0.2, lifespan=10, maturity=1, fecundity=8000, habitats=["forest_floor", "floodplain", "river", "grassland",
      "shrubland", "waterhole", "woodland"], eats={"insect": 0.9, "invert": 0.1}, diet="Böcekler ve küçük omurgasızlar",
      role="Anavatanında böcek avcısı; derisindeki bufotoksin onu doğal avcısı olmayan bölgelerde tehlikeli kılar.",
      t_opt=26, t_tol=8, home="amazon", toxic=True, noct=0.8, cam=0.6, taxonomy="Anura · Bufonidae",
      requirements="Üreme için tatlı su birikintileri"),
    S(key="characin", name="Nehir balıkları (karasinler)", sci="Characidae (topluluk)", cls="fish", group="omnivore",
      mass=0.05, lifespan=4, maturity=1, fecundity=500, habitats=["river", "floodplain"], realm="land",
      eats={"algae": 0.4, "grass": 0.2, "insect": 0.3, "detritus": 0.1}, diet="Su bitkileri, böcekler, detritus",
      role="Nehir besin ağının orta halkası.", t_opt=28, t_tol=5, home="amazon", cam=0.6, taxonomy="Characiformes"),
    S(key="piranha", name="Kırmızı karınlı pirana", sci="Pygocentrus nattereri", cls="fish", group="carnivore", mass=1,
      lifespan=10, maturity=1.5, fecundity=1500, habitats=["river", "floodplain"], eats={"fish": 0.8, "insect": 0.1,
      "carrion": 0.1}, diet="Balık, leş, böcek", role="Hasta ve zayıf balıkları ayıklar; leşleri temizler.",
      t_opt=27, t_tol=5, home="amazon", cam=0.5, taxonomy="Characiformes · Serrasalmidae"),
    S(key="giant_otter", name="Dev su samuru", sci="Pteronura brasiliensis", cls="mammal", group="carnivore", mass=30,
      lifespan=12, maturity=2.5, fecundity=1.5, habitats=["river"], eats={"fish": 1.0}, diet="Balık", iucn="EN",
      pack=True, role="Nehirlerin tepe yırtıcılarından; balık topluluklarını düzenler.", t_opt=27, t_tol=6,
      home="amazon", noct=0.1, taxonomy="Carnivora · Mustelidae", requirements="Temiz, balıkça zengin nehir"),
    S(key="caiman", name="Kara kayman", sci="Melanosuchus niger", cls="reptile", group="carnivore", mass=100,
      lifespan=60, maturity=10, fecundity=15, habitats=["river", "floodplain"], eats={"fish": 0.6, "mammal": 0.3,
      "bird": 0.1}, diet="Balık, kapibara, kuşlar", role="Taşkın ovası tepe yırtıcısı; besin tuzlarını suya taşır.",
      t_opt=28, t_tol=5, home="amazon", noct=0.8, cam=0.7, max_prey=1.0, taxonomy="Crocodylia · Alligatoridae"),
    S(key="anaconda", name="Yeşil anakonda", sci="Eunectes murinus", cls="reptile", group="carnivore", mass=50,
      lifespan=15, maturity=4, fecundity=12, habitats=["river", "floodplain"], eats={"mammal": 0.6, "reptile": 0.2,
      "fish": 0.1, "bird": 0.1}, diet="Kapibara, pekari, kayman", role="Pusu avcısı büyük yılan.", t_opt=28,
      t_tol=5, home="amazon", noct=0.6, cam=0.8, max_prey=1.0, taxonomy="Squamata · Boidae"),
    S(key="harpy", name="Harpi kartalı", sci="Harpia harpyja", cls="bird", group="apex", mass=7, lifespan=30,
      maturity=5, fecundity=0.4, habitats=["canopy"], eats={"mammal": 0.9, "bird": 0.1},
      diet="Tembel hayvan, maymun", iucn="VU", max_prey=1.0,
      role="Kanopinin tepe yırtıcısı; ağaçtaki memeli nüfusunu düzenler.", t_opt=26, t_tol=6, home="amazon",
      noct=0.0, taxonomy="Accipitriformes · Accipitridae", requirements="Büyük ve yaşlı ağaçlar"),
    S(key="jaguar", name="Jaguar", sci="Panthera onca", cls="mammal", group="apex", mass=80, lifespan=15, maturity=3,
      fecundity=0.8, habitats=["forest_floor", "floodplain", "river", "understory"],
      eats={"mammal": 0.85, "reptile": 0.15}, diet="Pekari, kapibara, kayman, tapir", iucn="NT", max_prey=3.0,
      role="Amazon'un tepe yırtıcısı; otçul nüfusunu ve davranışını düzenler (anahtar tür).", t_opt=26, t_tol=8,
      home="amazon", noct=0.7, cam=0.8, taxonomy="Carnivora · Felidae", requirements="Geniş, bağlantılı orman"),
)

# ================================================================ SAVAN
_add(
    S(key="sav_grass", name="Savan otları", sci="Themeda triandra, Pennisetum spp.", cls="plant", group="producer",
      mass=0, lifespan=3, maturity=0.3, fecundity=0, habitats=["grassland", "woodland"], eats={}, tags=["grass"],
      diet="Fotosentez (C4)", role="Otlakçıların temel besini; yangın ve otlamaya uyumlu.", t_opt=24, t_tol=8,
      home="savanna", pb=3.0, taxonomy="Plantae · Poaceae"),
    S(key="acacia", name="Akasya ve çalı yaprakları", sci="Vachellia tortilis", cls="plant", group="producer", mass=0,
      lifespan=60, maturity=5, fecundity=0, habitats=["woodland", "riverine"], eats={}, tags=["browse", "seed"],
      diet="Fotosentez", role="Yaprak yiyicilerin besini; gölge ve yuva sağlar.", t_opt=24, t_tol=8, home="savanna",
      pb=1.0, taxonomy="Plantae · Fabaceae"),
    S(key="dung_beetle", name="Gübre böcekleri", sci="Scarabaeidae (topluluk)", cls="insect", group="decomposer",
      mass=2e-3, lifespan=1, maturity=0.3, fecundity=0, habitats=["grassland", "woodland"], eats={"detritus": 1.0},
      diet="Gübre", role="Gübreyi toprağa gömerek besin döngüsünü hızlandırır ve parazitleri azaltır.",
      t_opt=25, t_tol=8, home="savanna", taxonomy="Coleoptera · Scarabaeidae"),
    S(key="sav_termite", name="Mantar yetiştiren termitler", sci="Macrotermes spp.", cls="insect", group="decomposer",
      mass=1e-5, lifespan=1, maturity=0.2, fecundity=0, habitats=["grassland", "woodland"], eats={"detritus": 1.0},
      diet="Ölü ot ve odun", role="Tümsekleri 'verimlilik adaları' oluşturur; ekosistem mühendisidir.",
      t_opt=26, t_tol=8, home="savanna", taxonomy="Blattodea · Termitidae"),
    S(key="wildebeest", name="Ak sakallı antilop (gnu)", sci="Connochaetes taurinus", cls="mammal", group="herbivore",
      mass=200, lifespan=20, maturity=2, fecundity=0.85, habitats=["grassland"], eats={"grass": 1.0},
      diet="Kısa otlar", role="Büyük göçüyle otlağı biçer, besin tuzlarını taşır; aslanların ana avı.",
      t_opt=23, t_tol=10, home="savanna", noct=0.3, cam=0.3, taxonomy="Artiodactyla · Bovidae",
      requirements="Mevsimlik yağmura bağlı taze ot, düzenli su"),
    S(key="zebra", name="Ova zebrası", sci="Equus quagga", cls="mammal", group="herbivore", mass=250, lifespan=25,
      maturity=3, fecundity=0.7, habitats=["grassland", "woodland"], eats={"grass": 1.0}, diet="Uzun, sert otlar",
      iucn="NT", role="Uzun otları yiyerek gnulara taze sürgün açar (otlama ardışıklığı).", t_opt=23, t_tol=10,
      home="savanna", cam=0.5, taxonomy="Perissodactyla · Equidae"),
    S(key="gazelle", name="Thomson ceylanı", sci="Eudorcas thomsonii", cls="mammal", group="herbivore", mass=20,
      lifespan=12, maturity=1, fecundity=1.5, habitats=["grassland"], eats={"grass": 0.8, "browse": 0.2},
      diet="Kısa ot ve filizler", iucn="NT", role="Çitalar için ana av.", t_opt=24, t_tol=10, home="savanna",
      cam=0.6, taxonomy="Artiodactyla · Bovidae"),
    S(key="giraffe", name="Zürafa", sci="Giraffa camelopardalis", cls="mammal", group="herbivore", mass=1000,
      lifespan=25, maturity=4, fecundity=0.5, habitats=["woodland", "riverine"], eats={"browse": 1.0},
      diet="Akasya yaprakları", iucn="VU", role="Yüksek dallarda yaprak yiyerek ağaç yapısını şekillendirir.",
      t_opt=24, t_tol=10, home="savanna", cam=0.6, taxonomy="Artiodactyla · Giraffidae"),
    S(key="elephant", name="Afrika fili", sci="Loxodonta africana", cls="mammal", group="herbivore", mass=4000,
      lifespan=65, maturity=12, fecundity=0.25, habitats=["grassland", "woodland", "riverine", "waterhole"],
      eats={"grass": 0.5, "browse": 0.5}, diet="Ot, yaprak, kabuk, meyve", iucn="EN",
      role="Ekosistem mühendisi: ağaçları devirerek otlağı açık tutar, su kuyuları kazar.", t_opt=24, t_tol=10,
      home="savanna", cam=0.2, taxonomy="Proboscidea · Elephantidae", requirements="Günde 100+ litre su"),
    S(key="lion", name="Aslan", sci="Panthera leo", cls="mammal", group="apex", mass=150, lifespan=14, maturity=3.5,
      fecundity=0.9, habitats=["grassland", "woodland"], eats={"mammal": 1.0}, diet="Gnu, zebra, manda",
      iucn="VU", pack=True, max_prey=8.0, role="Tepe yırtıcı; otçul sayılarını ve otlama davranışını düzenler.",
      t_opt=24, t_tol=10, home="savanna", noct=0.7, cam=0.7, taxonomy="Carnivora · Felidae"),
    S(key="hyena", name="Benekli sırtlan", sci="Crocuta crocuta", cls="mammal", group="carnivore", mass=60,
      lifespan=20, maturity=3, fecundity=1.0, habitats=["grassland", "woodland"], eats={"mammal": 0.7, "carrion": 0.3},
      diet="Avladığı toynaklılar ve leşler", pack=True, max_prey=5.0,
      role="Hem avcı hem leşçil; hastalıklı hayvanları ayıklar.", t_opt=24, t_tol=10, home="savanna", noct=0.8,
      cam=0.6, taxonomy="Carnivora · Hyaenidae"),
    S(key="cheetah", name="Çita", sci="Acinonyx jubatus", cls="mammal", group="carnivore", mass=50, lifespan=12,
      maturity=2.5, fecundity=1.2, habitats=["grassland"], eats={"mammal": 1.0}, diet="Ceylan", iucn="VU",
      max_prey=1.0, role="Hızlı küçük toynaklıların avcısı.", t_opt=24, t_tol=9, home="savanna", noct=0.1, cam=0.7,
      taxonomy="Carnivora · Felidae"),
    S(key="vulture", name="Ak sırtlı akbaba", sci="Gyps africanus", cls="bird", group="carnivore", mass=5,
      lifespan=25, maturity=5, fecundity=0.5, habitats=["grassland", "woodland"], eats={"carrion": 1.0},
      diet="Leş", iucn="CR", role="Leşleri hızla temizleyerek hastalık yayılmasını önler.", t_opt=24, t_tol=10,
      home="savanna", noct=0.0, taxonomy="Accipitriformes · Accipitridae"),
)

# ================================================================ ARKTİK TUNDRA
_add(
    S(key="lichen", name="Ren geyiği likeni", sci="Cladonia rangiferina", cls="plant", group="producer", mass=0,
      lifespan=100, maturity=10, fecundity=0, habitats=["tundra"], eats={}, tags=["lichen"],
      diet="Mantar–alg ortaklığı", role="Kışın karibunun ana besini; çok yavaş büyür.", t_opt=-5, t_tol=15,
      home="arctic", pb=0.1, taxonomy="Fungi · Cladoniaceae"),
    S(key="sedge", name="Sazlar ve pamuk otu", sci="Carex spp., Eriophorum spp.", cls="plant", group="producer",
      mass=0, lifespan=5, maturity=1, fecundity=0, habitats=["tundra", "wetland"], eats={}, tags=["grass", "seed"],
      diet="Fotosentez", role="Yaz aylarında otçulların başlıca besini.", t_opt=-2, t_tol=15, home="arctic", pb=1.0,
      taxonomy="Plantae · Cyperaceae"),
    S(key="dwarf_willow", name="Cüce söğüt ve huş", sci="Salix arctica, Betula nana", cls="plant", group="producer",
      mass=0, lifespan=50, maturity=5, fecundity=0, habitats=["tundra", "wetland"], eats={}, tags=["browse"],
      diet="Fotosentez", role="Tavşan, misk öküzü ve kar tavuğunun besini.", t_opt=-3, t_tol=15, home="arctic", pb=0.6,
      taxonomy="Plantae · Salicaceae"),
    S(key="tundra_invert", name="Toprak omurgasızları", sci="Collembola, Acari (topluluk)", cls="invert",
      group="decomposer", mass=1e-6, lifespan=0.5, maturity=0.1, fecundity=0, habitats=["tundra", "wetland"],
      eats={"detritus": 1.0}, diet="Ölü bitki", role="Soğuk toprakta ayrışmayı başlatır.", t_opt=-2, t_tol=16,
      home="arctic", taxonomy="Arthropoda"),
    S(key="lemming", name="Kahverengi lemming", sci="Lemmus trimucronatus", cls="mammal", group="herbivore",
      mass=0.07, lifespan=2, maturity=0.15, fecundity=12, habitats=["tundra", "wetland"],
      eats={"grass": 0.8, "browse": 0.2}, diet="Saz ve yosun",
      role="Tundra besin ağının merkezi: baykuş ve tilkilerin nüfusu lemming döngülerini izler.", t_opt=-8, t_tol=14,
      home="arctic", noct=0.5, cam=0.6, taxonomy="Rodentia · Cricetidae"),
    S(key="arctic_hare", name="Kutup tavşanı", sci="Lepus arcticus", cls="mammal", group="herbivore", mass=4,
      lifespan=5, maturity=1, fecundity=5, habitats=["tundra", "rocky"], eats={"browse": 0.8, "grass": 0.2},
      diet="Söğüt, saz", role="Kurt, tilki ve baykuşlar için av.", t_opt=-10, t_tol=15, home="arctic", cam=0.9,
      taxonomy="Lagomorpha · Leporidae"),
    S(key="caribou", name="Karibu (ren geyiği)", sci="Rangifer tarandus", cls="mammal", group="herbivore", mass=120,
      lifespan=15, maturity=2, fecundity=0.8, habitats=["tundra", "wetland"],
      eats={"lichen": 0.6, "grass": 0.25, "browse": 0.15}, diet="Liken, saz, söğüt", iucn="VU",
      role="Göçmen otçul; kurtların ana avı, besin tuzlarını tundra boyunca taşır.", t_opt=-8, t_tol=15,
      home="arctic", cam=0.4, taxonomy="Artiodactyla · Cervidae"),
    S(key="muskox", name="Misk öküzü", sci="Ovibos moschatus", cls="mammal", group="herbivore", mass=300,
      lifespan=20, maturity=3, fecundity=0.6, habitats=["tundra"], eats={"grass": 0.6, "browse": 0.4},
      diet="Saz, söğüt", role="Kalın kürkü ile aşırı soğuğa uyumlu büyük otçul.", t_opt=-15, t_tol=14,
      home="arctic", cam=0.3, taxonomy="Artiodactyla · Bovidae"),
    S(key="ptarmigan", name="Kaya kar tavuğu", sci="Lagopus muta", cls="bird", group="herbivore", mass=0.5,
      lifespan=5, maturity=1, fecundity=8, habitats=["tundra", "rocky"], eats={"browse": 0.8, "seed": 0.2},
      diet="Tomurcuk, yaprak", role="Mevsimsel tüy değişimiyle kamufle olan av kuşu.", t_opt=-8, t_tol=15,
      home="arctic", cam=0.9, taxonomy="Galliformes · Phasianidae"),
    S(key="arctic_fox", name="Kutup tilkisi", sci="Vulpes lagopus", cls="mammal", group="carnivore", mass=4,
      lifespan=4, maturity=1, fecundity=6, habitats=["tundra", "coast", "sea_ice"],
      eats={"mammal": 0.6, "bird": 0.2, "carrion": 0.2}, diet="Lemming, kuş, leş", max_prey=1.5,
      role="Lemming nüfusuna bağımlı küçük yırtıcı.", t_opt=-12, t_tol=16, home="arctic", cam=0.9,
      taxonomy="Carnivora · Canidae"),
    S(key="snowy_owl", name="Kar baykuşu", sci="Bubo scandiacus", cls="bird", group="carnivore", mass=2,
      lifespan=10, maturity=2, fecundity=3, habitats=["tundra"], eats={"mammal": 0.9, "bird": 0.1},
      diet="Lemming, tavşan", iucn="VU", max_prey=2.5,
      role="Lemming bolluğuna göre üreyen yırtıcı kuş.", t_opt=-10, t_tol=16, home="arctic", noct=0.4, cam=0.8,
      taxonomy="Strigiformes · Strigidae"),
    S(key="wolf", name="Gri kurt", sci="Canis lupus", cls="mammal", group="apex", mass=40, lifespan=8,
      maturity=2, fecundity=2.5, habitats=["tundra", "grassland", "riparian", "woodland", "deciduous_forest",
      "coniferous_forest", "meadow"], eats={"mammal": 1.0}, diet="Geyik, karibu, bizon, tavşan", pack=True,
      max_prey=10.0, role="Tepe yırtıcı; trofik çağlayanın klasik örneği (Yellowstone).", t_opt=0, t_tol=20,
      home="arctic", noct=0.5, cam=0.6, taxonomy="Carnivora · Canidae"),
)

# ================================================================ ANTARKTİKA
_add(
    S(key="ant_phyto", name="Fitoplankton (diyatomlar)", sci="Fragilariopsis, Chaetoceros spp.", cls="plant",
      group="producer", mass=0, lifespan=0.01, maturity=0.01, fecundity=0, habitats=["open_ocean", "sea_ice", "coast"],
      eats={}, tags=["phyto"], realm="marine", diet="Fotosentez",
      role="Güney Okyanusu'nun tüm besin ağının tabanı.", t_opt=0, t_tol=4, home="antarctic", pb=15.0,
      taxonomy="Bacillariophyta"),
    S(key="ice_algae", name="Deniz buzu algleri", sci="Buz altı diyatom toplulukları", cls="plant", group="producer",
      mass=0, lifespan=0.1, maturity=0.05, fecundity=0, habitats=["sea_ice"], eats={}, tags=["phyto", "algae"],
      realm="marine", diet="Fotosentez", role="Kışın krilin yaşamasını sağlayan buz altı besin kaynağı.",
      t_opt=-1.5, t_tol=2.5, home="antarctic", pb=8.0, taxonomy="Bacillariophyta",
      requirements="Deniz buzu örtüsü"),
    S(key="copepod", name="Kopepodlar", sci="Calanoides acutus", cls="invert", group="herbivore", mass=1e-6,
      lifespan=1, maturity=0.5, fecundity=0, habitats=["open_ocean", "coast"], eats={"phyto": 1.0},
      tags=["zooplankton"], realm="marine", diet="Fitoplankton", role="Küçük balıkların ana besini.",
      t_opt=0, t_tol=4, home="antarctic", taxonomy="Crustacea · Copepoda"),
    S(key="krill", name="Antarktik kril", sci="Euphausia superba", cls="invert", group="herbivore", mass=1e-3,
      lifespan=6, maturity=2, fecundity=0, habitats=["open_ocean", "sea_ice", "coast"], eats={"phyto": 1.0},
      tags=["zooplankton", "krill"], realm="marine", diet="Fitoplankton, buz algleri",
      role="Anahtar tür: balinalar, foklar, penguenler ve balıklar doğrudan krile bağlıdır.", t_opt=-0.5, t_tol=3,
      home="antarctic", taxonomy="Crustacea · Euphausiidae", requirements="Deniz buzu (larvalar için)"),
    S(key="silverfish", name="Antarktik gümüş balığı", sci="Pleuragramma antarctica", cls="fish", group="carnivore",
      mass=0.02, lifespan=10, maturity=3, fecundity=10000, habitats=["open_ocean", "coast", "sea_ice"],
      eats={"zooplankton": 1.0}, realm="marine", diet="Kopepod, kril larvaları",
      role="Penguen ve fokların başlıca balık avı.", t_opt=-1.5, t_tol=2.5, home="antarctic", cam=0.6,
      taxonomy="Perciformes · Nototheniidae"),
    S(key="adelie", name="Adelie pengueni", sci="Pygoscelis adeliae", cls="bird", group="carnivore", mass=4.5,
      lifespan=15, maturity=4, fecundity=1.0, habitats=["coast", "sea_ice", "open_ocean"],
      eats={"krill": 0.8, "fish": 0.2}, tags=["penguin"], realm="marine", diet="Kril, balık",
      role="Krille beslenen buz bağımlı penguen.", t_opt=-2, t_tol=7, home="antarctic", cam=0.6,
      taxonomy="Sphenisciformes · Spheniscidae", requirements="Deniz buzu ve kayalık kıyı"),
    S(key="emperor", name="İmparator penguen", sci="Aptenodytes forsteri", cls="bird", group="carnivore", mass=30,
      lifespan=20, maturity=5, fecundity=0.6, habitats=["sea_ice", "open_ocean"],
      eats={"fish": 0.7, "krill": 0.3}, tags=["penguin"], realm="marine", diet="Balık, kalamar, kril", iucn="NT",
      role="Kışın buz üzerinde üreyen en büyük penguen.", t_opt=-10, t_tol=10, home="antarctic", cam=0.5,
      taxonomy="Sphenisciformes · Spheniscidae", requirements="Kararlı kara-buzu (fast ice)"),
    S(key="crabeater", name="Yengeçyiyen fok", sci="Lobodon carcinophaga", cls="mammal", group="carnivore",
      mass=200, lifespan=30, maturity=4, fecundity=0.8, habitats=["sea_ice", "open_ocean"], eats={"krill": 1.0},
      tags=["seal"], realm="marine", diet="Kril", role="Dünyanın en kalabalık foku; krilin büyük tüketicisi.",
      t_opt=-2, t_tol=8, home="antarctic", cam=0.4, taxonomy="Carnivora · Phocidae"),
    S(key="weddell", name="Weddell foku", sci="Leptonychotes weddellii", cls="mammal", group="carnivore", mass=450,
      lifespan=25, maturity=4, fecundity=0.8, habitats=["sea_ice", "coast"], eats={"fish": 1.0}, tags=["seal"],
      realm="marine", diet="Balık, kalamar", role="Buz altı balık avcısı.", t_opt=-2, t_tol=8, home="antarctic",
      cam=0.4, taxonomy="Carnivora · Phocidae"),
    S(key="leopard_seal", name="Leopar foku", sci="Hydrurga leptonyx", cls="mammal", group="carnivore", mass=400,
      lifespan=26, maturity=4, fecundity=0.8, habitats=["sea_ice", "coast", "open_ocean"],
      eats={"penguin": 0.4, "krill": 0.4, "seal": 0.2}, tags=["seal"], realm="marine",
      diet="Penguen, kril, genç foklar", max_prey=1.0, role="Penguen ve genç fokların avcısı.", t_opt=-2,
      t_tol=8, home="antarctic", cam=0.5, taxonomy="Carnivora · Phocidae"),
    S(key="minke", name="Antarktik minke balinası", sci="Balaenoptera bonaerensis", cls="mammal", group="carnivore",
      mass=7000, lifespan=50, maturity=7, fecundity=0.5, habitats=["open_ocean", "sea_ice"], eats={"krill": 1.0},
      realm="marine", diet="Kril (süzerek)", iucn="NT", role="Krili süzerek beslenir; dışkısı demir gübrelemesi yapar.",
      t_opt=-1, t_tol=8, home="antarctic", cam=0.3, taxonomy="Cetacea · Balaenopteridae"),
    S(key="orca", name="Katil balina (orka)", sci="Orcinus orca", cls="mammal", group="apex", mass=4500,
      lifespan=50, maturity=12, fecundity=0.2, habitats=["open_ocean", "sea_ice", "coast"],
      eats={"seal": 0.6, "penguin": 0.1, "mammal": 0.2, "fish": 0.1}, realm="marine",
      diet="Foklar, penguenler, balinalar", pack=True, max_prey=3.0,
      role="Okyanusun tepe yırtıcısı; fok nüfusunu düzenler.", t_opt=5, t_tol=15, home="antarctic", cam=0.4,
      taxonomy="Cetacea · Delphinidae"),
)

# ================================================================ AVUSTRALYA OUTBACK
_add(
    S(key="spinifex", name="Spinifex ve kurak otlar", sci="Triodia spp.", cls="plant", group="producer", mass=0,
      lifespan=30, maturity=2, fecundity=0, habitats=["grassland", "shrubland", "rocky"], eats={}, tags=["grass"],
      diet="Fotosentez", role="Kurak topraklarda örtü ve barınak sağlar.", t_opt=24, t_tol=10, home="australia",
      pb=0.8, taxonomy="Plantae · Poaceae"),
    S(key="mulga", name="Mulga ve tuzlu çalılar", sci="Acacia aneura, Atriplex spp.", cls="plant", group="producer",
      mass=0, lifespan=100, maturity=5, fecundity=0, habitats=["shrubland", "grassland"], eats={}, tags=["browse"],
      diet="Fotosentez", role="Kuraklığa dayanıklı çalı örtüsü.", t_opt=24, t_tol=10, home="australia", pb=0.6,
      taxonomy="Plantae · Fabaceae"),
    S(key="ephemeral", name="Tohumlar ve geçici otlar", sci="Yağmur sonrası açan tek yıllıklar", cls="plant",
      group="producer", mass=0, lifespan=0.5, maturity=0.2, fecundity=0, habitats=["grassland", "shrubland"], eats={},
      tags=["seed", "fruit"], diet="Fotosentez", role="Yağmurdan sonra patlama yapan besin kaynağı.", t_opt=24,
      t_tol=10, home="australia", pb=2.0, taxonomy="Plantae"),
    S(key="aus_termite", name="Spinifex termitleri", sci="Nasutitermes triodiae", cls="insect", group="decomposer",
      mass=1e-5, lifespan=1, maturity=0.2, fecundity=0, habitats=["grassland", "shrubland"], eats={"detritus": 1.0},
      diet="Kuru ot", role="Kurak bölgede ayrışmanın ana yolu; birçok sürüngenin avı.", t_opt=26, t_tol=10,
      home="australia", taxonomy="Blattodea · Termitidae"),
    S(key="grasshopper_au", name="Çekirgeler ve otçul böcekler", sci="Acrididae (topluluk)", cls="insect",
      group="herbivore", mass=1e-3, lifespan=0.5, maturity=0.2, fecundity=0, habitats=["grassland", "shrubland"],
      eats={"grass": 0.6, "seed": 0.4}, diet="Ot ve tohum", role="Sürüngen ve kuşlar için başlıca böcek besini.",
      t_opt=27, t_tol=9, home="australia", taxonomy="Orthoptera · Acrididae"),
    S(key="red_kangaroo", name="Kızıl kanguru", sci="Osphranter rufus", cls="mammal", group="herbivore", mass=40,
      lifespan=20, maturity=2, fecundity=1.0, habitats=["grassland", "shrubland"], eats={"grass": 0.8, "browse": 0.2},
      diet="Ot ve yeşil bitkiler", role="Outback'in baskın otçulu; dingoların ana avı.", t_opt=24, t_tol=12,
      home="australia", noct=0.6, cam=0.6, taxonomy="Diprotodontia · Macropodidae"),
    S(key="hopping_mouse", name="Spinifex zıplayan faresi", sci="Notomys alexis", cls="mammal", group="herbivore",
      mass=0.03, lifespan=3, maturity=0.2, fecundity=12, habitats=["grassland", "shrubland"],
      eats={"seed": 0.8, "browse": 0.2}, diet="Tohum, yeşil bitki", role="Su içmeden yaşayabilen tohum yiyici.",
      t_opt=26, t_tol=12, home="australia", noct=1.0, cam=0.8, taxonomy="Rodentia · Muridae"),
    S(key="emu", name="Emu", sci="Dromaius novaehollandiae", cls="bird", group="omnivore", mass=35, lifespan=15,
      maturity=2, fecundity=8, habitats=["grassland", "shrubland"], eats={"seed": 0.5, "fruit": 0.2, "insect": 0.3},
      diet="Tohum, meyve, böcek", role="Uzun mesafeli tohum dağıtıcı.", t_opt=24, t_tol=12, home="australia",
      cam=0.5, taxonomy="Casuariiformes · Dromaiidae"),
    S(key="bilby", name="Büyük bilbi", sci="Macrotis lagotis", cls="mammal", group="omnivore", mass=1.5,
      lifespan=6, maturity=0.5, fecundity=3, habitats=["grassland", "shrubland"], eats={"insect": 0.6, "seed": 0.4},
      diet="Termit, larva, tohum", iucn="VU", role="Kazdığı yuvalarla toprağı karıştırır.", t_opt=25, t_tol=10,
      home="australia", noct=1.0, cam=0.6, taxonomy="Peramelemorphia · Thylacomyidae"),
    S(key="bearded_dragon", name="Sakallı ejder", sci="Pogona vitticeps", cls="reptile", group="omnivore", mass=0.4,
      lifespan=10, maturity=1.5, fecundity=40, habitats=["shrubland", "rocky", "grassland"],
      eats={"insect": 0.7, "browse": 0.3}, diet="Böcek, yaprak", role="Böcek avcısı sürüngen.", t_opt=30, t_tol=8,
      home="australia", noct=0.0, cam=0.8, taxonomy="Squamata · Agamidae"),
    S(key="quoll", name="Kuzey kuollu", sci="Dasyurus hallucatus", cls="mammal", group="carnivore", mass=0.6,
      lifespan=2, maturity=1, fecundity=7, habitats=["rocky", "shrubland", "grassland"],
      eats={"insect": 0.4, "mammal": 0.3, "reptile": 0.2, "amphibian": 0.1}, diet="Böcek, küçük memeli, sürüngen",
      iucn="EN", max_prey=1.5, role="Küçük keseli yırtıcı; şeker kamışı kurbağası nedeniyle hızla azaldı.",
      t_opt=26, t_tol=10, home="australia", noct=1.0, cam=0.6, taxonomy="Dasyuromorphia · Dasyuridae"),
    S(key="goanna", name="Kum varanı (goanna)", sci="Varanus gouldii", cls="reptile", group="carnivore", mass=3,
      lifespan=20, maturity=3, fecundity=8, habitats=["grassland", "shrubland", "rocky"],
      eats={"reptile": 0.3, "mammal": 0.3, "insect": 0.3, "amphibian": 0.1}, diet="Sürüngen, kemirgen, böcek, yumurta",
      role="Orta düzey yırtıcı sürüngen.", t_opt=30, t_tol=8, home="australia", noct=0.0, cam=0.7, max_prey=1.0,
      taxonomy="Squamata · Varanidae"),
    S(key="wedge_eagle", name="Kama kuyruklu kartal", sci="Aquila audax", cls="bird", group="carnivore", mass=4,
      lifespan=25, maturity=5, fecundity=0.8, habitats=["grassland", "shrubland", "rocky"],
      eats={"mammal": 0.6, "reptile": 0.2, "carrion": 0.2}, diet="Tavşan, küçük kanguru, sürüngen, leş",
      max_prey=3.0, role="Açık alanların yırtıcı kuşu.", t_opt=24, t_tol=12, home="australia", noct=0.0,
      taxonomy="Accipitriformes · Accipitridae"),
    S(key="dingo", name="Dingo", sci="Canis familiaris (dingo)", cls="mammal", group="apex", mass=15, lifespan=10,
      maturity=2, fecundity=2.5, habitats=["grassland", "shrubland", "rocky"],
      eats={"mammal": 0.85, "reptile": 0.1, "carrion": 0.05}, diet="Kanguru, tavşan, küçük memeliler",
      pack=True, max_prey=4.0, role="Tepe yırtıcı; kanguru ve istilacı tilki/kedi sayılarını baskılar.",
      t_opt=24, t_tol=12, home="australia", noct=0.6, cam=0.6, taxonomy="Carnivora · Canidae"),
)

# ================================================================ MERCAN RESİFİ
_add(
    S(key="reef_phyto", name="Tropikal fitoplankton", sci="Trichodesmium, Synechococcus vb.", cls="plant",
      group="producer", mass=0, lifespan=0.01, maturity=0.01, fecundity=0, habitats=["open_water", "lagoon", "reef"],
      eats={}, tags=["phyto"], realm="marine", diet="Fotosentez", role="Zooplanktonun besini.", t_opt=27,
      t_tol=3, home="coral", pb=15.0, taxonomy="Cyanobacteria / Algae"),
    S(key="coral", name="Taş mercanlar", sci="Acropora spp. (zooksantel ortaklığı)", cls="plant", group="producer",
      mass=0, lifespan=50, maturity=4, fecundity=0, habitats=["reef", "lagoon"], eats={}, tags=["coral"],
      realm="marine", diet="Simbiyotik alglerin fotosentezi + plankton",
      role="Resifin yapısını kuran 'ekosistem mühendisi'. Not: mercan hayvandır; burada simbiyotik algleriyle "
           "birlikte üretici olarak modellenmiştir.", t_opt=26.5, t_tol=1.0, home="coral", pb=0.5, iucn="NT",
      taxonomy="Cnidaria · Acroporidae", requirements="Berrak, sıcak (23–29 °C), besince fakir su"),
    S(key="turf_algae", name="Çim algler ve makroalgler", sci="Turf algae, Sargassum spp.", cls="plant",
      group="producer", mass=0, lifespan=0.5, maturity=0.1, fecundity=0, habitats=["reef", "lagoon"], eats={},
      tags=["algae"], realm="marine", diet="Fotosentez",
      role="Otlayıcılar azalırsa mercanlarla rekabet ederek resifi kaplar.", t_opt=27, t_tol=5, home="coral",
      pb=10.0, taxonomy="Chlorophyta / Rhodophyta / Phaeophyceae"),
    S(key="seagrass", name="Deniz çayırı", sci="Halophila, Zostera spp.", cls="plant", group="producer", mass=0,
      lifespan=5, maturity=1, fecundity=0, habitats=["seagrass", "lagoon"], eats={}, tags=["seagrass"],
      realm="marine", diet="Fotosentez", role="Deniz kaplumbağalarının besini; yavru balıklar için barınak.",
      t_opt=26, t_tol=4, home="coral", pb=3.0, taxonomy="Plantae · Hydrocharitaceae"),
    S(key="reef_zoopl", name="Zooplankton", sci="Kopepod ve larva toplulukları", cls="invert", group="herbivore",
      mass=1e-6, lifespan=0.1, maturity=0.05, fecundity=0, habitats=["open_water", "lagoon", "reef"],
      eats={"phyto": 1.0}, tags=["zooplankton"], realm="marine", diet="Fitoplankton",
      role="Plankton yiyen balıkların besini.", t_opt=27, t_tol=4, home="coral", taxonomy="Crustacea"),
    S(key="urchin", name="Uzun dikenli deniz kestanesi", sci="Diadema setosum", cls="invert", group="herbivore",
      mass=0.1, lifespan=5, maturity=1, fecundity=0, habitats=["reef", "lagoon"], eats={"algae": 1.0},
      realm="marine", diet="Algler", role="Alg otlayıcısı; resifin alg tarafından boğulmasını önler.",
      t_opt=27, t_tol=4, home="coral", noct=0.9, taxonomy="Echinodermata · Diadematidae"),
    S(key="cots", name="Dikenli deniz yıldızı", sci="Acanthaster planci", cls="invert", group="herbivore", mass=1,
      lifespan=8, maturity=2, fecundity=0, habitats=["reef"], eats={"coral": 1.0}, realm="marine",
      diet="Mercan polipleri", role="Doğal mercan tüketicisi; salgın dönemlerinde resifleri tahrip eder.",
      t_opt=27, t_tol=3, home="coral", noct=0.7, cam=0.4, taxonomy="Echinodermata · Acanthasteridae"),
    S(key="parrotfish", name="Papağan balığı", sci="Chlorurus microrhinos", cls="fish", group="herbivore", mass=2,
      lifespan=15, maturity=3, fecundity=5000, habitats=["reef", "lagoon"], eats={"algae": 0.85, "coral": 0.15},
      realm="marine", diet="Alg ve ölü mercan yüzeyi",
      role="Algleri kazıyarak mercan yavrularına yer açar; kum üretir.", t_opt=27, t_tol=3, home="coral",
      cam=0.4, taxonomy="Perciformes · Scaridae"),
    S(key="surgeonfish", name="Cerrah balığı", sci="Acanthurus lineatus", cls="fish", group="herbivore", mass=0.3,
      lifespan=20, maturity=2, fecundity=10000, habitats=["reef"], eats={"algae": 1.0}, realm="marine",
      diet="Çim algler", role="Alg otlayıcısı.", t_opt=27, t_tol=3, home="coral", cam=0.4,
      taxonomy="Perciformes · Acanthuridae"),
    S(key="damselfish", name="Mercan balıkları (çipura türü küçük balıklar)", sci="Pomacentrus spp.", cls="fish",
      group="omnivore", mass=0.02, lifespan=5, maturity=1, fecundity=5000, habitats=["reef", "lagoon"],
      eats={"zooplankton": 0.6, "algae": 0.4}, realm="marine", diet="Zooplankton, alg",
      role="Yırtıcı balıkların ana avı.", t_opt=27, t_tol=3, home="coral", cam=0.5, taxonomy="Perciformes · Pomacentridae"),
    S(key="green_turtle", name="Yeşil deniz kaplumbağası", sci="Chelonia mydas", cls="reptile", group="herbivore",
      mass=150, lifespan=70, maturity=25, fecundity=100, habitats=["seagrass", "lagoon", "reef"],
      eats={"seagrass": 0.8, "algae": 0.2}, realm="marine", diet="Deniz çayırı ve alg", iucn="EN",
      role="Deniz çayırlarını 'biçerek' sağlıklı tutar.", t_opt=26, t_tol=4, home="coral", cam=0.5,
      taxonomy="Testudines · Cheloniidae"),
    S(key="octopus", name="Gündüz ahtapotu", sci="Octopus cyanea", cls="invert", group="carnivore", mass=1.5,
      lifespan=1.2, maturity=0.8, fecundity=0, habitats=["reef", "lagoon"], eats={"invert": 0.5, "fish": 0.5},
      realm="marine", diet="Kabuklular, balık", max_prey=0.5, role="Zeki ve kamuflaj ustası avcı.", t_opt=27,
      t_tol=3, home="coral", cam=1.0, taxonomy="Cephalopoda · Octopodidae"),
    S(key="grouper", name="Mercan alabalığı (lagos)", sci="Plectropomus leopardus", cls="fish", group="carnivore",
      mass=3, lifespan=14, maturity=2, fecundity=50000, habitats=["reef"], eats={"fish": 0.85, "invert": 0.15},
      realm="marine", diet="Küçük resif balıkları", max_prey=0.5, role="Orta-üst düzey yırtıcı balık.",
      t_opt=27, t_tol=3, home="coral", cam=0.6, taxonomy="Perciformes · Serranidae"),
    S(key="reef_shark", name="Gri resif köpekbalığı", sci="Carcharhinus amblyrhynchos", cls="fish", group="apex",
      mass=25, lifespan=25, maturity=7, fecundity=2, habitats=["reef", "open_water"],
      eats={"fish": 0.8, "invert": 0.2}, realm="marine", diet="Resif balıkları, ahtapot", iucn="EN",
      max_prey=0.5, role="Tepe yırtıcı; orta düzey yırtıcıları düzenleyerek otlayıcı balıkları dolaylı korur.",
      t_opt=27, t_tol=4, home="coral", cam=0.4, taxonomy="Carcharhiniformes · Carcharhinidae"),
)

# ================================================================ AVRUPA ORMANLARI
_add(
    S(key="eu_foliage", name="Meşe ve kayın yaprakları", sci="Quercus robur, Fagus sylvatica", cls="plant",
      group="producer", mass=0, lifespan=200, maturity=40, fecundity=0, habitats=["deciduous_forest", "coniferous_forest"],
      eats={}, tags=["browse"], diet="Fotosentez", role="Ormanın birincil üreticisi ve yaşam alanı.", t_opt=10,
      t_tol=10, home="europe", pb=1.0, taxonomy="Plantae · Fagaceae"),
    S(key="acorn", name="Palamut ve tohumlar", sci="Quercus, Fagus, Corylus", cls="plant", group="producer", mass=0,
      lifespan=200, maturity=40, fecundity=0, habitats=["deciduous_forest", "coniferous_forest"], eats={},
      tags=["seed", "fruit"], diet="Fotosentez", role="Sincap, fare, yaban domuzunun kış besini.", t_opt=10,
      t_tol=10, home="europe", pb=2.0, taxonomy="Plantae"),
    S(key="eu_meadow", name="Çayır otları", sci="Festuca, Dactylis, Trifolium", cls="plant", group="producer", mass=0,
      lifespan=5, maturity=0.5, fecundity=0, habitats=["meadow", "deciduous_forest"], eats={}, tags=["grass"],
      diet="Fotosentez", role="Geyik ve tavşanların otladığı açık alanlar.", t_opt=10, t_tol=10, home="europe",
      pb=2.0, taxonomy="Plantae · Poaceae"),
    S(key="earthworm", name="Toprak solucanı", sci="Lumbricus terrestris", cls="invert", group="decomposer",
      mass=5e-3, lifespan=6, maturity=1, fecundity=0, habitats=["deciduous_forest", "meadow", "coniferous_forest"],
      eats={"detritus": 1.0}, diet="Ölü yaprak", role="Toprağı havalandırır, yaprakları toprağa karıştırır.",
      t_opt=10, t_tol=10, home="europe", taxonomy="Annelida · Lumbricidae"),
    S(key="eu_insects", name="Orman böcekleri (tırtıllar, kınkanatlılar)", sci="Lepidoptera, Coleoptera", cls="insect",
      group="herbivore", mass=1e-3, lifespan=1, maturity=0.5, fecundity=0, habitats=["deciduous_forest",
      "coniferous_forest", "meadow"], eats={"browse": 0.8, "grass": 0.2}, diet="Yaprak",
      role="Ötücü kuşların yavru besini.", t_opt=12, t_tol=10, home="europe", taxonomy="Insecta"),
    S(key="red_deer", name="Kızıl geyik", sci="Cervus elaphus", cls="mammal", group="herbivore", mass=120,
      lifespan=15, maturity=2, fecundity=0.8, habitats=["deciduous_forest", "coniferous_forest", "meadow"],
      eats={"grass": 0.5, "browse": 0.5}, diet="Ot, yaprak, filiz", role="Otlayarak orman yenilenmesini etkiler.",
      t_opt=8, t_tol=12, home="europe", noct=0.5, cam=0.6, taxonomy="Artiodactyla · Cervidae"),
    S(key="roe_deer", name="Karaca", sci="Capreolus capreolus", cls="mammal", group="herbivore", mass=25,
      lifespan=10, maturity=1.2, fecundity=1.6, habitats=["deciduous_forest", "meadow"],
      eats={"browse": 0.7, "grass": 0.3}, diet="Filiz, yaprak, ot", role="Vaşağın ana avı.", t_opt=9, t_tol=12,
      home="europe", noct=0.5, cam=0.7, taxonomy="Artiodactyla · Cervidae"),
    S(key="wild_boar", name="Yaban domuzu", sci="Sus scrofa", cls="mammal", group="omnivore", mass=80, lifespan=10,
      maturity=1.5, fecundity=4, habitats=["deciduous_forest", "coniferous_forest", "meadow"],
      eats={"seed": 0.5, "grass": 0.2, "invert": 0.2, "carrion": 0.1}, diet="Palamut, kök, solucan, leş",
      role="Toprağı eşeleyerek tohumların çimlenmesine yardım eder.", t_opt=10, t_tol=14, home="europe",
      noct=0.8, cam=0.6, taxonomy="Artiodactyla · Suidae"),
    S(key="red_squirrel", name="Kızıl sincap", sci="Sciurus vulgaris", cls="mammal", group="herbivore", mass=0.3,
      lifespan=6, maturity=1, fecundity=5, habitats=["deciduous_forest", "coniferous_forest"],
      eats={"seed": 0.9, "fruit": 0.1}, diet="Tohum, kozalak, mantar",
      role="Gömdüğü tohumları unutarak ağaç dağılımına katkı sağlar.", t_opt=8, t_tol=12, home="europe",
      noct=0.0, cam=0.5, taxonomy="Rodentia · Sciuridae"),
    S(key="wood_mouse", name="Orman faresi", sci="Apodemus sylvaticus", cls="mammal", group="omnivore", mass=0.02,
      lifespan=2, maturity=0.2, fecundity=15, habitats=["deciduous_forest", "meadow"],
      eats={"seed": 0.7, "insect": 0.3}, diet="Tohum, böcek", role="Baykuş ve tilkilerin ana avı.", t_opt=10,
      t_tol=12, home="europe", noct=0.9, cam=0.7, taxonomy="Rodentia · Muridae"),
    S(key="rabbit", name="Avrupa yabani tavşanı", sci="Oryctolagus cuniculus", cls="mammal", group="herbivore",
      mass=1.5, lifespan=9, maturity=0.4, fecundity=20, habitats=["meadow", "grassland", "shrubland"],
      eats={"grass": 1.0}, diet="Ot", iucn="EN",
      role="Anavatanı İberya'da (nesli tehlikede) önemli av; Avustralya'da yıkıcı istilacı tür.", t_opt=14,
      t_tol=12, home="europe", noct=0.6, cam=0.7, taxonomy="Lagomorpha · Leporidae"),
    S(key="great_tit", name="Büyük baştankara", sci="Parus major", cls="bird", group="omnivore", mass=0.02,
      lifespan=3, maturity=1, fecundity=8, habitats=["deciduous_forest", "coniferous_forest"],
      eats={"insect": 0.7, "seed": 0.3}, diet="Tırtıl, tohum", role="Tırtıl salgınlarını sınırlar.", t_opt=10,
      t_tol=12, home="europe", noct=0.0, cam=0.4, taxonomy="Passeriformes · Paridae"),
    S(key="red_fox", name="Kızıl tilki", sci="Vulpes vulpes", cls="mammal", group="carnivore", mass=6, lifespan=5,
      maturity=1, fecundity=4, habitats=["deciduous_forest", "meadow", "grassland", "shrubland", "coniferous_forest"],
      eats={"mammal": 0.6, "bird": 0.15, "invert": 0.1, "fruit": 0.1, "carrion": 0.05}, diet="Fare, tavşan, kuş, meyve",
      max_prey=1.0, role="Esnek yırtıcı; Avustralya'da yerli küçük memelilerin yok olmasında başrol oynadı.",
      t_opt=10, t_tol=18, home="europe", noct=0.8, cam=0.6, taxonomy="Carnivora · Canidae"),
    S(key="tawny_owl", name="Alaca baykuş", sci="Strix aluco", cls="bird", group="carnivore", mass=0.5, lifespan=5,
      maturity=1, fecundity=2.5, habitats=["deciduous_forest", "coniferous_forest"], eats={"mammal": 0.8, "bird": 0.2},
      diet="Fare, küçük kuş", max_prey=1.0, role="Gece kemirgen avcısı.", t_opt=9, t_tol=14, home="europe",
      noct=1.0, cam=0.9, taxonomy="Strigiformes · Strigidae"),
    S(key="lynx", name="Avrasya vaşağı", sci="Lynx lynx", cls="mammal", group="apex", mass=20, lifespan=15,
      maturity=2.5, fecundity=1.2, habitats=["deciduous_forest", "coniferous_forest"], eats={"mammal": 1.0},
      diet="Karaca, tavşan", max_prey=1.5, role="Orman tepe yırtıcısı; karaca yoğunluğunu düzenler.", t_opt=5,
      t_tol=15, home="europe", noct=0.8, cam=0.9, taxonomy="Carnivora · Felidae"),
)

# ================================================================ ASYA TROPİKAL ORMANLARI
_add(
    S(key="as_foliage", name="Dipterokarp ormanı yaprak örtüsü", sci="Dipterocarpaceae", cls="plant",
      group="producer", mass=0, lifespan=200, maturity=30, fecundity=0, habitats=["canopy", "understory", "peat_swamp"],
      eats={}, tags=["browse"], diet="Fotosentez", role="Dünyanın en uzun tropikal ağaçlarından oluşan kanopi.",
      t_opt=27, t_tol=5, home="asia_tropical", pb=1.2, taxonomy="Plantae · Dipterocarpaceae"),
    S(key="as_fruit", name="Meyve ve tohumlar (incir, durian)", sci="Ficus spp., Durio spp.", cls="plant",
      group="producer", mass=0, lifespan=100, maturity=10, fecundity=0, habitats=["canopy", "understory", "forest_floor"],
      eats={}, tags=["fruit", "seed"], diet="Fotosentez",
      role="Dipterokarpların 'toplu meyve verme' yılları tüm besin ağını etkiler.", t_opt=27, t_tol=5,
      home="asia_tropical", pb=3.0, taxonomy="Plantae"),
    S(key="as_termite", name="Termitler", sci="Macrotermitinae", cls="insect", group="decomposer", mass=1e-5,
      lifespan=1, maturity=0.2, fecundity=0, habitats=["forest_floor", "peat_swamp"], eats={"detritus": 1.0},
      diet="Ölü odun", role="Ayrışma ve besin döngüsü.", t_opt=27, t_tol=6, home="asia_tropical",
      taxonomy="Blattodea · Termitidae"),
    S(key="as_insects", name="Orman böcekleri", sci="Insecta (topluluk)", cls="insect", group="herbivore", mass=1e-3,
      lifespan=0.5, maturity=0.2, fecundity=0, habitats=["canopy", "understory", "forest_floor"],
      eats={"browse": 0.7, "fruit": 0.3}, diet="Yaprak, meyve", role="Kuş ve ayıların besini.", t_opt=27,
      t_tol=6, home="asia_tropical", taxonomy="Insecta"),
    S(key="orangutan", name="Borneo orangutanı", sci="Pongo pygmaeus", cls="mammal", group="herbivore", mass=60,
      lifespan=45, maturity=15, fecundity=0.13, habitats=["canopy", "peat_swamp"],
      eats={"fruit": 0.7, "browse": 0.2, "insect": 0.1}, diet="Meyve, yaprak, kabuk, böcek", iucn="CR",
      role="Büyük tohumların dağıtıcısı; en yavaş üreyen memelilerden.", t_opt=27, t_tol=5, home="asia_tropical",
      noct=0.0, cam=0.3, taxonomy="Primates · Hominidae", requirements="Geniş, kesintisiz orman"),
    S(key="proboscis", name="Hortum burunlu maymun", sci="Nasalis larvatus", cls="mammal", group="herbivore",
      mass=15, lifespan=20, maturity=4, fecundity=0.5, habitats=["canopy", "peat_swamp"],
      eats={"browse": 0.8, "fruit": 0.2}, diet="Genç yaprak", iucn="EN", role="Nehir kenarı ormanlarının yaprak yiyicisi.",
      t_opt=27, t_tol=5, home="asia_tropical", noct=0.0, cam=0.3, taxonomy="Primates · Cercopithecidae"),
    S(key="bearded_pig", name="Sakallı domuz", sci="Sus barbatus", cls="mammal", group="omnivore", mass=80,
      lifespan=15, maturity=1.5, fecundity=3, habitats=["forest_floor", "peat_swamp"],
      eats={"fruit": 0.7, "browse": 0.1, "insect": 0.2}, diet="Düşen meyve, kök, böcek", iucn="VU",
      role="Toplu meyve yıllarında uzun göçler yapar.", t_opt=27, t_tol=6, home="asia_tropical", noct=0.5,
      taxonomy="Artiodactyla · Suidae"),
    S(key="muntjac", name="Muntjak", sci="Muntiacus muntjak", cls="mammal", group="herbivore", mass=20, lifespan=15,
      maturity=1, fecundity=1.2, habitats=["forest_floor", "understory"], eats={"browse": 0.6, "fruit": 0.4},
      diet="Filiz, meyve", role="Küçük geyik; kaplan ve bulutlu leoparın avı.", t_opt=27, t_tol=6,
      home="asia_tropical", noct=0.5, cam=0.7, taxonomy="Artiodactyla · Cervidae"),
    S(key="asian_elephant", name="Borneo cüce fili", sci="Elephas maximus borneensis", cls="mammal",
      group="herbivore", mass=3000, lifespan=60, maturity=12, fecundity=0.2, habitats=["forest_floor", "understory"],
      eats={"browse": 0.6, "fruit": 0.2, "grass": 0.2}, diet="Ot, yaprak, meyve", iucn="EN",
      role="Orman içinde açıklıklar yaratan mühendis tür.", t_opt=27, t_tol=6, home="asia_tropical",
      taxonomy="Proboscidea · Elephantidae"),
    S(key="hornbill", name="Gergedan boynuzgagası", sci="Buceros rhinoceros", cls="bird", group="omnivore", mass=2.5,
      lifespan=35, maturity=5, fecundity=1, habitats=["canopy"], eats={"fruit": 0.8, "insect": 0.2},
      diet="İncir, böcek", iucn="VU", role="Ormanın uzun mesafeli tohum taşıyıcısı.", t_opt=27, t_tol=5,
      home="asia_tropical", noct=0.0, cam=0.2, taxonomy="Bucerotiformes · Bucerotidae"),
    S(key="sun_bear", name="Malaya ayısı", sci="Helarctos malayanus", cls="mammal", group="omnivore", mass=50,
      lifespan=25, maturity=3, fecundity=0.6, habitats=["forest_floor", "canopy"],
      eats={"insect": 0.5, "fruit": 0.5}, diet="Termit, bal, meyve", iucn="VU",
      role="Termit yuvalarını açarak böcek popülasyonlarını düzenler.", t_opt=27, t_tol=6, home="asia_tropical",
      noct=0.6, taxonomy="Carnivora · Ursidae"),
    S(key="python", name="Kafes desenli piton", sci="Malayopython reticulatus", cls="reptile", group="carnivore",
      mass=30, lifespan=20, maturity=3, fecundity=10, habitats=["forest_floor", "peat_swamp", "understory"],
      eats={"mammal": 0.9, "bird": 0.1}, diet="Memeliler, kuşlar", max_prey=1.5,
      role="Pusu avcısı büyük yılan.", t_opt=28, t_tol=5, home="asia_tropical", noct=0.8, cam=0.9,
      taxonomy="Squamata · Pythonidae"),
    S(key="clouded_leopard", name="Sunda bulutlu leoparı", sci="Neofelis diardi", cls="mammal", group="carnivore",
      mass=18, lifespan=12, maturity=2, fecundity=1.2, habitats=["canopy", "understory", "forest_floor"],
      eats={"mammal": 0.9, "bird": 0.1}, diet="Maymun, muntjak, domuz yavrusu", iucn="VU", max_prey=1.5,
      role="Ağaçta ve yerde avlanan orta boy kedi.", t_opt=27, t_tol=6, home="asia_tropical", noct=0.8, cam=0.9,
      taxonomy="Carnivora · Felidae"),
    S(key="tiger", name="Sumatra kaplanı", sci="Panthera tigris sondaica", cls="mammal", group="apex", mass=120,
      lifespan=15, maturity=3.5, fecundity=0.8, habitats=["forest_floor", "peat_swamp", "understory"],
      eats={"mammal": 1.0}, diet="Domuz, muntjak, sambar", iucn="CR", max_prey=4.0,
      role="Tepe yırtıcı; büyük otçul ve domuz sayılarını düzenler.", t_opt=26, t_tol=10, home="asia_tropical",
      noct=0.8, cam=0.8, taxonomy="Carnivora · Felidae"),
)

# ================================================================ K. AMERİKA ÇAYIRLARI
_add(
    S(key="prairie_grass", name="Çayır otları", sci="Bouteloua gracilis, Andropogon gerardii", cls="plant",
      group="producer", mass=0, lifespan=10, maturity=1, fecundity=0, habitats=["grassland"], eats={}, tags=["grass"],
      diet="Fotosentez", role="Derin kökleriyle toprak oluşturan baskın bitki örtüsü.", t_opt=8, t_tol=14,
      home="na_grassland", pb=2.0, taxonomy="Plantae · Poaceae"),
    S(key="willow_aspen", name="Söğüt ve titrek kavak", sci="Salix spp., Populus tremuloides", cls="plant",
      group="producer", mass=0, lifespan=80, maturity=8, fecundity=0, habitats=["riparian", "woodland"], eats={},
      tags=["browse"], diet="Fotosentez",
      role="Dere kenarlarını sabitler; geyik baskısı arttığında ilk zarar gören bitki.", t_opt=7, t_tol=14,
      home="na_grassland", pb=0.8, taxonomy="Plantae · Salicaceae"),
    S(key="forbs", name="Yabani çiçekler ve tohumlar", sci="Asteraceae, Fabaceae", cls="plant", group="producer",
      mass=0, lifespan=2, maturity=0.5, fecundity=0, habitats=["grassland"], eats={}, tags=["seed", "fruit"],
      diet="Fotosentez", role="Tozlayıcılar ve tohum yiyiciler için kaynak.", t_opt=8, t_tol=14,
      home="na_grassland", pb=2.0, taxonomy="Plantae"),
    S(key="na_dung_beetle", name="Çayır gübre böcekleri", sci="Onthophagus, Phanaeus spp.", cls="insect",
      group="decomposer", mass=1e-3, lifespan=1, maturity=0.3, fecundity=0, habitats=["grassland", "riparian"],
      eats={"detritus": 1.0}, diet="Gübre", role="Bizon gübresini toprağa karıştırır.", t_opt=10, t_tol=14,
      home="na_grassland", taxonomy="Coleoptera · Scarabaeidae"),
    S(key="na_grasshopper", name="Çekirgeler", sci="Melanoplus spp.", cls="insect", group="herbivore", mass=1e-3,
      lifespan=0.5, maturity=0.2, fecundity=0, habitats=["grassland"], eats={"grass": 0.8, "seed": 0.2},
      diet="Ot", role="Çayırın en kalabalık otçulu; kuşların besini.", t_opt=12, t_tol=12, home="na_grassland",
      taxonomy="Orthoptera · Acrididae"),
    S(key="bison", name="Amerikan bizonu", sci="Bison bison", cls="mammal", group="herbivore", mass=600, lifespan=20,
      maturity=3, fecundity=0.7, habitats=["grassland", "riparian"], eats={"grass": 1.0}, diet="Ot", iucn="NT",
      role="Otlama ve yuvarlanma çukurlarıyla çayırda yaşam alanı çeşitliliği yaratır.", t_opt=5, t_tol=18,
      home="na_grassland", cam=0.2, taxonomy="Artiodactyla · Bovidae"),
    S(key="elk", name="Wapiti (Kuzey Amerika geyiği)", sci="Cervus canadensis", cls="mammal", group="herbivore",
      mass=300, lifespan=15, maturity=2, fecundity=0.8, habitats=["grassland", "riparian", "woodland"],
      eats={"grass": 0.6, "browse": 0.4}, diet="Ot, söğüt, kavak filizi",
      role="Kurtlar yokken dere kenarı söğütlerini aşırı tüketir.", t_opt=5, t_tol=16, home="na_grassland",
      cam=0.5, taxonomy="Artiodactyla · Cervidae"),
    S(key="pronghorn", name="Çatal boynuzlu antilop", sci="Antilocapra americana", cls="mammal", group="herbivore",
      mass=50, lifespan=10, maturity=1.5, fecundity=1.8, habitats=["grassland"], eats={"seed": 0.5, "browse": 0.3,
      "grass": 0.2}, diet="Yabani çiçek, çalı, ot", role="Kuzey Amerika'nın en hızlı kara memelisi.", t_opt=8,
      t_tol=16, home="na_grassland", cam=0.6, taxonomy="Artiodactyla · Antilocapridae"),
    S(key="prairie_dog", name="Kara kuyruklu çayır köpeği", sci="Cynomys ludovicianus", cls="mammal",
      group="herbivore", mass=1, lifespan=4, maturity=1, fecundity=3, habitats=["grassland"], eats={"grass": 0.8,
      "seed": 0.2}, diet="Ot, tohum", role="Anahtar tür: yuvaları başka türlere barınak, kendisi pek çok yırtıcıya av.",
      t_opt=10, t_tol=15, home="na_grassland", noct=0.0, cam=0.6, taxonomy="Rodentia · Sciuridae"),
    S(key="beaver", name="Kanada kunduzu", sci="Castor canadensis", cls="mammal", group="herbivore", mass=20,
      lifespan=12, maturity=2, fecundity=3, habitats=["riparian"], eats={"browse": 1.0}, diet="Söğüt, kavak kabuğu",
      role="Ekosistem mühendisi: barajlarıyla sulak alan oluşturur.", t_opt=5, t_tol=16, home="na_grassland",
      noct=0.8, taxonomy="Rodentia · Castoridae"),
    S(key="meadowlark", name="Batı çayır kuşu", sci="Sturnella neglecta", cls="bird", group="omnivore", mass=0.1,
      lifespan=6, maturity=1, fecundity=8, habitats=["grassland"], eats={"insect": 0.7, "seed": 0.3},
      diet="Çekirge, tohum", role="Böcek popülasyonlarını sınırlar.", t_opt=10, t_tol=15, home="na_grassland",
      cam=0.6, taxonomy="Passeriformes · Icteridae"),
    S(key="coyote", name="Kır kurdu (çakal)", sci="Canis latrans", cls="mammal", group="carnivore", mass=13,
      lifespan=10, maturity=1, fecundity=5, habitats=["grassland", "riparian", "woodland"],
      eats={"mammal": 0.7, "bird": 0.1, "insect": 0.1, "carrion": 0.1}, diet="Kemirgen, tavşan, leş",
      max_prey=3.0, role="Orta düzey yırtıcı; kurtlar yokken sayısı artar (mezo-yırtıcı serbestleşmesi).",
      t_opt=10, t_tol=18, home="na_grassland", noct=0.6, cam=0.6, taxonomy="Carnivora · Canidae"),
    S(key="golden_eagle", name="Kaya kartalı", sci="Aquila chrysaetos", cls="bird", group="carnivore", mass=5,
      lifespan=25, maturity=4, fecundity=0.8, habitats=["grassland", "rocky"], eats={"mammal": 0.9, "carrion": 0.1},
      diet="Çayır köpeği, tavşan", max_prey=1.5, role="Açık alan yırtıcı kuşu.", t_opt=8, t_tol=18,
      home="na_grassland", noct=0.0, taxonomy="Accipitriformes · Accipitridae"),
    S(key="grizzly", name="Boz ayı (grizzly)", sci="Ursus arctos horribilis", cls="mammal", group="omnivore",
      mass=200, lifespan=25, maturity=5, fecundity=0.6, habitats=["grassland", "riparian", "woodland"],
      eats={"fruit": 0.3, "grass": 0.2, "mammal": 0.3, "insect": 0.1, "carrion": 0.1},
      diet="Kök, meyve, geyik yavrusu, leş", max_prey=1.5, role="Geniş beslenme yelpazesiyle hepçil üst tüketici.",
      t_opt=5, t_tol=18, home="na_grassland", noct=0.4, taxonomy="Carnivora · Ursidae"),
)

# ---- dış bölgelerden eklenebilecek ek türler (hiçbir bölgenin başlangıç listesinde yok)
_add(
    S(key="feral_cat", name="Yaban kedisi (evcil kökenli)", sci="Felis catus", cls="mammal", group="carnivore",
      mass=4, lifespan=8, maturity=1, fecundity=8, habitats=["grassland", "shrubland", "rocky", "woodland",
      "deciduous_forest", "meadow", "forest_floor"], eats={"mammal": 0.6, "bird": 0.25, "reptile": 0.15},
      diet="Küçük memeli, kuş, sürüngen", max_prey=0.5,
      role="Dünyanın en zararlı istilacı yırtıcılarından; adalarda ve Avustralya'da yok oluşlara neden oldu.",
      t_opt=18, t_tol=18, home="*", noct=0.8, cam=0.7, taxonomy="Carnivora · Felidae"),
    S(key="burmese_python", name="Birmanya pitonu", sci="Python bivittatus", cls="reptile", group="carnivore",
      mass=40, lifespan=20, maturity=3, fecundity=40, habitats=["floodplain", "wetland", "forest_floor",
      "grassland", "river"], eats={"mammal": 0.8, "bird": 0.2}, diet="Memeliler, kuşlar", iucn="VU", max_prey=1.5,
      role="Florida Everglades'te istilacı; orta boy memelileri %90'a varan oranda azalttığı rapor edildi.",
      t_opt=27, t_tol=6, home="asia_tropical", noct=0.7, cam=0.9, taxonomy="Squamata · Pythonidae"),
)


# ---------------------------------------------------------------- bölgeler
REGIONS: dict[str, Region] = {}


def _region(**kw) -> None:
    r = Region(**kw)
    REGIONS[r.key] = r


_region(
    key="amazon", name="Amazon Yağmur Ormanı", lat=-3.5, lon=-62, climate="Tropikal yağmur ormanı (Köppen Af)",
    temp=27, precip=2300, veg_density=0.95, water=0.9,
    soil="Besince fakir, asidik oksisoller; besinler toprakta değil canlılarda depolanır",
    habitats=("canopy", "understory", "forest_floor", "river", "floodplain"),
    description="Dünyanın en büyük tropikal ormanı; bilinen türlerin yaklaşık onda birine ev sahipliği yapar.",
    densities={"amz_foliage": 600_000, "amz_fruit": 30_000, "amz_aquatic": 25_000, "soil_microbes": 20_000,
               "amz_termite": 2_500, "leafcutter_ant": 2_000, "howler": 60, "sloth": 30, "capybara": 100,
               "tapir": 110, "peccary": 175, "toucan": 6, "cane_toad": 10, "characin": 1_500, "piranha": 150,
               "giant_otter": 1.5, "caiman": 40, "anaconda": 10, "harpy": 0.1, "jaguar": 4.0},
    variability=0.05, color=(46, 160, 90),
    outline=[(-79, 2), (-72, 4), (-60, 5), (-52, 3), (-48, -2), (-50, -9), (-60, -13), (-70, -12), (-76, -6)],
)
_region(
    key="savanna", name="Afrika Savanı (Serengeti)", lat=-2.5, lon=35, climate="Tropikal savan (Köppen Aw)",
    temp=23, precip=750, veg_density=0.45, water=0.35,
    soil="Volkanik kökenli, besince zengin ama sığ topraklar; belirgin kurak mevsim",
    habitats=("grassland", "woodland", "riverine", "waterhole"),
    description="Dünyanın en büyük kara memelisi göçüne sahne olan otlak ekosistemi.",
    densities={"sav_grass": 300_000, "acacia": 80_000, "soil_microbes": 15_000, "sav_termite": 2_000,
               "dung_beetle": 500, "wildebeest": 8_000, "zebra": 2_500, "gazelle": 300, "giraffe": 500,
               "elephant": 1_200, "lion": 30, "hyena": 30, "cheetah": 0.5, "vulture": 0.5},
    variability=0.15, color=(214, 170, 70),
    outline=[(29, 0), (37, 0), (39.5, -5), (37, -9), (31, -8), (29, -4)],
)
_region(
    key="arctic", name="Arktik Tundra", lat=68, lon=-105, climate="Tundra (Köppen ET)",
    temp=-11, precip=250, veg_density=0.2, water=0.5,
    soil="Permafrost üzerinde ince, soğuk ve besince fakir aktif katman",
    habitats=("tundra", "wetland", "rocky", "coast"),
    description="Kısa bir yaz büyüme dönemi olan, ağaçsız soğuk ova; besin ağı birkaç anahtar türe bağlıdır.",
    densities={"lichen": 50_000, "sedge": 40_000, "dwarf_willow": 30_000, "soil_microbes": 5_000,
               "tundra_invert": 400, "lemming": 3.5, "arctic_hare": 4, "caribou": 180, "muskox": 30,
               "ptarmigan": 2.5, "arctic_fox": 0.4, "snowy_owl": 0.05, "wolf": 0.3},
    variability=0.15, color=(170, 200, 220),
    outline=[(-140, 66), (-80, 66), (-80, 75), (-120, 76), (-140, 70)],
)
_region(
    key="antarctic", name="Antarktika (Güney Okyanusu)", lat=-65, lon=-62, realm="marine",
    climate="Kutup denizi; yazın 24 saat gün ışığı", temp=-1.5, precip=400, veg_density=0.05, water=1.0,
    soil="Deniz ortamı (toprak yok); yazın yüksek besin tuzu ve buz örtüsü",
    habitats=("open_ocean", "sea_ice", "coast"),
    description="Kril odaklı bir besin ağı: neredeyse tüm büyük hayvanlar doğrudan ya da dolaylı krile bağlıdır.",
    densities={"ant_phyto": 20_000, "ice_algae": 4_000, "marine_bacteria": 2_000, "copepod": 8_000,
               "krill": 30_000, "silverfish": 3_000, "adelie": 90, "emperor": 30, "crabeater": 200,
               "weddell": 45, "leopard_seal": 12, "minke": 350, "orca": 2.25},
    variability=0.12, color=(120, 180, 255),
    outline=[(-75, -61), (-50, -61), (-50, -70), (-75, -70)],
)
_region(
    key="australia", name="Avustralya Outback", lat=-24, lon=134, climate="Sıcak çöl ve yarı kurak (Köppen BWh/BSh)",
    temp=22, precip=250, veg_density=0.2, water=0.15,
    soil="Çok yaşlı, aşınmış, fosforca fakir kırmızı topraklar",
    habitats=("grassland", "shrubland", "rocky", "waterhole"),
    description="Düzensiz yağışa uyumlu, keselilerin baskın olduğu kurak iç bölge.",
    densities={"spinifex": 100_000, "mulga": 40_000, "ephemeral": 5_000, "soil_microbes": 4_000,
               "aus_termite": 3_000, "grasshopper_au": 800, "red_kangaroo": 300, "hopping_mouse": 0.9,
               "emu": 10, "bilby": 0.15, "bearded_dragon": 4, "quoll": 0.2, "goanna": 3, "wedge_eagle": 0.08,
               "dingo": 1.5},
    variability=0.30, color=(214, 110, 60),
    outline=[(118, -22), (125, -20), (135, -20), (141, -23), (142, -29), (136, -32), (125, -30), (118, -27)],
)
_region(
    key="coral", name="Tropikal Mercan Resifi (Büyük Set Resifi)", lat=-18, lon=147.5, realm="marine",
    climate="Tropikal deniz; su sıcaklığı 23–29 °C", temp=26.5, precip=1500, veg_density=0.4, water=1.0,
    soil="Kalsiyum karbonat resif yapısı; berrak, besince fakir su",
    habitats=("reef", "lagoon", "open_water", "seagrass"),
    description="Okyanus tabanının %1'inden azını kaplamasına rağmen deniz türlerinin yaklaşık dörtte birini barındırır.",
    densities={"reef_phyto": 5_000, "coral": 300_000, "turf_algae": 50_000, "seagrass": 40_000,
               "marine_bacteria": 1_500, "reef_zoopl": 2_000, "urchin": 3_000, "cots": 100, "parrotfish": 2_000,
               "surgeonfish": 3_000, "damselfish": 2_000, "green_turtle": 200, "octopus": 100, "grouper": 500,
               "reef_shark": 100},
    variability=0.08, color=(255, 120, 150),
    outline=[(142, -10), (146, -13), (153, -22), (151, -24.5), (145.5, -18), (142.5, -12)],
)
_region(
    key="europe", name="Avrupa Ilıman Ormanları", lat=50, lon=15, climate="Ilıman okyanusal/karasal (Köppen Cfb/Dfb)",
    temp=9, precip=750, veg_density=0.8, water=0.7,
    soil="Humusça zengin kahverengi orman toprakları",
    habitats=("deciduous_forest", "coniferous_forest", "meadow", "stream"),
    description="Yaprak döken ve karışık ormanlar; büyük yırtıcıların (kurt, vaşak) geri döndüğü bir bölge.",
    densities={"eu_foliage": 300_000, "acorn": 20_000, "eu_meadow": 150_000, "soil_microbes": 30_000,
               "earthworm": 40_000, "eu_insects": 2_000, "red_deer": 600, "roe_deer": 250, "wild_boar": 240,
               "red_squirrel": 15, "wood_mouse": 40, "rabbit": 7.5, "great_tit": 4, "red_fox": 6,
               "tawny_owl": 0.25, "lynx": 0.6, "wolf": 1.2},
    variability=0.07, color=(110, 200, 120),
    outline=[(-2, 43), (25, 43), (30, 55), (10, 56), (-2, 50)],
)
_region(
    key="asia_tropical", name="Asya Tropikal Ormanları (Borneo–Sumatra)", lat=0.5, lon=110,
    climate="Ekvatoral yağmur ormanı (Köppen Af)", temp=27, precip=3000, veg_density=0.95, water=0.9,
    soil="Yoğun yağışla yıkanmış ultisoller ve karbonca zengin turbalıklar",
    habitats=("canopy", "understory", "forest_floor", "river", "peat_swamp"),
    description="Dipterokarp ormanları; orangutan ve kaplan gibi tehlike altındaki türlerin son kaleleri.",
    densities={"as_foliage": 600_000, "as_fruit": 30_000, "soil_microbes": 20_000, "as_termite": 2_500,
               "as_insects": 2_000, "orangutan": 60, "proboscis": 75, "bearded_pig": 240, "muntjac": 60,
               "asian_elephant": 300, "hornbill": 5, "sun_bear": 10, "python": 6, "clouded_leopard": 0.36,
               "tiger": 1.5},
    variability=0.06, color=(60, 190, 150),
    outline=[(95, 6), (119, 6), (119, -4), (105, -7), (95, 2)],
)
_region(
    key="na_grassland", name="Kuzey Amerika Çayırları", lat=44, lon=-104, climate="Yarı kurak karasal (Köppen BSk/Dfa)",
    temp=7, precip=450, veg_density=0.5, water=0.4,
    soil="Organik maddece çok zengin derin mollisoller (dünyanın en verimli toprakları)",
    habitats=("grassland", "riparian", "woodland", "rocky"),
    description="Bizon sürülerinin şekillendirdiği 'Büyük Ovalar'; Yellowstone kurtlarının hikâyesiyle bilinir.",
    densities={"prairie_grass": 250_000, "willow_aspen": 60_000, "forbs": 15_000, "soil_microbes": 20_000,
               "na_dung_beetle": 400, "na_grasshopper": 1_000, "bison": 1_200, "elk": 2_000, "pronghorn": 150,
               "prairie_dog": 60, "beaver": 60, "meadowlark": 5, "coyote": 4, "golden_eagle": 0.05,
               "grizzly": 2, "wolf": 3.0},
    variability=0.15, color=(200, 210, 110),
    outline=[(-114, 49), (-96, 49), (-97, 33), (-105, 32), (-113, 41)],
)


def species_for_region(region_key: str) -> list[Species]:
    return [SPECIES[k] for k in REGIONS[region_key].densities]


def all_animals() -> list[Species]:
    return [s for s in SPECIES.values() if s.is_animal and not s.is_decomposer]


def is_native(sp: Species, region: Region) -> bool:
    """Tür bu bölgenin yerlisi mi? (bölgenin başlangıç tür listesinde ya da anavatanı burası)"""
    return sp.key in region.densities or sp.home in (region.key, "*")


def compatibility(sp: Species, region: Region) -> tuple[bool, list[str]]:
    """Bir türün bölgeye eklenip eklenemeyeceğini ve uyarıları döndürür."""
    warnings: list[str] = []
    if sp.realm != region.realm:
        where = "denizel" if sp.realm == "marine" else "karasal"
        return False, [f"{sp.name} {where} bir türdür; bu ortamda yaşayamaz."]
    shared = set(sp.habitats) & set(region.habitats)
    if not shared:
        warnings.append("Uygun yaşam alanı yok: tür bu bölgede tutunmakta çok zorlanacak.")
    dt = abs(region.temp - sp.t_opt)
    if dt > sp.t_tol * 2:
        warnings.append(f"İklim çok farklı: bölge {region.temp:.0f} °C, türün ideali {sp.t_opt:.0f} °C. "
                        "Ağır sıcaklık stresi beklenir.")
    elif dt > sp.t_tol:
        warnings.append("İklim türün tercih ettiğinden farklı; kısmi sıcaklık stresi olabilir.")
    if not is_native(sp, region):
        warnings.append("Yabancı (yerli olmayan) tür: yerli türler bu türle birlikte evrimleşmedi; "
                        "avlar savunmasız, avcılar tanımıyor olabilir.")
    if sp.toxic and not is_native(sp, region):
        warnings.append("Zehirli tür: onu yemeye çalışan yerli avcılar zehirlenebilir.")
    return True, warnings
