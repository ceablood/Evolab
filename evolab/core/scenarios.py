"""ScenarioManager — önceden tanımlı deneyler ve ölçülebilir sonuçlar."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from .timeline import SimulationSession


@dataclass
class Metric:
    label: str
    fn: Callable           # fn(engine) -> float
    unit: str = ""
    fmt: str = "{:,.0f}"


def _pop(key):
    def f(e):
        i = e.index(key)
        return float(e.individuals()[i]) if i is not None else 0.0
    return f


def _bio(key):
    def f(e):
        i = e.index(key)
        return float(e.B[i]) if i is not None else 0.0
    return f


def _idx(name):
    return lambda e: float(e.indices()[name])


def _extinct(e):
    return float(sum(1 for f, p in zip(e.extinct_flag, e.pop.present) if f and p))


@dataclass
class Scenario:
    key: str
    number: int
    title: str
    region: str
    summary: str
    hypothesis: str
    steps: list[str]
    actions: list[tuple]                 # (yıl, fonksiyon(session), açıklama)
    duration: int
    metrics: list[Metric]
    explanation: str
    real_world: str
    pre: Callable | None = None
    focus: list[str] = field(default_factory=list)


def _remove(key):
    return lambda s: s.remove_species(key)


def _add(key, n):
    return lambda s: s.add_species(key, n)


def _reduce(key, f):
    return lambda s: s.reduce_species(key, f)


SCENARIOS = [
    Scenario(
        key="s1", number=1, title="Tepe yırtıcıyı çıkar", region="na_grassland",
        summary="Kuzey Amerika çayırlarından gri kurtları çıkar ve 60 yıl izle.",
        hypothesis="Kurtlar olmadan geyik (wapiti) sayısı artar; geyiklerin yediği dere kenarı söğütleri azalır "
                   "(trofik çağlayan). Çakal gibi orta boy yırtıcılar da serbestleşebilir.",
        steps=["Bölge yüklenir, 5 yıl normal çalışır", "5. yılda kurtlar çıkarılır", "60. yıla kadar izlenir"],
        actions=[(5, _remove("wolf"), "Gri kurt çıkarıldı")], duration=60,
        metrics=[Metric("Wapiti (birey)", _pop("elk")), Metric("Söğüt/kavak biyokütlesi", _bio("willow_aspen"), "kg/km²"),
                 Metric("Kunduz (birey)", _pop("beaver")), Metric("Çakal (birey)", _pop("coyote")),
                 Metric("Shannon indeksi", _idx("shannon"), "", "{:.3f}")],
        explanation="Kurtlar wapiti ölümlerinin önemli bir kısmından sorumludur. Avlanma baskısı kalkınca geyik "
                    "nüfusu yükselir ve daha çok söğüt filizi tüketir; söğüde bağlı kunduzlar da etkilenir.",
        real_world="Yellowstone'da kurtlar 1920'lerde yok edildi, 1995'te geri getirildi. Söğütlerin toparlanmasında "
                   "kurtların payı bilim insanları arasında hâlâ tartışılmaktadır (iklim, kunduz ve insan etkisi de rol oynar).",
        focus=["elk", "willow_aspen", "beaver", "coyote"]),
    Scenario(
        key="s2", number=2, title="Rakip bir tür ekle", region="australia",
        summary="Avustralya Outback'ine 50 000 Avrupa yabani tavşanı bırak.",
        hypothesis="Tavşanlar ot için kızıl kangurularla rekabet eder; bitki örtüsü azalır, kartal ve dingo gibi "
                   "yırtıcılar yeni bir av kaynağı bulur.",
        steps=["5. yılda 50 000 tavşan eklenir", "60 yıl izlenir"],
        actions=[(5, _add("rabbit", 50_000), "Avrupa yabani tavşanı eklendi")], duration=60,
        metrics=[Metric("Tavşan (birey)", _pop("rabbit")), Metric("Kızıl kanguru (birey)", _pop("red_kangaroo")),
                 Metric("Spinifex biyokütlesi", _bio("spinifex"), "kg/km²"),
                 Metric("Kama kuyruklu kartal (birey)", _pop("wedge_eagle")), Metric("Dingo (birey)", _pop("dingo"))],
        explanation="Aynı kaynağı kullanan iki tür rekabet eder (rekabetçi dışlama ilkesi). Hızlı üreyen tavşan, "
                    "bitkileri kangurudan daha hızlı tüketebilir.",
        real_world="1859'da Avustralya'ya bırakılan 24 tavşan birkaç on yılda yüz milyonları aştı; bitki örtüsünü ve "
                   "yerli otçulları ciddi biçimde etkiledi. Miksomatoz virüsü ile kontrol edilmeye çalışıldı.",
        focus=["rabbit", "red_kangaroo", "spinifex", "wedge_eagle"]),
    Scenario(
        key="s3", number=3, title="Önemli bir otçulu azalt", region="savanna",
        summary="Serengeti'de gnu (ak sakallı antilop) nüfusunu %70 azalt.",
        hypothesis="Ot birikir; gnuya bağımlı aslan ve sırtlanlar azalır ya da başka avlara (zebra) yönelir. "
                   "Gnular hızlı ürediği için etkiler geçici olabilir.",
        steps=["5. yılda gnu nüfusu %70 azaltılır", "20. yıla kadar izlenir (toparlanma dönemi)"],
        actions=[(5, _reduce("wildebeest", 0.7), "Gnu nüfusu %70 azaltıldı")], duration=20,
        metrics=[Metric("Gnu (birey)", _pop("wildebeest")), Metric("Savan otu biyokütlesi", _bio("sav_grass"), "kg/km²"),
                 Metric("Aslan (birey)", _pop("lion")), Metric("Sırtlan (birey)", _pop("hyena")),
                 Metric("Zebra (birey)", _pop("zebra"))],
        explanation="Bir anahtar otçul azaldığında enerji akışı değişir: bitkiler artar, onu avlayan yırtıcılar azalır, "
                    "yırtıcıların diğer avları üzerindeki baskı da değişebilir.",
        real_world="1890'larda sığır vebası (rinderpest) Serengeti'de gnuların büyük kısmını öldürdü. Ot birikti, "
                   "yangınlar arttı; aşılama sonrası gnular toparlanınca yangınlar ve ağaç örtüsü de değişti.",
        focus=["wildebeest", "sav_grass", "lion", "hyena", "zebra"]),
    Scenario(
        key="s4", number=4, title="Doğal avcısı olmayan bir tür ekle", region="australia",
        summary="Avustralya'ya zehirli şeker kamışı kurbağası (Rhinella marina) bırak.",
        hypothesis="Kurbağa hızla çoğalır; onu yemeye çalışan yerli avcılar (kuollu, goanna) zehirlenip azalır.",
        steps=["5. yılda 100 000 kurbağa eklenir", "40 yıl izlenir"],
        actions=[(5, _add("cane_toad", 100_000), "Şeker kamışı kurbağası eklendi")], duration=40,
        metrics=[Metric("Şeker kamışı kurbağası (birey)", _pop("cane_toad")), Metric("Kuzey kuollu (birey)", _pop("quoll")),
                 Metric("Kum varanı (birey)", _pop("goanna")), Metric("Böcek biyokütlesi", _bio("grasshopper_au"), "kg/km²"),
                 Metric("Yerel olarak yok olan tür", _extinct, "tür", "{:.0f}")],
        explanation="Kurbağanın anavatanındaki avcılar zehre karşı evrimleşmişken Avustralya'daki avcılar bu zehri "
                    "tanımaz. Model, 'saf' avcıların zehirli avı yedikçe ek ölüm yaşadığını varsayar.",
        real_world="1935'te Queensland'e bırakılan kurbağalar bugün 1,2 milyon km²'den fazla alana yayıldı; kuzey "
                   "kuollu ve bazı varan popülasyonlarında %90'a varan düşüşler gözlendi.",
        focus=["cane_toad", "quoll", "goanna", "grasshopper_au"]),
    Scenario(
        key="s5", number=5, title="Küresel ısınmanın etkisi", region="coral",
        summary="Büyük Set Resifi'nde deniz suyu sıcaklığını 30 yılda +2,5 °C artır.",
        hypothesis="Isıl sınırına yakın yaşayan mercanlar ağartma stresine girer; mercana bağlı türler azalır, "
                   "algler yayılır. Mercanların ısı toleransı kuşaklar boyunca kısmen evrimleşebilir.",
        steps=["5. yıldan itibaren her yıl +0,08 °C (en çok +2,5 °C)", "70 yıl izlenir"],
        actions=[(5, lambda s: s.set_environment(warming_rate=0.08, warming_max=2.5, warming_start=s.t),
                  "Kademeli ısınma başladı")], duration=70,
        metrics=[Metric("Mercan biyokütlesi", _bio("coral"), "kg/km²"), Metric("Alg biyokütlesi", _bio("turf_algae"), "kg/km²"),
                 Metric("Dikenli deniz yıldızı", _bio("cots"), "kg/km²"), Metric("Papağan balığı", _bio("parrotfish"), "kg/km²"),
                 Metric("Sıcaklık", _idx("temperature"), "°C", "{:.1f}")],
        explanation="Mercanlar, dokularındaki simbiyotik alglerle yaşar. Su birkaç hafta boyunca olağan yaz "
                    "maksimumunun ~1 °C üzerine çıkınca bu ortaklık bozulur (ağartma). Model bunu sıcaklık stresi olarak ele alır.",
        real_world="Büyük Set Resifi 1998, 2002, 2016, 2017, 2020, 2022 ve 2024'te kitlesel ağartma yaşadı. 2016–2017 "
                   "olaylarında sığ resif mercanlarının yaklaşık yarısı öldü. IPCC (2018) 2 °C ısınmada tropikal mercan "
                   "resiflerinin %99'undan fazlasının kaybolacağını öngörmektedir.",
        focus=["coral", "turf_algae", "parrotfish", "cots"]),
    Scenario(
        key="s6", number=6, title="Yerli bir türü geri getir (restorasyon)", region="na_grassland",
        summary="Kurtların yok edildiği bir çayır ekosisteminde 30 kurt geri getir.",
        hypothesis="Kurtlar geyik sayısını düşürür; söğütler ve kunduzlar toparlanır. Burada A (kontrol) = kurtsuz, "
                   "bozulmuş ekosistemdir.",
        steps=["Başlangıçta kurtlar her iki ekosistemden de çıkarılmıştır", "40 yıl bozulmuş durumda ilerler",
               "40. yılda B ekosistemine 30 kurt eklenir", "100. yıla kadar izlenir"],
        actions=[(40, _add("wolf", 30), "30 gri kurt geri getirildi")], duration=100,
        pre=lambda e: e.remove("wolf"),
        metrics=[Metric("Gri kurt (birey)", _pop("wolf")), Metric("Wapiti (birey)", _pop("elk")),
                 Metric("Söğüt/kavak biyokütlesi", _bio("willow_aspen"), "kg/km²"), Metric("Kunduz (birey)", _pop("beaver")),
                 Metric("Shannon indeksi", _idx("shannon"), "", "{:.3f}")],
        explanation="Restorasyon, eksik bir işlevi (burada tepe yırtıcılığı) ekosisteme geri kazandırmayı amaçlar. "
                    "Sonuç hemen ortaya çıkmaz: yırtıcı nüfusu önce büyümelidir.",
        real_world="1995–1996'da Kanada'dan getirilen 31 kurt Yellowstone'a bırakıldı. Sonraki yıllarda wapiti sayısı "
                   "azaldı; söğüt ve kavakların bazı bölgelerde toparlandığı raporlandı.",
        focus=["wolf", "elk", "willow_aspen", "beaver"]),
]


class ScenarioRun:
    """Senaryoyu adım adım yürütür; arayüz her karede step() çağırabilir."""

    def __init__(self, scenario: Scenario, session: SimulationSession):
        self.scenario = scenario
        self.session = session
        self.pending = sorted(scenario.actions, key=lambda a: a[0])
        self.done = False
        self.baseline = {m.label: (m.fn(session.A), m.fn(session.B)) for m in scenario.metrics}

    def advance(self, years: float):
        s = self.session
        while self.pending and s.t + 1e-9 >= self.pending[0][0]:
            _, fn, _ = self.pending.pop(0)
            fn(s)
        if s.t >= self.scenario.duration:
            self.done = True
            return
        s.step(years)
        if s.t >= self.scenario.duration and not self.pending:
            self.done = True

    def results(self) -> list[dict]:
        out = []
        for m in self.scenario.metrics:
            a = m.fn(self.session.A)
            b = m.fn(self.session.B)
            change = (b - a) / a * 100 if abs(a) > 1e-9 else None
            out.append(dict(label=m.label, unit=m.unit, a=a, b=b, change=change, fmt=m.fmt))
        return out


def get(key: str) -> Scenario:
    return next(s for s in SCENARIOS if s.key == key)
