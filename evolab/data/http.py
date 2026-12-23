"""Önbellekli HTTP istemcisi ve veri alma günlüğü."""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

USER_AGENT = "EvoLab/2.0 (educational biodiversity simulation; +https://github.com/ceablood/Evolab)"
TIMEOUT = 20


def data_dir() -> Path:
    """Önbellek ve kayıtların tutulduğu klasör (EVOLAB_DATA_DIR ile değiştirilebilir)."""
    p = Path(os.environ.get("EVOLAB_DATA_DIR", Path.cwd() / ".evolab_data"))
    (p / "cache").mkdir(parents=True, exist_ok=True)
    return p


_lock = threading.Lock()


def log_fetch(url: str, ok: bool, status: str, seconds: float, source: str, from_cache: bool = False):
    entry = dict(time=time.strftime("%Y-%m-%dT%H:%M:%S"), source=source, url=url, ok=ok, status=status,
                 seconds=round(seconds, 2), from_cache=from_cache)
    with _lock:
        with open(data_dir() / "fetch_log.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def read_log(limit: int = 200) -> list[dict]:
    p = data_dir() / "fetch_log.jsonl"
    if not p.exists():
        return []
    lines = p.read_text(encoding="utf-8").splitlines()[-limit:]
    out = []
    for ln in lines:
        try:
            out.append(json.loads(ln))
        except json.JSONDecodeError:
            pass
    return out


@dataclass
class Fetched:
    data: object
    fetched_at: float          # unix zamanı
    from_cache: bool
    stale: bool = False        # ağ hatası nedeniyle eski önbellek kullanıldı
    error: str | None = None


def _cache_path(url: str, ext: str) -> Path:
    return data_dir() / "cache" / (hashlib.sha1(url.encode()).hexdigest() + ext)


def _get_with_retry(url: str, attempts: int = 2):
    """Geçici ağ hatalarında (bağlantı sıfırlama, zaman aşımı, 429/5xx) artan beklemeyle yeniden dener."""
    last = None
    for k in range(attempts):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                return r.read(), str(r.status)
        except urllib.error.HTTPError as e:
            last = e
            if e.code not in (429, 500, 502, 503, 504):
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            last = e
        time.sleep(1.5 * (k + 1))
    raise last


def fetch(url: str, source: str, max_age: float = 7 * 86400, binary: bool = False) -> Fetched:
    """URL'yi getirir. Taze önbellek varsa onu kullanır; ağ hatasında eski önbelleğe düşer."""
    ext = ".bin" if binary else ".json"
    path = _cache_path(url, ext)
    meta = path.with_suffix(ext + ".meta")
    cached_at = None
    if path.exists() and meta.exists():
        try:
            cached_at = json.loads(meta.read_text())["fetched_at"]
        except Exception:
            cached_at = None
    if cached_at and time.time() - cached_at < max_age:
        data = path.read_bytes() if binary else json.loads(path.read_text(encoding="utf-8"))
        log_fetch(url, True, "önbellek", 0, source, True)
        return Fetched(data, cached_at, True)
    t0 = time.time()
    try:
        raw, status = _get_with_retry(url)
        data = raw if binary else json.loads(raw.decode("utf-8"))
        path.write_bytes(raw)
        meta.write_text(json.dumps({"url": url, "fetched_at": time.time()}))
        log_fetch(url, True, status, time.time() - t0, source)
        return Fetched(data, time.time(), False)
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as e:
        msg = f"{type(e).__name__}: {getattr(e, 'reason', e)}"
        log_fetch(url, False, msg, time.time() - t0, source)
        if cached_at:
            data = path.read_bytes() if binary else json.loads(path.read_text(encoding="utf-8"))
            return Fetched(data, cached_at, True, stale=True, error=msg)
        return Fetched(None, 0, False, error=msg)
