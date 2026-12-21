"""Company names from SIREN, with the public API recherche-entreprises (cached on disk).

Run: python -m pipeline.names <cache.json> <siren> [<siren> ...]
"""
import json
import os
import re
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
MAX_TRIES = 4
MAX_FAILURES = 3          # network failures in a row before giving up for this run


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
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.load(resp)
            results = data.get("results") or []
            if results and str(results[0].get("siren")) == siren:
                return str(results[0].get("nom_complet") or "").strip().upper()
            return ""
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                retry_after = exc.headers.get("Retry-After") or ""
                wait = min(max(wait, int(retry_after)), 60) if retry_after.isdigit() else wait
            elif exc.code == 404:
                return ""
            elif exc.code < 500:
                return None  # other client error: do not cache, do not hammer
        except (urllib.error.URLError, OSError, ValueError):
            pass  # network error, timeout or truncated JSON: retry
        if attempt < MAX_TRIES:
            time.sleep(wait)
    return None


def is_hidden(name: str) -> bool:
    """True when SIRENE does not diffuse the identity of the firm: its name must never be shown."""
    return "NON-DIFFUSIBLE" in (name or "").upper()


def clean(name: str) -> str:
    """Display form. The API appends the acronym and the trade names in brackets, often a repeat of the name:
    "ERI (ERI)" becomes "ERI". One short bracket is kept when it adds something and the name itself is short."""
    name = " ".join((name or "").split())
    base = name.split(" (")[0].strip()
    if not base or base == name:
        return name
    key = lambda x: re.sub(r"[^A-Z0-9]", "", x.upper())
    extra = [g.strip() for g in re.findall(r"\(([^()]*)\)", name[len(base):])]
    extra = [g for g in extra if g and key(g) != key(base) and len(g) <= 25]
    return f"{base} ({extra[0]})" if extra and len(base) <= 40 else base


def resolve(sirens: Iterable[str], cache_path: Path, max_seconds: float = 900.0) -> dict[str, str]:
    """Return {siren: name} for the sirens that are known (from the cache or the API).

    An unknown SIREN is cached with "". A network failure is not cached, and that SIREN is missing from the result.
    The requests stop after `max_seconds`, or after MAX_FAILURES network failures in a row: the rest waits for a
    later run, so that an API outage cannot hold the nightly job.
    """
    cache_path = Path(cache_path)
    cache = _load(cache_path)
    wanted = list(dict.fromkeys(str(s) for s in sirens))
    todo = [s for s in wanted if s not in cache and len(s) == 9 and s.isdigit()]
    n_req, last, failures, started = 0, 0.0, 0, time.monotonic()
    try:
        for siren in todo:
            if failures >= MAX_FAILURES or time.monotonic() - started > max_seconds:
                print(f"names: stopped after {n_req} requests ({failures} failures in a row), "
                      f"{len(todo) - n_req} left for a later run")
                break
            pause = MIN_INTERVAL - (time.monotonic() - last)
            if pause > 0:
                time.sleep(pause)
            last = time.monotonic()
            name = _lookup(siren)
            n_req += 1
            failures = failures + 1 if name is None else 0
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
