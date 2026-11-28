"""Build tools/icon_map.json: aoe4guides / RTS Overlay icon path -> game icon path.

Usage: py -3 tools/make_icon_map.py "<game folder>" <bo_icons.txt> [names_icons.json] [-v]
  names_icons.json (optional, from tools/names_to_icons.py) maps in-game display names to icons.
  bo_icons.txt = list of RTS Overlay icon paths (docs/assets/aoe4/... without that prefix),
  e.g. from: gh api "repos/CraftySalamander/RTS_Overlay/git/trees/HEAD?recursive=1" --jq ".tree[].path"
Run again after a game patch or when new icons appear.

Game icons are listed from cardinal/archives/UIArt.sga. A file ui/icons/X.rrtex is shown in XAML as
pack://application:,,,/WPFGUI;component/icons/X.png (same scheme as the game's own scripts).
"""
import json
import os
import re
import struct
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent / "icon_map.json"

# RTS Overlay folder suffix -> game race folder(s)
CIV_DIRS = {
    "abbasid": ["abbasid"], "ayyubids": ["abbasid_historic", "abbasid"], "byzantines": ["byzantine"],
    "chinese": ["chinese"], "delhi": ["sultanate"], "dragon": ["hre_historic", "hre"], "english": ["english"],
    "french": ["french"], "golden_horde": ["golden_horde", "mongols"], "hre": ["hre"], "japanese": ["japanese"],
    "jeanne": ["french_historic", "french"], "jin": ["jin"], "lancaster": ["lancaster", "english"],
    "macedonian": ["macedonian", "byzantine"], "malians": ["malian"], "mongols": ["mongols"],
    "ottomans": ["ottoman"], "rus": ["rus"], "scots": ["scots"], "sengoku": ["sengoku", "japanese"],
    "templar": ["templar"], "tughluq": ["tughluq", "sultanate"], "vikings": ["vikings"],
    "zhuxi": ["chinese_historic", "chinese"],
}

MANUAL = {
    # Added 2026-11-28 (verified in game data; see icon_map.json history)
    "technology_economy/double-broadaxe": "icons/races/common/upgrades/wood_gather_1",
    "technology_economy/acid-distilization": "icons/races/common/upgrades/gold_gather_2",
    "building_technology/madrasa": "icons/races/common/buildings/university",
    "civilization_flag/eng": "images/civ_flags/civ_icon_medium_britons",
    "civilization_flag/fre": "images/civ_flags/civ_icon_medium_french",
    "civilization_flag/jda": "images/civ_flags/civ_icon_medium_historic_fre",
    "civilization_flag/hol": "images/civ_flags/civ_icon_medium_house_of_lancaster",
    "civilization_flag/mal": "images/civ_flags/civ_icon_medium_malian",
    "civilization_flag/rus": "images/civ_flags/civ_icon_medium_rus",
    "civilization_flag/hos": "icons/races/templar/commanderieflags/civ_icon_medium_knight_hospitalier",
    "resource/resource_food": "icons/resources/resource_food_icon",
    "resource/resource_wood": "icons/resources/resource_wood_icon",
    "resource/resource_gold": "icons/resources/resource_gold_icon",
    "resource/resource_stone": "icons/resources/resource_stone_icon",
    "resource/rally": "icons/common/orders/rally",
    "resource/time": "icons/shared/elapsed_time_icon",
    "age/age_1": "images/fe/icon_age1",
    "age/age_2": "images/fe/icon_age2",
    "age/age_3": "images/fe/icon_age3",
    "age/age_4": "images/fe/icon_age4",
    "building_economy/mining-camp": "icons/races/common/buildings/gold_mining_camp",
    "unit_worker/villager": "icons/races/common/units/villager",
    # HRE prelate (unit_monk_1_hre) inherits the generic monk icon; it has no icon_name of its own.
    "unit_hre/prelate": "icons/races/common/units/monk",
}


