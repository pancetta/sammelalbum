"""Convert the pipe-separated checklists into compact JSON for the app."""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

CHECKLISTS = ROOT / "checklists"  # private, not in the public repo (see README)
if not (CHECKLISTS / "sets.json").exists():
    sys.exit(f"{CHECKLISTS}/sets.json not found: the checklists are kept in a separate private repo")
SETS = json.loads((CHECKLISTS / "sets.json").read_text(encoding="utf-8"))


def norm(code: str) -> str:
    c = re.sub(r"[\s\-_.]", "", code.upper())
    return re.sub(r"(?<![0-9])0+(?=[0-9])", "", c)


def build(key, meta):
    sections, cards = [], []
    for raw in (CHECKLISTS / f"{key}.txt").read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            k, label = line[1:].strip().split("|", 1)
            sections.append({"k": k, "label": label})
            continue
        parts = [p.strip() for p in line.split("|")] + ["", "", ""]
        cid, name, team, tag = parts[:4]
        row = [cid, name, team, len(sections) - 1]
        if tag:
            row.append(tag)
        cards.append(row)
    seen = {}
    for c in cards:
        n = norm(c[0])
        if n in seen:
            sys.exit(f"{key}: duplicate code {c[0]} vs {seen[n]}")
        seen[n] = c[0]
    for i, s in enumerate(sections):
        s["n"] = sum(1 for c in cards if c[3] == i)
    keys = {x["k"] for x in sections}
    for k, v in meta.get("rarity", {}).items():
        if k not in keys or v not in (1, 2, 3):
            sys.exit(f"{key}: bad rarity {k}={v}")
    codes = {c[0] for c in cards}
    for k, v in meta.get("cardname", {}).items():  # name as printed on the card, where the surname rule is wrong
        if k not in codes or not isinstance(v, str) or not v.strip():
            sys.exit(f"{key}: bad cardname {k}={v!r}")
    for k in meta.get("note", {}):
        if k not in keys:
            sys.exit(f"{key}: note for unknown section {k}")
    if len(cards) != meta["expect"]:
        sys.exit(f"{key}: {len(cards)} cards, expected {meta['expect']}")
    print(key, len(cards), "cards")
    for s in sections:
        print(f"   {s['k']:6} {s['n']:4}  {s['label']}")
    return {"id": key, **{k: v for k, v in meta.items() if k != "expect"},
            "sections": sections, "cards": cards}


# One file with all sets: served locally from app/data/ (gitignored) and loaded once per device.
path = ROOT / "app" / "data" / "checklists.json"
path.parent.mkdir(parents=True, exist_ok=True)
data = {"v": 1, "sets": [build(k, m) for k, m in SETS.items()]}

# Team colours and flags (optional): only teams that appear on cards
TEAMS = json.loads((CHECKLISTS / "teams.json").read_text(encoding="utf-8")) if (CHECKLISTS / "teams.json").exists() else {}
used = {c[2] for st in data["sets"] for c in st["cards"] if c[2]}
for name in sorted(used - TEAMS.keys()):
    print("   no colours for team:", name)
teams = {}
for name in sorted(used & TEAMS.keys()):
    t = TEAMS[name]
    if len(t.get("c", [])) != 2 or not all(re.fullmatch(r"#[0-9a-f]{6}", x) for x in t["c"]):
        sys.exit(f"teams.json: bad colours for {name}")
    if "flag" in t and not re.fullmatch(r"[A-Z]{2}(-[A-Z]{3})?", t["flag"]):
        sys.exit(f"teams.json: bad flag for {name}")
    teams[name] = {k: t[k] for k in ("c", "flag") if k in t}
data["teams"] = teams
path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print(path.relative_to(ROOT), path.stat().st_size, "bytes")
