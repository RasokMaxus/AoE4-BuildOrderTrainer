"""Convert RTS Overlay / aoe4guides build orders (JSON) into the mod's Lua data.

Usage (from the mod folder):
    py -3 tools/convert_builds.py

Reads every builds/*.json and writes assets/scar/buildorder/bot_builds.scar.
Rebuild the mod in the Content Editor afterwards.

Format (from RTS Overlay docs/aoe4_overlay.js, checkValidBuildOrderAoE4):
  top level: civilization, name, author, source, build_order[]
  step: population_count (int), villager_count (int), age (int, <=4),
        resources {food, wood, gold, stone, builder?} (ints), notes [str], time (str, optional)
villager_count < 0 means "sum of the resources (+ builder)", and the count never
goes down between steps (same rules as RTS Overlay's timing code).
"""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IN_DIR = ROOT / "builds"
OUT = ROOT / "assets" / "scar" / "buildorder" / "bot_builds.scar"

CIVS = {
    "Abbasid Dynasty", "Ayyubids", "Byzantines", "Chinese", "Delhi Sultanate", "English",
    "French", "Golden Horde", "House of Lancaster", "Holy Roman Empire", "Japanese",
    "Jeanne d'Arc", "Jin Dynasty", "Knights Templar", "Macedonian Dynasty", "Malians",
    "Mongols", "Order of the Dragon", "Ottomans", "Rus", "Scots", "Sengoku Daimyo",
    "Tughlaq Dynasty", "Vikings", "Zhu Xi's Legacy",
}

# An icon is @path.webp@ (no spaces). Authors also type a lone "@" as text ("@130 gold",
# "barracks @ ovoo"); matching any @...@ pair paired those wrongly and shifted every icon
# after them into plain text.
ICON = re.compile(r"@([^@\s]+?\.(?:webp|png|jpg))@", re.I)


def lua_str(s):
    s = str(s)
    out = []
    for ch in s:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r" or ch == "\t":
            out.append(" ")
        elif ord(ch) < 32:
            continue
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


ROMAN = {"1": "I", "2": "II", "3": "III", "4": "IV"}


def icon_word(m):
    name = m.group(1).strip().split("/")[-1]
    name = re.sub(r"\.(webp|png|jpg)$", "", name, flags=re.I)
    name = re.sub(r"[-_]+", " ", name).strip()
    name = re.sub(r"^resource ", "", name)            # resource food -> food
    age = re.fullmatch(r"age (\d)", name)
    if age:                                           # age 2 -> Age II
        return "[Age " + ROMAN.get(age.group(1), age.group(1)) + "]"
    name = re.sub(r" \d$", "", name)                  # spearman 1 -> spearman (unit tier)
    return "[" + name + "]" if name else ""


def clean_note(n):
    n = re.sub(r"<[^>]+>", "", html.unescape(str(n)))
    n = ICON.sub(icon_word, n)
    return re.sub(r"\s+", " ", n).strip()


# aoe4guides / RTS Overlay icon path -> game icon path (tools/icon_map.json, made by make_icon_map.py)
_MAP_FILE = Path(__file__).resolve().parent / "icon_map.json"
ICON_MAP = json.loads(_MAP_FILE.read_text(encoding="utf-8")) if _MAP_FILE.exists() else {}


# Some authors write an icon as text, "[::name]". Names -> game icons, checked in the game data
# (screen_name -> icon_name in ReferenceAttributes, 2026-11-28).
TEXT_ICONS = {
    "borderreiver": "icons/races/scots/units/border_reiver",                       # Border Reiver (unit_border_reiver_4_sco)
    "saintsrelic": "icons/races/scots/abilities/abbey_of_the_isles_healing_aura_sco",  # Saint's Relic (Abbey of the Isles ability)
}
TEXT_ICON = re.compile(r"\[::([A-Za-z0-9_]+)\]")


def text_segments(text):
    """Words of plain text; "[::name]" with a known name becomes an icon (unknown ones stay as text)."""
    segs = []
    for w in text.split():
        pos = 0
        for m in TEXT_ICON.finditer(w):
            icon = TEXT_ICONS.get(m.group(1).lower())
            if icon is None:
                continue
            if w[pos:m.start()]:
                segs.append(("t", w[pos:m.start()]))
            segs.append(("i", icon))
            pos = m.end()
        if w[pos:]:
            segs.append(("t", w[pos:]))
    return segs


