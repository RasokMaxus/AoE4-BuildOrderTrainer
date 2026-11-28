"""Write the lobby options (same keys as the official Standard mode) into the game mode .rdo
and their English strings into the locdb csv.

Usage (from the mod folder): py -3 tools/gen_options.py
Safe to re-run: it replaces the options block and the generated string rows (ids >= 100).

Keys come from the official winconditions/standard_mode data (Data.sga). The XML layout
follows the editor's own "royal rumble" Game Mode template.
"""
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RDO = ROOT / "assets" / "scar" / "winconditions" / "Build Order Trainer.rdo"
CSV = ROOT / "assets" / "locdb" / "Build Order Trainer_en.csv"
FIRST_ID = 100

# Mod GUID parts, as the editor wrote them for the mode name (string 3) in the .rdo.
MOD_PARTS = None

rng = random.Random(59276)  # fixed seed: re-running gives the same ids
strings = {}  # text -> id


def oid():
    return str(rng.getrandbits(63) | (1 << 60))


def loc(text):
    if text not in strings:
        strings[text] = FIRST_ID + len(strings)
    return strings[text]


def loc_prop(name, text, owner, ind):
    """text: an int = base-game string id (cardinal.en.ucs), or a str = new string in this mod's locdb."""
    i = oid()
    if isinstance(text, int):
        p0 = p1 = p2 = p3 = 0
        key = text
    else:
        p0, p1, p2, p3 = MOD_PARTS
        key = loc(text)
    t = "\t" * ind
    return (f'{t}<DataProperty Name="{name}" Type="Object">\n'
            f'{t}\t<DataValue Name="util::ReflectLocString">{i}</DataValue>\n'
            f'{t}\t<DataObject Name="" Type="util::ReflectLocString" Id="{i}" OwnerId="{owner}">\n'
            f'{t}\t\t<DataProperty Name="m_modPart2" Type="UInt32" Value="{p2}"/>\n'
            f'{t}\t\t<DataProperty Name="m_modPart3" Type="UInt32" Value="{p3}"/>\n'
            f'{t}\t\t<DataProperty Name="m_modPart0" Type="UInt32" Value="{p0}"/>\n'
            f'{t}\t\t<DataProperty Name="m_modPart1" Type="UInt32" Value="{p1}"/>\n'
            f'{t}\t\t<DataProperty Name="m_locStringKey" Type="Int32" Value="{key}"/>\n'
            f'{t}\t</DataObject>\n'
            f'{t}</DataProperty>\n')


def names(owner, name, tip, ind, summary=None):
    return (loc_prop("m_feSummaryName", summary if summary is not None else name, owner, ind)
            + loc_prop("m_feDescriptionTooltip", tip, owner, ind) + loc_prop("m_feName", name, owner, ind))


def bool_opt(key, default, name, tip, section, ind, summary=None):
    i = oid()
    t = "\t" * ind
    body = (f'{t}<DataObject Name="" Type="WinCondition::BooleanOptionUIDescriptor" Id="{i}" OwnerId="{section}">\n'
            f'{t}\t<DataProperty Name="#BaseTypes" Type="String" Value="WinCondition::OptionUIDescriptor#0|"/>\n'
            f'{t}\t<DataProperty Name="m_key" Type="String" Value="{key}"/>\n'
            f'{t}\t<DataProperty Name="m_defaultValue" Type="Bool" Value="{"true" if default else "false"}"/>\n'
            + names(i, name, tip, ind + 1, summary) + f'{t}</DataObject>\n')
    return "WinCondition::BooleanOptionUIDescriptor", i, body


def enum_opt(key, items, name, tip, section, ind):
    """items: [(key, label, summary, is_default)]"""
    i = oid()
    t = "\t" * ind
    item_ids = [oid() for _ in items]
    out = (f'{t}<DataObject Name="" Type="WinCondition::EnumerationOptionUIDescriptor" Id="{i}" OwnerId="{section}">\n'
           f'{t}\t<DataProperty Name="#BaseTypes" Type="String" Value="WinCondition::OptionUIDescriptor#0|"/>\n'
           f'{t}\t<DataProperty Name="m_key" Type="String" Value="{key}"/>\n'
           f'{t}\t<DataProperty Name="m_enumItems" Type="Object">\n')
    for iid in item_ids:
        out += f'{t}\t\t<DataValue Name="WinCondition::OptionEnumItemUIDescriptor">{iid}</DataValue>\n'
    for iid, (ikey, label, summ, default) in zip(item_ids, items):
        out += (f'{t}\t\t<DataObject Name="" Type="WinCondition::OptionEnumItemUIDescriptor" Id="{iid}" OwnerId="{i}">\n'
                f'{t}\t\t\t<DataProperty Name="m_key" Type="String" Value="{ikey}"/>\n'
                + loc_prop("m_feSummaryName", summ, iid, ind + 3) + loc_prop("m_feName", label, iid, ind + 3)
                + f'{t}\t\t\t<DataProperty Name="m_isDefaultValue" Type="Bool" Value="{"true" if default else "false"}"/>\n'
                f'{t}\t\t\t<DataProperty Name="m_devOnly" Type="Bool" Value="false"/>\n'
                f'{t}\t\t</DataObject>\n')
    out += f'{t}\t</DataProperty>\n' + names(i, name, tip, ind + 1) + f'{t}</DataObject>\n'
    return "WinCondition::EnumerationOptionUIDescriptor", i, out


