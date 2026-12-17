"""Company names from SIREN, with the public API recherche-entreprises (cached on disk).

Run: python -m pipeline.names <cache.json> <siren> [<siren> ...]
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Iterable

API_URL = "https://recherche-entreprises.api.gouv.fr/search"
USER_AGENT = "favoris-travaux"
MIN_INTERVAL = 0.2        # seconds between two requests: at most 5 per second
SAVE_EVERY = 200          # requests between two cache writes
MAX_TRIES = 6


def _load(cache_path: Path) -> dict[str, str]:
    try:
        with open(cache_path, encoding="utf-8") as fh:
            data = json.load(fh)
        return {str(k): str(v) for k, v in data.items()}
    except FileNotFoundError:
        return {}


def _save(cache: dict[str, str], cache_path: Path) -> None:
    """Atomic write: temporary file in the same directory, then rename."""
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache_path.with_name(cache_path.name + f".{os.getpid()}.tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(cache, fh, ensure_ascii=False, separators=(",", ":"))
    tmp.replace(cache_path)


def _lookup(siren: str) -> str | None:
    """Name of the company ("" when the API does not know it). None after repeated network failures."""
    url = API_URL + "?" + urllib.parse.urlencode({"q": siren, "per_page": 1})
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    for attempt in range(1, MAX_TRIES + 1):
        wait = min(2 ** attempt, 60)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.load(resp)
            results = data.get("results") or []
            if results and str(results[0].get("siren")) == siren:
                return str(results[0].get("nom_complet") or "").strip().upper()
            return ""
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                retry_after = exc.headers.get("Retry-After") or ""
                wait = max(wait, int(retry_after)) if retry_after.isdigit() else wait
            elif exc.code == 404:
                return ""
            elif exc.code < 500:
                return None  # other client error: do not cache, do not hammer
        except (urllib.error.URLError, OSError, ValueError):
            pass  # network error, timeout or truncated JSON: retry
        if attempt < MAX_TRIES:
            time.sleep(wait)
    return None


def resolve(sirens: Iterable[str], cache_path: Path) -> dict[str, str]:
    """Return {siren: name} for the sirens that are known (from the cache or the API).

    An unknown SIREN is cached with "". A network failure is not cached, and that SIREN is missing from the result.
    """
    cache_path = Path(cache_path)
    cache = _load(cache_path)
    wanted = list(dict.fromkeys(str(s) for s in sirens))
    todo = [s for s in wanted if s not in cache and len(s) == 9 and s.isdigit()]
    n_req, last = 0, 0.0
    try:
        for siren in todo:
            pause = MIN_INTERVAL - (time.monotonic() - last)
            if pause > 0:
                time.sleep(pause)
            last = time.monotonic()
            name = _lookup(siren)
            n_req += 1
            if name is not None:
                cache[siren] = name
            if n_req % SAVE_EVERY == 0:
                _save(cache, cache_path)
    finally:
        if n_req:
            _save(cache, cache_path)
    return {s: cache[s] for s in wanted if s in cache}


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit("usage: python -m pipeline.names <cache.json> <siren> [<siren> ...]")
    out = resolve(sys.argv[2:], Path(sys.argv[1]))
    for key, value in out.items():
        print(key, value or "(not found)")