def note_segments(n):
    """Split a note into ("t", word) and ("i", game icon path) pieces, in order.
    Words are separate pieces so the panel can wrap between them. Icons with no
    game equivalent stay as [word] text."""
    n = re.sub(r"<[^>]+>", "", html.unescape(str(n)))   # drop HTML tags like <b>OR</b>
    segs = []
    pos = 0
    for m in ICON.finditer(n):
        segs += text_segments(n[pos:m.start()])
        key = re.sub(r"\.(webp|png|jpg)$", "", m.group(1).strip(), flags=re.I)
        if key in ICON_MAP:
            segs.append(("i", ICON_MAP[key]))
        else:
            w = icon_word(m)
            if w:
                segs.append(("t", w))
        pos = m.end()
    segs += text_segments(n[pos:])
    return segs


def parse_time(t):
    """'1:30', '~8:30', '≈2:10', '4:00-4:30' -> seconds (same cleanup as aoe4guides: drop
    ~/≈, take the first part of a range). None when there is no usable time."""
    if t is None:
        return None
    t = re.sub(r"<[^>]*>", "", str(t)).replace("&nbsp;", "")
    t = re.sub(r"[~≈\s]", "", t).replace(".", ":").replace(",", ":")
    t = re.split(r"[-‐-―−]", t)[0]
    if not re.fullmatch(r"\d{1,2}:\d\d(:\d\d)?", t):
        return None
    parts = t.split(":")
    try:
        nums = [int(p) for p in parts]
    except ValueError:
        return None
    sec = 0
    for v in nums:
        sec = sec * 60 + v
    return sec


# Filling in missing step times, the same way aoe4guides.com does (its useAgeTimings
# script: interpolate between the author's stated times, weighting each step by its new
# villagers + 1; project a little past the last stated time). Constants copied from there.
EST_PER_VIL = 20       # S: seconds per villager when nothing better is known
EST_RELIABLE = 30      # y: above this many seconds per villager the villager clock is ignored
EST_MAX_STEPS = 8      # $: project at most this many steps past the last stated time
EST_MIN_SPAN = 120     # L
EST_SPAN_FRAC = 0.25   # V: ...or a quarter of the stated span, whichever is longer


def estimate_times(steps):
    if not steps:
        return
    if steps[0]["time"] is None:          # the site treats the first step as 0:00
        steps[0]["time"] = 0
    stated = [(i, s["time"], s["raw_vil"]) for i, s in enumerate(steps) if s["time"] is not None]
    clamp = lambda x, lo, hi: min(max(x, lo), hi)

    # between stated times
    for (ti, tsec, tvil), (ri, rsec, rvil) in zip(stated, stated[1:]):
        gap = [k for k in range(ti + 1, ri) if steps[k]["time"] is None]
        if not gap:
            continue
        span = max(0, rsec - tsec)
        nvil = (rvil - tvil) if (tvil is not None and rvil is not None) else 0
        slow = span > 0 and nvil > 0 and span / nvil > EST_RELIABLE
        total = min(span, nvil * EST_PER_VIL) if slow else span
        counts = [tvil or 0]
        for k in gap:
            counts.append(steps[k]["raw_vil"] if steps[k]["raw_vil"] is not None else counts[-1])
        counts.append(rvil if rvil is not None else counts[-1])
        weights = [max(0, b - a) + 1 for a, b in zip(counts, counts[1:])]
        whole = sum(weights)
        acc, prev = 0, tsec
        for k, w in zip(gap, weights):
            acc += w
            t = clamp(tsec + total * acc / whole, prev, max(rsec, tsec))
            prev = t
            steps[k]["time"], steps[k]["est"] = int(round(t)), True

    # past the last stated time (needs two stated times to know the pace)
    if len(stated) >= 2 and stated[-1][0] < len(steps) - 1:
        per_vil, per_step, reliable = EST_PER_VIL, EST_PER_VIL, True
        for (ai, asec, avil), (bi, bsec, bvil) in reversed(list(zip(stated, stated[1:]))):
            dsec = bsec - asec
            dvil = (bvil - avil) if (avil is not None and bvil is not None) else 0
            if dsec > 0 and dvil > 0:
                per_vil = dsec / dvil
                per_step = dsec / max(1, bi - ai)
                reliable = per_vil <= EST_RELIABLE
                break
        li, lsec, lvil = stated[-1]
        limit = max(EST_MIN_SPAN, (lsec - stated[0][1]) * EST_SPAN_FRAC)
        t, vil, n = lsec, lvil, 0
        for k in range(li + 1, len(steps)):
            n += 1
            c = steps[k]["raw_vil"]
            dv = (c - vil) if (c is not None and vil is not None) else 0
            t2 = t + (dv * (per_vil if reliable else EST_PER_VIL) if dv > 0 else per_step)
            if (n > EST_MAX_STEPS or t2 - lsec > limit) and n > 1:
                break
            steps[k]["time"], steps[k]["est"] = int(round(t2)), True
            t = t2
            if c is not None:
                vil = c

    for s in steps:                          # author's own "~" times are approximate too
        if s.get("approx"):
            s["est"] = True


