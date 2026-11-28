"""Download build orders from aoe4guides.com into builds/ and convert them into the mod.

Usage (from the mod folder):
    py -3 tools/import_aoe4guides.py https://aoe4guides.com/builds/PZycr2KliA5cvZCB5gWI [more links or ids...]
With no arguments it asks for links (one per line, empty line to finish).

Uses the site's public API (documented at https://aoe4guides.com/api/api-docs/):
    GET https://aoe4guides.com/api/builds/{buildId}?overlay=true
which returns the build in the RTS Overlay format that convert_builds.py reads.
The overlay format leaves out the (i) info texts, so they are taken from GET .../api/builds/{buildId}
and added to the steps as "gameplan". To add them to builds already in builds/:
    py -3 tools/import_aoe4guides.py --gameplans
"""
import html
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


FULL_API = "https://aoe4guides.com/api/builds/{}"
IMG_RE = re.compile(r'<img\b[^>]*\bsrc="[^"]*?/assets/pictures/([^"]+)"[^>]*>', re.I)


def html_to_notes(text):
    """The site's HTML text -> note lines in the overlay style (@path.webp@ icons, one line per <br>)."""
    text = IMG_RE.sub(lambda m: " @" + m.group(1) + "@ ", text or "")
    text = re.sub(r"<br\s*/?>|</p>|</div>|</li>", "\n", text, flags=re.I)
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    return [re.sub(r"\s+", " ", line).strip() for line in text.split("\n") if line.strip()]


def add_gameplans(data, bid):
    """Add the site's (i) info texts ("gameplan") to the overlay steps, as step["gameplan"] = [lines].
    The overlay API leaves them out, so a step that is only an info text arrived empty.
    A text on a step goes to that step; a text at the end of an age section goes to its last step.
    Returns the number of texts added, or None if the steps don't line up (then nothing is changed)."""
    req = urllib.request.Request(FULL_API.format(bid), headers={"User-Agent": "BuildOrderTrainer"})
    with urllib.request.urlopen(req, timeout=20) as r:
        full = json.loads(r.read().decode("utf-8"))
    sections = full.get("steps") or []
    flat = [s for sec in sections for s in (sec.get("steps") or [])]
    steps = data["build_order"]
    if len(flat) != len(steps):
        return None
    for st in steps:
        st.pop("gameplan", None)
    n = i = 0
    for sec in sections:
        sec_steps = sec.get("steps") or []
        for s in sec_steps:
            lines = html_to_notes(s.get("gameplan"))
            if lines:
                steps[i].setdefault("gameplan", []).extend(lines)
                n += 1
            i += 1
        lines = html_to_notes(sec.get("gameplan"))
        if lines and sec_steps:
            steps[i - 1].setdefault("gameplan", []).extend(lines)
            n += 1
    return n


def save(data, bid):
    for old in BUILDS.glob(f"*_{bid}.json"):
        old.unlink()
    out = BUILDS / f"{safe_name(data.get('civilization', ''))}_{safe_name(data.get('name', ''))}_{bid}.json"
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def backfill_gameplans():
    """Add the (i) info texts to builds already in builds/ (their steps are not changed otherwise)."""
    for f in sorted(BUILDS.glob("*.json")):
        m = re.search(r"_([A-Za-z0-9]{12,40})\.json$", f.name)
        if not m:
            continue
        data = json.loads(f.read_text(encoding="utf-8"))
        try:
            n = add_gameplans(data, m.group(1))
        except Exception as e:
            print(f"  FAILED {f.name}: {e}")
            continue
        if n is None:
            print(f"  SKIPPED {f.name}: steps don't match the site's current version (import it again)")
            continue
        f.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        if n:
            print(f"  {n} info text(s): {data.get('name')}")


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
    try:
        if add_gameplans(data, bid) is None:
            print("      note: the info texts could not be matched to the steps, so they are left out")
    except Exception as e:
        print(f"      note: info texts not downloaded ({e})")
    # One file per build id: importing the same link again updates it.
    save(data, bid)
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
    if args == ["--gameplans"]:
        backfill_gameplans()
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import convert_builds
        return convert_builds.main()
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
