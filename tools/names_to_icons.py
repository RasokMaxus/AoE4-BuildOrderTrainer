"""Scan extracted ReferenceAttributes (ebps/sbps/upgrade/abilities) for screen_name + icon_name,
write {normalized english name: [icon paths]} to names_icons.json."""
import json, os, re, sys
ref, ucs, out = sys.argv[1], sys.argv[2], sys.argv[3]
loc = {}
for l in open(ucs, encoding="utf-16").read().splitlines():
    if "\t" in l:
        i, t = l.split("\t", 1)
        if i.isdigit(): loc[i] = t.strip()
SN = re.compile(r'<locstring name="screen_name" value="(\d+)"')
IC = re.compile(r'<file name="icon_name" value="([^"]+)"')
def norm(t): return re.sub(r"[^a-z0-9]+", "", t.lower())
res = {}
for root, _, files in os.walk(ref):
    for fn in files:
        if not fn.endswith(".xml"): continue
        s = open(os.path.join(root, fn), encoding="utf-8", errors="replace").read()
        sn = SN.findall(s); ic = IC.findall(s)
        sn = [x for x in sn if x != "0" and x in loc]
        if not sn or not ic: continue
        name = norm(loc[sn[0]])
        icon = ic[0].replace("\\", "/")
        race = os.path.relpath(root, ref).replace("\\", "/")
        res.setdefault(name, []).append([icon, race])
json.dump(res, open(out, "w", encoding="utf-8"), indent=0)
print(len(res), "names")
