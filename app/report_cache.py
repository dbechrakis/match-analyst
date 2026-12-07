"""Reports that already passed the grounding check, stored as JSON so the model does not write them twice.

The key is a hash of the model name and the exact messages (system prompt and facts), so a new prompt,
new facts or another model never reuse an old report. Two places are read: data/report_cache (made with
scripts/precompute_reports.py and shipped in the image) and REPORT_CACHE_DIR, if set (written at run time).
"""
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

SHIPPED_DIR = Path("data/report_cache")


def cache_key(model, messages):
    payload = json.dumps({"model": model, "messages": messages}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def runtime_dir(env=None):
    env = os.environ if env is None else env
    value = env.get("REPORT_CACHE_DIR", "")
    return Path(value) if value else None


def load_cached(key, dirs=None):
    """The cached entry ({"text", "model", "created_at"}) or None."""
    if dirs is None:
        dirs = [SHIPPED_DIR, runtime_dir()]
    for directory in dirs:
        if directory is None:
            continue
        path = Path(directory) / f"{key}.json"
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
    return None


def save_cached(key, text, model, directory=None):
    """Write the entry; returns False when there is no writable cache directory."""
    directory = runtime_dir() if directory is None else Path(directory)
    if directory is None:
        return False
    directory.mkdir(parents=True, exist_ok=True)
    entry = {"text": text, "model": model, "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}
    (directory / f"{key}.json").write_text(json.dumps(entry, ensure_ascii=False, indent=2), encoding="utf-8")
    return True
