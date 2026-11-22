import hashlib
import sys
import urllib.request
import zipfile
from pathlib import Path

RAW = Path("data/raw")
SUMS = Path("data/SHA256SUMS.txt")
BASE = "https://ndownloader.figshare.com/files/"

FILES = [
    ("events.zip", 14464685, "7c20e8647e7eda58d7838a0c7b1ec6ab"),
    ("matches.zip", 14464622, "51d80beb17480919f69a53a0152c2d71"),
    ("players.json", 15073721, "f28ddf6326281efeda6488b2169f5609"),
    ("teams.json", 15073697, "1381ff9449f21105090729cf0e086b5b"),
    ("competitions.json", 15073685, "3dc210a4805dda5337b0ff9f7eaa407a"),
    ("eventid2name.csv", 21385245, "46daf16100ece0c743eedc9adcfea162"),
    ("tags2name.csv", 21385239, "e7acb14918d00e40c80a898b1da8fc39"),
]


def digest(path, algo):
    h = hashlib.new(algo)
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(name, file_id, md5):
    target = RAW / name
    if target.exists() and digest(target, "md5") == md5:
        print(f"ok (cached)   {name}")
        return
    part = RAW / (name + ".part")
    print(f"downloading   {name}")
    req = urllib.request.Request(BASE + str(file_id), headers={"User-Agent": "match-analyst/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp, part.open("wb") as out:
        for chunk in iter(lambda: resp.read(1 << 20), b""):
            out.write(chunk)
    if digest(part, "md5") != md5:
        part.unlink()
        sys.exit(f"MD5 mismatch for {name}")
    part.replace(target)
    print(f"ok (verified) {name}")


def unzip(name):
    with zipfile.ZipFile(RAW / name) as zf:
        for member in zf.infolist():
            dest = RAW / member.filename
            if dest.exists() and dest.stat().st_size == member.file_size:
                continue
            print(f"extracting    {member.filename}")
            zf.extract(member, RAW)


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    for name, file_id, md5 in FILES:
        fetch(name, file_id, md5)
    for name, _, _ in FILES:
        if name.endswith(".zip"):
            unzip(name)
    lines = [f"{digest(RAW / n, 'sha256')}  {n}" for n, _, _ in FILES]
    SUMS.write_text("\n".join(lines) + "\n", encoding="ascii")
    print(f"wrote {SUMS}")


if __name__ == "__main__":
    main()