def list_sga(path):
    f = open(path, "rb"); h = f.read(400)
    hbo, hbl, dbo, dbl = struct.unpack_from("<QIQQ", h, 140)
    f.seek(hbo); hb = f.read(hbl)
    toc = struct.unpack_from("<12I", hb, 0)
    fo, fc, fio, fic, so, sl = toc[2:8]

    def s(off):
        e = hb.index(b"\0", so + off); return hb[so + off:e].decode("utf8", "replace")
    folders = [struct.unpack_from("<5I", hb, fo + i * 20) for i in range(fc)]
    files = [struct.unpack_from("<IIQIIBBI", hb, fio + i * 30) for i in range(fic)]
    for name_off, fs, fe, fis, fie in folders:
        d = s(name_off)
        for i in range(fis, fie):
            yield os.path.join(d, s(files[i][0])).replace("\\", "/")


def main(game, bo_list, names_json=None):
    game_icons = [p for p in list_sga(os.path.join(game, "cardinal", "archives", "UIArt.sga"))
                  if p.startswith("ui/icons/") and p.endswith(".rrtex") and "/xbox/" not in p and "/minimap/" not in p]
    by_name = {}
    for p in game_icons:
        by_name.setdefault(p.rsplit("/", 1)[1][:-6], []).append(p[3:-6])  # strip "ui/" and ".rrtex"

    game_set = set("ui/" + v + ".rrtex" for vs in by_name.values() for v in vs)
    names = json.loads(Path(names_json).read_text(encoding="utf-8")) if names_json else {}
    by_squash = {}
    for k, v in by_name.items():
        by_squash.setdefault(k.replace("_", ""), []).extend(v)

    def rank(path, civ_dirs):
        parts = path.split("/")
        race = parts[2] if len(parts) > 2 and parts[1] == "races" else None
        if race in civ_dirs: return civ_dirs.index(race)
        if race == "common": return 10
        if race and (race.startswith("campaign") or race in ("cheats", "crucible_mode")): return 30
        if race: return 20
        return 25

    out, missing = {}, []
    for line in Path(bo_list).read_text(encoding="utf-8").split():
        key = line.strip()[:-5]  # drop .webp
        if not key or "/" not in key: continue
        if key in MANUAL:
            out[key] = MANUAL[key]; continue
        folder, name = key.split("/", 1)
        if folder == "civilization_flag": continue
        civ = re.sub(r"^(ability|building|landmark|technology|unit)_", "", folder)
        civ_dirs = CIV_DIRS.get(civ, [])
        n = name.lower().replace("-", "_")
        cands = [n, re.sub(r"_\d$", "", n), n + "_1", n + "_2", n + "_3", n + "_4"]
        if folder == "unit_worker" and n.startswith("villager_"):
            cands.insert(0, "villager")
        hit = None
        for c in cands:
            # also match with underscores ignored: man_at_arms_1 == manatarms_1
            pool = by_name.get(c) or by_squash.get(c.replace("_", ""))
            if pool:
                hit = sorted(pool, key=lambda p: (rank(p, civ_dirs), p))[0]
                break
        if not hit and names:
            # Second pass: aoe4guides names are the in-game display names, e.g. survival-techniques.
            base = re.sub(r"^ability_", "", n)
            for c in (base, re.sub(r"_\d$", "", base), re.sub(r"_(age\d|on|off|production)$", "", base)):
                # attribute icon_name is relative to icons/, e.g. races/common/upgrades/wheelbarrow
                cs = ["icons/" + ic for ic, race in names.get(c.replace("_", ""), [])
                      if ("ui/icons/" + ic + ".rrtex") in game_set]
                if cs:
                    pref = [ic for ic in cs if any("/" + d + "/" in "/" + ic + "/" for d in civ_dirs)]
                    hit = (pref or cs)[0]
                    break
        if hit: out[key] = hit
        else: missing.append(key)
    OUT.write_text(json.dumps(dict(sorted(out.items())), indent=1), encoding="utf-8")
    print(f"mapped {len(out)}, no game icon found for {len(missing)} -> {OUT}")
    return missing


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "-v"]
    miss = main(*args)
    if "-v" in sys.argv:
        print("\n".join(miss))
