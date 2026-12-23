"""PopulationDynamicsEngine — Ecopath ile dengelenmiş, Ecosim tarzı biyokütle dinamiği.

Model (Walters, Christensen & Pauly 1997; Christensen & Walters 2004):

  Tüketiciler:  dB_j/dt = g_j Σ_i Q_ij − Σ_k Q_jk − (M0_j + stres_j + uyumsuzluk_j + zehir_j + göç_j) B_j + I_j
  Üreticiler:   dB_i/dt = r_i B_i / (1 + ΣB_üretici / K) · f_besin · f_sıcaklık · f_yağış − Σ_k Q_ik − M0_i B_i
  Detritus:     dD/dt   = ölümler + sindirilmeyen besin − ayrıştırıcı tüketimi − dışa aktarım

  Tüketim (besin arenası / foraging arena):
      Q_ij = a_ij v_ij B_i B_j / (2 v_ij + a_ij B_j)
  Burada v_ij "savunmasızlık" (avın avcıya açık olma hızı) ve a_ij arama hızıdır.
  Başlangıç durumu Ecopath kütle dengesiyle (üretim = avlanma + diğer ölümler) kalibre edilir,
  dolayısıyla müdahale yapılmazsa ekosistem kararlı bir denge noktasından başlar.

  Allometrik oranlar (Yodzis & Innes 1992; Brose vd. 2006): P/B ∝ M^-0.25, Q/B ∝ M^-0.25.
  Sıcaklık stresi ve detritus–besin tuzu geri beslemesi eğitim amaçlı basitleştirmelerdir.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .species_db import Species, is_native
from .foodweb import build_diet, can_eat

UNASSIMILATED = 0.2      # tüketimin sindirilmeyen kısmı (Ecopath varsayılanı)
MAX_EE = 0.9             # ekotrofik verimlilik üst sınırı (dengeleme)
IMMIGRATION = 1e-3       # yerli türler için komşu alanlardan yıllık göç (B* oranı)


def allometric_rates(sp: Species) -> tuple[float, float]:
    """(P/B, Q/B) — 1/yıl."""
    if sp.is_producer:
        return sp.pb, 0.0
    if sp.cls == "microbe":
        return 6.0, 18.0
    if sp.is_detritus:
        return 0.0, 0.0
    m = max(sp.mass, 1e-7) ** -0.25
    mt = sp.metabolic_type
    if mt == "endotherm":
        pb = 0.8 * m
        qb = (100.0 if sp.herbivory_share > 0.5 else 80.0) * m
    elif mt == "ectotherm":
        if sp.cls == "fish":
            pb, qb = 0.9 * m, 7.0 * m
        else:
            pb, qb = 0.5 * m, 5.0 * m
    else:  # omurgasız / böcek
        pb, qb = 1.2 * m, 5.0 * m
    pb = min(pb, 12.0)
    qb = min(qb, max(pb * 4.0, 1e-3)) if mt == "invertebrate" else qb
    return pb, qb


@dataclass
class Context:
    """Bir zaman adımı boyunca sabit kabul edilen çevre ve özellik girdileri."""
    temperature: float
    precip_factor: float = 1.0
    capacity_factor: float = 1.0
    noise: np.ndarray | None = None       # üretici üretkenlik çarpanı
    cam_mult: np.ndarray | None = None    # av savunmasızlık çarpanı (kamuflaj)
    t_opt: np.ndarray | None = None       # evrimleşmiş sıcaklık optimumu
    lag: np.ndarray | None = None         # uyumsuzluk yükü (1/yıl)
    immigration: bool = True


class PopulationModel:
    def __init__(self, species: list[Species], b_star: np.ndarray, region, kv: float = 3.0):
        self.region = region
        self.kv = kv
        self.species = list(species)
        n = len(species)
        self.n = n
        hab = set(region.habitats) | {"soil"}
        b = np.array(b_star, dtype=float)
        dc = build_diet(self.species, b, hab)
        pb = np.zeros(n)
        qb = np.zeros(n)
        for i, sp in enumerate(species):
            pb[i], qb[i] = allometric_rates(sp)
        self.is_prod = np.array([s.is_producer for s in species])
        self.is_det = np.array([s.is_detritus for s in species])
        self.is_cons = np.array([bool(s.eats) for s in species])
        qb[~self.is_cons] = 0

        # ---- Ecopath kütle dengesi: avlanma, üretimin %90'ını aşmasın
        for _ in range(200):
            pred = dc.T @ (qb * b)
            changed = False
            for i in range(n):
                if self.is_det[i] or pb[i] <= 0:
                    continue
                need = pred[i] / (MAX_EE * pb[i])
                if b[i] < need * 0.999:
                    b[i] = need * 1.02
                    changed = True
            if not changed:
                break
        # ---- detritus dengesi
        dec = np.array([s.is_decomposer for s in species])
        for _ in range(20):
            pred = dc.T @ (qb * b)
            m0 = np.where(b > 0, pb - pred / np.maximum(b, 1e-12), 0)
            m0[0] = 0
            inflow = (m0 * b).sum() + UNASSIMILATED * (qb * b).sum()
            qd = pred[0]
            if qd <= 0.8 * inflow:
                break
            f = 0.8 * inflow / qd
            b[dec] *= f
        pred = dc.T @ (qb * b)
        m0 = np.where(b > 0, pb - pred / np.maximum(b, 1e-12), 0)
        m0[0] = 0
        inflow = (m0 * b).sum() + UNASSIMILATED * (qb * b).sum()
        qd = pred[0]
        b[0] = max(inflow, 1.0)            # yaklaşık 1 yıllık kalış süresi
        self.e_det = max((inflow - qd) / b[0], 0.05)

        self_is_prod = np.array([s.is_producer for s in species])
        q = dc.T * (qb * b)[None, :]       # Q[i, j]: j'nin i'den tüketimi
        link = q > 0
        v = np.zeros((n, n))
        a = np.zeros((n, n))
        # bitki–otçul bağlantılarında daha yüksek savunmasızlık: otçullar bitkiyi tüketebilir (tepeden etki)
        kvm = np.where(self_is_prod[:, None], kv * 2.0, kv) * np.ones((n, n))
        v[link] = (kvm * q / np.maximum(b[:, None], 1e-12))[link]
        a[link] = (2 * v / (np.maximum(b[None, :], 1e-12) * (kvm - 1)))[link]
        # üreticiler arası rekabet matrisi (aynı yaşam alanını paylaşanlar α = 0.3)
        alpha = np.zeros((n, n))
        for i, si in enumerate(species):
            for k, sk in enumerate(species):
                if si.is_producer and sk.is_producer:
                    alpha[i, k] = 1.0 if i == k else (0.3 if set(si.habitats) & set(sk.habitats) else 0.0)
        self.alpha = alpha
        self.cap_ref = alpha @ b

        self.dc0 = dc
        self.b_star = b.copy()
        self.pb = pb
        self.qb = qb
        self.g = np.where(qb > 0, pb / np.maximum(qb, 1e-12), 0)
        self.m0 = np.maximum(m0, 0)
        self.v = v
        self.a = a
        self.link = link
        self.r = np.where(self.is_prod, 2 * pb, 0)
        self.p_cap = b[self.is_prod].sum()
        self.miner_star = max(qd + 0.05 * b[0], 1e-9)
        self.intake_star = qb.copy()
        self.predrate_star = np.where(b > 0, pred / np.maximum(b, 1e-12), 0)
        self.t_opt = np.array([s.t_opt for s in species], dtype=float)
        self.t_tol = np.array([s.t_tol for s in species], dtype=float)
        self.native = np.array([is_native(s, region) for s in species])
        self.hab_ok = np.array([bool(set(s.habitats) & hab) or s.is_detritus for s in species])
        self.toxic_naive = np.zeros((n, n))
        self.extra_m0 = np.zeros(n)      # yabancı türler için yoğunluk bağımlı ek ölüm
        self.present = np.ones(n, dtype=bool)
        self._update_dt()

    # ------------------------------------------------------------ yardımcılar
    def _update_dt(self):
        fast = max(float(self.pb.max()), 1.0)
        self.dt = min(1 / 24, 0.25 / fast)

    def _grow(self):
        n = self.n + 1

        def g1(x, fill=0.0):
            return np.append(x, np.array([fill], dtype=x.dtype))

        def g2(x):
            y = np.zeros((n, n), dtype=x.dtype)
            y[:-1, :-1] = x
            return y

        for name in ("b_star", "pb", "qb", "g", "m0", "r", "intake_star", "predrate_star", "t_opt", "t_tol",
                     "extra_m0"):
            setattr(self, name, g1(getattr(self, name)))
        for name in ("is_prod", "is_det", "is_cons", "native", "hab_ok", "present"):
            setattr(self, name, g1(getattr(self, name), False))
        self.cap_ref = g1(self.cap_ref, 1.0)
        for name in ("v", "a", "link", "toxic_naive", "dc0", "alpha"):
            setattr(self, name, g2(getattr(self, name)))
        self.n = n

    def introduce(self, sp: Species, b_current: np.ndarray) -> int:
        """Yeni (yerli olmayan veya daha önce bulunmayan) bir türü modele ekler; indeksini döndürür."""
        hab = set(self.region.habitats) | {"soil"}
        self._grow()
        j = self.n - 1
        self.species.append(sp)
        pb, qb = allometric_rates(sp)
        self.pb[j], self.qb[j] = pb, qb
        self.g[j] = pb / qb if qb > 0 else 0
        self.is_prod[j] = sp.is_producer
        self.is_cons[j] = bool(sp.eats)
        self.t_opt[j], self.t_tol[j] = sp.t_opt, sp.t_tol
        self.native[j] = is_native(sp, self.region)
        self.hab_ok[j] = bool(set(sp.habitats) & hab)
        self.present[j] = True
        kv = self.kv
        b = np.append(b_current, 0.0)
        ref_b = np.maximum(self.b_star, 1e-9)
        if sp.is_producer:
            self.r[j] = 2 * pb
            self.b_star[j] = 0.05 * self.p_cap
            self.m0[j] = 0.3 * pb
            for k, sk in enumerate(self.species):
                if sk.is_producer:
                    a_ = 1.0 if k == j else (0.3 if set(sp.habitats) & set(sk.habitats) else 0.0)
                    self.alpha[j, k] = self.alpha[k, j] = a_
            self.cap_ref[j] = self.b_star[j] + 0.3 * self.p_cap
        else:
            # yeni türün beslenmesi
            dc = build_diet(self.species, np.where(np.arange(self.n) == j, 0, ref_b), hab)
            row = dc[j]
            q_target = 0.3 * self.pb * ref_b * row                # potansiyel tüketim
            q_target[0] = 0.1 * ref_b[0] * row[0]
            b_hyp = max(q_target.sum() / max(qb, 1e-9), 1e-6)
            kv_novel = kv * (1.0 if self.native[j] else 1.5)       # saf avlar: daha yüksek savunmasızlık
            for i in np.nonzero(row > 0)[0]:
                v = kv_novel * q_target[i] / ref_b[i]
                self.v[i, j] = v
                self.a[i, j] = 2 * v / (b_hyp * (kv_novel - 1))
                self.link[i, j] = True
            self.dc0[j] = row
            self.b_star[j] = b_hyp
            self.m0[j] = 0.5 * pb
            self.extra_m0[j] = 0.5 * pb / b_hyp                    # kalabalıklaşma (yoğunluk bağımlı)
            self.intake_star[j] = qb
        # yerli avcılar yeni türü yiyebilir mi?
        for k, pred in enumerate(self.species[:-1]):
            if not pred.eats or not self.present[k]:
                continue
            w = can_eat(pred, sp, hab)
            if w <= 0:
                continue
            existing = np.nonzero(self.link[:, k])[0]
            existing = existing[existing != j]
            if len(existing) == 0:
                continue
            familiar = sp.home == pred.home or (self.native[j] and self.native[k])
            v_mean = float(np.mean(self.v[existing, k]))
            v = v_mean * w * (1.0 if familiar else 0.6)
            self.v[j, k] = v
            self.a[j, k] = 2 * v / (max(self.b_star[k], 1e-9) * (kv - 1))
            self.link[j, k] = True
            if sp.toxic and not familiar:
                self.toxic_naive[j, k] = 1.0
        # bu tür zehirli bir yabancı türü avlıyorsa
        for i, prey in enumerate(self.species[:-1]):
            if prey.toxic and self.link[i, j] and prey.home != sp.home and not self.native[i]:
                self.toxic_naive[i, j] = 1.0
        self._update_dt()
        return j

    # ------------------------------------------------------------ dinamik
    def rates(self, b: np.ndarray, ctx: Context):
        n = self.n
        cam = ctx.cam_mult if ctx.cam_mult is not None else np.ones(n)
        aeff = self.a * cam[:, None]
        den = 2 * self.v + aeff * b[None, :]
        den = np.where(self.link, den, 1.0)
        base = np.where(self.link, aeff * self.v / den, 0.0)
        qpc_pred = base * b[:, None]          # avcı biyokütlesi başına (i'den j'ye)
        qpc_prey = base * b[None, :]          # av biyokütlesi başına
        intake = qpc_pred.sum(axis=0)
        predmort = qpc_prey.sum(axis=1)
        q = qpc_pred * b[None, :]

        # besin tuzu geri beslemesi (ayrıştırma → üretim)
        miner = q[0].sum() + 0.05 * b[0]
        f_n = float(np.clip((max(miner, 0.0) / self.miner_star) ** 0.1, 0.4, 1.15))

        # sıcaklık
        t_opt = ctx.t_opt if ctx.t_opt is not None else self.t_opt
        exc = np.maximum(0.0, np.abs(ctx.temperature - t_opt) - self.t_tol) / self.t_tol
        f_t = np.exp(-exc ** 2)
        stress = 1.5 * self.pb * exc ** 2
        stress[self.is_det] = 0

        noise = ctx.noise if ctx.noise is not None else np.ones(n)
        crowd_p = (self.alpha @ b) / np.maximum(self.cap_ref * ctx.capacity_factor * ctx.precip_factor, 1e-9)
        prod_rate = self.r * f_n * f_t * noise / (1 + crowd_p)

        gain = np.where(self.is_prod, prod_rate, self.g * intake)

        lag = ctx.lag if ctx.lag is not None else np.zeros(n)
        tox = np.minimum((qpc_pred * self.toxic_naive).sum(axis=0) * 4.0, 10 * self.pb)
        ratio = np.where(self.intake_star > 0, intake / np.maximum(self.intake_star, 1e-12), 1.0)
        emig = np.where(self.is_cons & ~self.is_det, 0.3 * self.pb * np.maximum(0, 1 - ratio / 0.5), 0.0)
        habitat = np.where(self.hab_ok, 0.0, 2.0 * self.pb)
        crowd = self.extra_m0 * b
        # diğer ölümlerin %30'u yoğunluğa bağlı (kalabalıklaşma, bölgesellik) — dengeyi değiştirmez
        dd = 0.7 + 0.3 * b / np.maximum(self.b_star, 1e-12)
        other = self.m0 * dd + stress + lag + tox + habitat + crowd
        loss = other + predmort + emig
        loss[0] = predmort[0] + self.e_det

        inflow = np.zeros(n)
        deaths = other * b
        inflow[0] = deaths[1:].sum() + UNASSIMILATED * q.sum()
        if ctx.immigration:
            inflow += np.where(self.native & self.present & ~self.is_det, IMMIGRATION * self.b_star, 0.0)
        rate = gain - loss
        diag = dict(intake=intake, predmort=predmort, gain=gain, loss=loss, q=q, stress=stress, tox=tox,
                    emig=emig, f_n=f_n, other=other)
        return rate, inflow, diag

    def integrate(self, b: np.ndarray, years: float, ctx: Context):
        """Log-uzayında Heun (2. derece) yöntemi; biyokütle hiçbir zaman negatif olmaz."""
        steps = max(1, int(round(years / self.dt)))
        dt = years / steps
        acc = None
        def advance(b0, r, inflow):
            # dB/dt = r·B + I için r ve I sabitken kesin çözüm: B·e^{r dt} + I·(e^{r dt} − 1)/r
            x = np.clip(r * dt, -20, 5)
            factor = np.where(np.abs(x) > 1e-12, np.expm1(x) / np.where(x == 0, 1, x), 1.0) * dt
            return b0 * np.exp(x) + inflow * factor

        for _ in range(steps):
            r1, i1, d1 = self.rates(b, ctx)
            bp = advance(b, r1, i1)
            bp[~self.present] = 0
            r2, i2, _ = self.rates(bp, ctx)
            b = advance(b, 0.5 * (r1 + r2), 0.5 * (i1 + i2))
            b[~self.present] = 0
            if acc is None:
                acc = {k: (v * dt if isinstance(v, np.ndarray) else v) for k, v in d1.items()}
            else:
                for k, v in d1.items():
                    if isinstance(v, np.ndarray):
                        acc[k] = acc[k] + v * dt
                    else:
                        acc[k] = v
        # yıllık ortalamalar
        for k, v in acc.items():
            if isinstance(v, np.ndarray):
                acc[k] = v / years
        return b, acc
