"""Download build orders from aoe4guides.com into builds/ and convert them into the mod.

Usage (from the mod folder):
    py -3 tools/import_aoe4guides.py https://aoe4guides.com/builds/PZycr2KliA5cvZCB5gWI [more links or ids...]
With no arguments it asks for links (one per line, empty line to finish).

Uses the site's public API (documented at https://aoe4guides.com/api/api-docs/):
    GET https://aoe4guides.com/api/builds/{buildId}?overlay=true
which returns the build in the RTS Overlay format that convert_builds.py reads.
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILDS = ROOT / "builds"
API = "https://aoe4guides.com/api/builds/{}?overlay=true"
ID_RE = re.compile(r"(?:builds/)?([A-Za-z0-9]{12,40})/?(?:[?#].*)?$")


def build_id(text):
    m = ID_RE.search(text.strip())
    return m.group(1) if m else None


def safe_name(s):
    s = re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_").lower()
    return s[:60] or "build"


def fetch(bid):
    req = urllib.request.Request(API.format(bid), headers={"User-Agent": "BuildOrderTrainer"})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.loads(r.read().decode("utf-8"))
    if not isinstance(data, dict) or not data.get("build_order"):
        raise ValueError("response has no build_order")
    return data


def download(a):
    """Download one link or id into builds/. Returns True on success."""
    bid = build_id(a)
    if not bid:
        print(f"  SKIPPED {a!r}: not an aoe4guides build link or id")
        return False
    try:
        data = fetch(bid)
    except Exception as e:
        print(f"  FAILED {bid}: {e}")
        return False
    # One file per build id: importing the same link again updates it.
    for old in BUILDS.glob(f"*_{bid}.json"):
        old.unlink()
    out = BUILDS / f"{safe_name(data.get('civilization', ''))}_{safe_name(data.get('name', ''))}_{bid}.json"
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  OK  {data.get('civilization')}: {data.get('name')} ({len(data['build_order'])} steps)")
    return True


def convert_quietly():
    import contextlib
    import io
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import convert_builds
    with contextlib.redirect_stdout(io.StringIO()):
        convert_builds.main()
    print("      (added to the mod - rebuild in the Content Editor to use it)")


def main(args):
    BUILDS.mkdir(exist_ok=True)
    ok = 0
    if args:
        ok = sum(download(a) for a in args)
    else:
        print("Paste an aoe4guides.com build link and press Enter. Each one is downloaded and added")
        print("to the mod right away. Press Enter on an empty line (or close the window) when done.\n")
        while True:
            try:
                line = input("link> ").strip()
            except EOFError:
                break
            if not line:
                break
            # A paste of several links at once arrives as one line with spaces.
            got = sum(download(part) for part in line.split())
            ok += got
            if got:
                # Put builds into the mod right away, so closing the window early loses nothing.
                convert_quietly()
    print(f"\nDownloaded {ok} build(s).\n")
    # Convert everything in builds/ into the mod.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import convert_builds
    return convert_builds.main()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