def to_int(v, default=0):
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def convert(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    civ = data.get("civilization")
    if isinstance(civ, list):  # some exports allow several civs; use the first
        civ = civ[0] if civ else ""
    if civ not in CIVS:
        print(f"  warning: {path.name}: unknown civilization {civ!r} (panel will list it as another civ)")
    steps = data.get("build_order") or []
    if not steps:
        raise ValueError("no build_order steps")

    out_steps = []
    last_vil = 0
    last_age = 1
    for i, st in enumerate(steps, 1):
        res = st.get("resources") or {}
        food, wood, gold, stone = (max(0, to_int(res.get(k))) for k in ("food", "wood", "gold", "stone"))
        builder = max(0, to_int(res.get("builder"), 0))
        # A row that is blank on the site (no text, info, time, villagers or resources) shows as an empty
        # step on the panel: skip it.
        if (not any(clean_note(n) for n in (st.get("notes") or []) + (st.get("gameplan") or []))
                and parse_time(st.get("time")) is None and to_int(st.get("villager_count"), -1) <= 0
                and food + wood + gold + stone + builder == 0):
            continue
        vil = to_int(st.get("villager_count"), -1)
        if vil < 0:
            vil = food + wood + gold + stone + builder
        vil = max(last_vil, vil)
        last_vil = vil
        age = to_int(st.get("age"), -1)
        if not 1 <= age <= 4:
            age = last_age
        last_age = age
        pop = to_int(st.get("population_count"), -1)
        time = parse_time(st.get("time"))
        # "gameplan" = the site's (i) info text, added by import_aoe4guides.py (the overlay format leaves it out).
        raw = [n for n in (st.get("notes") or []) + (st.get("gameplan") or []) if clean_note(n)]
        notes = [clean_note(n) for n in raw]
        segs = [note_segments(n) for n in raw]
        raw_vil = to_int(st.get("villager_count"), -1)
        if raw_vil < 0:
            raw_vil = food + wood + gold + stone + builder
        out_steps.append(dict(vil=vil, pop=pop, age=age, food=food, wood=wood, gold=gold,
                              stone=stone, builder=builder, time=time, est=False, notes=notes, segs=segs,
                              raw_vil=raw_vil or None,
                              approx=bool(re.search(r"[~≈]", str(st.get("time") or "")))))
    estimate_times(out_steps)
    return dict(civ=civ or "", name=data.get("name") or path.stem, author=data.get("author") or "",
                source=data.get("source") or "", steps=out_steps)


def emit(builds):
    lines = [
        "-- GENERATED by tools/convert_builds.py from builds/*.json. Do not edit by hand.",
        "BOT_BUILDS = {",
    ]
    for b in builds:
        lines.append("\t{")
        for k in ("civ", "name", "author", "source"):
            lines.append(f"\t\t{k} = {lua_str(b[k])},")
        lines.append("\t\tsteps = {")
        for s in b["steps"]:
            t = "nil" if s["time"] is None else str(s["time"])
            notes = ", ".join(lua_str(n) for n in s["notes"])
            # segs: per note, a list of { t = "word" } / { i = "icons/..." } pieces
            segs = ", ".join(
                "{ " + ", ".join(f"{{ {k} = {lua_str(v)} }}" for k, v in note) + " }" for note in s["segs"])
            lines.append(
                f"\t\t\t{{ vil = {s['vil']}, pop = {s['pop']}, age = {s['age']}, food = {s['food']}, "
                f"wood = {s['wood']}, gold = {s['gold']}, stone = {s['stone']}, builder = {s['builder']}, "
                f"time = {t}, est = {'true' if s.get('est') else 'false'}, notes = {{ {notes} }}, segs = {{ {segs} }} }},")
        lines.append("\t\t},")
        lines.append("\t},")
    lines.append("}")
    return "\n".join(lines) + "\n"


def main():
    files = sorted(IN_DIR.glob("*.json"))
    if not files:
        print(f"No .json files in {IN_DIR}")
        return 1
    builds = []
    for f in files:
        try:
            b = convert(f)
        except Exception as e:  # report and skip a bad file
            print(f"  SKIPPED {f.name}: {e}")
            continue
        builds.append(b)
        print(f"  {f.name}: {b['civ']} - {b['name']} ({len(b['steps'])} steps)")
    builds.sort(key=lambda b: (b["civ"], b["name"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(emit(builds), encoding="utf-8", newline="\n")
    print(f"Wrote {len(builds)} build(s) to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
