"""Fetch a pinned public encoder, or verify an existing offline copy."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import json
import shutil
import tempfile
import time
import urllib.request

from local_model import DIR, MODEL, REVISION


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fetch(item):
    name, expected = item
    target = DIR / name
    if target.is_file() and sha256(target) == expected:
        return
    url = f"https://huggingface.co/{MODEL}/resolve/{REVISION}/{name}"
    for attempt in range(3):
        try:
            with tempfile.TemporaryDirectory(dir=DIR) as tmp:
                part = Path(tmp) / name
                with urllib.request.urlopen(url, timeout=90) as response, part.open("wb") as out:
                    shutil.copyfileobj(response, out)
                if sha256(part) != expected:
                    raise ValueError(f"Checksum mismatch for {name}")
                part.replace(target)
            print(f"Verified {name}", flush=True)
            return
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def main():
    DIR.mkdir(exist_ok=True)
    files = json.loads((DIR.parent / "encoder.json").read_text(encoding="utf-8"))
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(fetch, files.items()))
    print(f"Ready: {MODEL} at {REVISION}")


if __name__ == "__main__":
    main()