def section(key, featured, title, owner, builders, ind):
    i = oid()
    t = "\t" * ind
    opts = [b(i, ind + 2) for b in builders]
    out = (f'{t}<DataObject Name="" Type="WinCondition::OptionSectionUIDescriptor" Id="{i}" OwnerId="{owner}">\n'
           f'{t}\t<DataProperty Name="m_featured" Type="Bool" Value="{"true" if featured else "false"}"/>\n'
           f'{t}\t<DataProperty Name="m_key" Type="String" Value="{key}"/>\n'
           f'{t}\t<DataProperty Name="m_options" Type="Object">\n')
    for typ, oid_, _ in opts:
        out += f'{t}\t\t<DataValue Name="{typ}">{oid_}</DataValue>\n'
    for _, _, body in opts:
        out += body
    out += f'{t}\t</DataProperty>\n' + loc_prop("m_feName", title, i, ind + 1) + f'{t}</DataObject>\n'
    return i, out


def main():
    global MOD_PARTS
    rdo = RDO.read_text(encoding="utf-8-sig")
    m = re.search(r'm_modPart2" Type="UInt32" Value="(\d+)"/>\s*<DataProperty Name="m_modPart3" Type="UInt32" Value="(\d+)"/>\s*'
                  r'<DataProperty Name="m_modPart0" Type="UInt32" Value="(\d+)"/>\s*<DataProperty Name="m_modPart1" Type="UInt32" Value="(\d+)"/>\s*'
                  r'<DataProperty Name="m_locStringKey" Type="Int32" Value="3"/>', rdo)
    p2, p3, p0, p1 = m.groups()
    MOD_PARTS = (p0, p1, p2, p3)

    desc = re.search(r'<DataObject Name="" Type="WinCondition::OptionsUIDescriptor" Id="(\d+)"[^>]*>(.*?)\n\t\t\t</DataObject>', rdo, re.S)
    owner = desc.group(1)

    # Official Standard mode, same keys, order, defaults and base-game string ids
    # (read from winconditions/standard_mode in Data.sga and cardinal.en.ucs).
    win = [
        lambda s, ind: bool_opt("option_win_condition_conquest", True, 11162695, 11169855, s, ind),   # Landmarks
        lambda s, ind: bool_opt("option_win_condition_religious", True, 11162696, 11169856, s, ind),  # Sacred
        lambda s, ind: bool_opt("option_win_condition_wonder", True, 11162697, 11169857, s, ind),     # Wonder
        lambda s, ind: bool_opt("option_win_condition_regicide", False, 11261399, 11218487, s, ind),  # Dominion
    ]
    start = [
        lambda s, ind: bool_opt("option_score", False, 11217778, 11217780, s, ind, 11217781),         # Display Player Scores
        lambda s, ind: enum_opt("option_resources", [
            ("resources_standard", 11183007, 11183007, True), ("resources_high", 11183008, 11183008, False),
            ("resources_very_high", 11183009, 11184042, False), ("resources_max", 11217750, 11217751, False)],
            11162699, 11184041, s, ind),                                                              # Starting Resources
        lambda s, ind: enum_opt("option_start_age", [
            ("option_start_age_1", 11162701, 11183854, True), ("option_start_age_2", 11162702, 11183855, False),
            ("option_start_age_3", 11162703, 11183856, False), ("option_start_age_4", 11162704, 11183857, False)],
            11182993, 11184044, s, ind),                                                              # Starting Age
        lambda s, ind: enum_opt("option_fow", [
            ("option_fow_conceal", 11162705, 11183858, True), ("option_fow_explore", 11162706, 11183859, False),
            ("option_fow_reveal", 11162707, 11183860, False)],
            11183006, 11184045, s, ind),                                                              # Map State
        lambda s, ind: bool_opt("reveal_fow_on_elimination", False, 11217779, 11217782, s, ind, 11217782),  # Reveal On Elimination
        # Build Order Trainer's own option (strings in this mod's locdb, ids 100+)
        lambda s, ind: bool_opt("option_bot_start_paused", True, "Start Paused",
                                "Single player only: the match starts paused so you can pick your build order. Press Start on the panel to begin. Multiplayer matches start normally.",
                                s, ind),
    ]
    s1, x1 = section("section_inner_win_conditions", True, 11162694, owner, win, 5)
    s2, x2 = section("section_starting_conditions", False, 11162698, owner, start, 5)

    block = ('\n\t\t\t\t<DataProperty Name="m_optionSections" Type="Object">\n'
             f'\t\t\t\t\t<DataValue Name="WinCondition::OptionSectionUIDescriptor">{s1}</DataValue>\n'
             f'\t\t\t\t\t<DataValue Name="WinCondition::OptionSectionUIDescriptor">{s2}</DataValue>\n'
             + x1 + x2 + '\t\t\t\t</DataProperty>')
    new_rdo = rdo[:desc.start(2)] + block + rdo[desc.end(2):]
    RDO.write_text(new_rdo, encoding="utf-8")

    rows = [r for r in CSV.read_text(encoding="utf-8-sig").splitlines() if r.strip()]
    keep = [r for r in rows if not (r.split(",")[0].isdigit() and int(r.split(",")[0]) >= FIRST_ID)]
    for text, i in sorted(strings.items(), key=lambda kv: kv[1]):
        q = '"' + text.replace('"', '""') + '"' if ("," in text or '"' in text) else text
        keep.append(f"{i},,,Lobby option (generated),,,{q}")
    CSV.write_text("﻿" + "\n".join(keep) + "\n", encoding="utf-8")
    print(f"Options written to {RDO.name}; {len(strings)} strings (ids {FIRST_ID}-{FIRST_ID + len(strings) - 1})")


if __name__ == "__main__":
    main()
