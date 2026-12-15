#!/usr/bin/env python3
"""Consistency check for the Shop.Data EF Core project (stands in for a build here).

Checks that entity classes, the model snapshot, the DbContext, migrations and
services agree with each other. Exit code 0 means consistent.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "Shop.Data"
LINQ = {"Find", "Where", "Sum", "FirstOrDefault", "Select", "Any", "Count", "ToList", "Set"}
errors = []

for f in ROOT.rglob("*.cs"):
    if re.search(r"^(<<<<<<<|=======|>>>>>>>)", f.read_text(), re.M):
        errors.append(f"{f.relative_to(ROOT)}: conflict markers")

models = {}
for f in sorted((ROOT / "Models").glob("*.cs")):
    text = f.read_text()
    cls = re.search(r"public class (\w+)", text).group(1)
    props = re.findall(r"public ([\w<>?\[\]]+) (\w+) \{ get; set; \}", text)
    if len({n for _, n in props}) != len(props):
        errors.append(f"{cls}: duplicate property")
    models[cls] = props

names = set(models)
scalars = {c: [n for t, n in p if t.rstrip("?") not in names and not t.startswith("List<")] for c, p in models.items()}
navs = {c: [n for t, n in p if t.rstrip("?") in names or t.startswith("List<")] for c, p in models.items()}

snap = (ROOT / "Migrations" / "AppDbContextModelSnapshot.cs").read_text()
blocks = re.findall(r'modelBuilder\.Entity\("Shop\.Data\.Models\.(\w+)", b =>\s*\{(.*?)\n            \}\);', snap, re.S)
snap_props, snap_navs = {}, {}
for ent, body in blocks:
    snap_props.setdefault(ent, []).extend(re.findall(r'b\.Property<[\w?]+>\("(\w+)"\)', body))
    snap_navs.setdefault(ent, []).extend(re.findall(r'b\.Navigation\("(\w+)"\)', body))
    for nav, inverse in re.findall(r'b\.HasOne\("Shop\.Data\.Models\.\w+", "(\w+)"\)\s*\.WithMany\("(\w+)"\)', body):
        snap_navs.setdefault(ent, []).append(nav)

for cls in models:
    if cls not in snap_props:
        errors.append(f"snapshot: missing entity {cls}")
        continue
    got = snap_props[cls]
    if sorted(got) != sorted(scalars[cls]):
        errors.append(f"snapshot: {cls} properties {sorted(got)} != model {sorted(scalars[cls])}")
    if len(got) != len(set(got)):
        errors.append(f"snapshot: {cls} has duplicate properties")
    if got and (got[0] != "Id" or got[1:] != sorted(got[1:])):
        errors.append(f"snapshot: {cls} properties must be Id first, then alphabetical: {got}")
    for nav in navs[cls]:
        if nav not in snap_navs.get(cls, []):
            errors.append(f"snapshot: {cls} navigation {nav} missing")
for ent in snap_props:
    if ent not in models:
        errors.append(f"snapshot: entity {ent} has no model class")
order = [e for e, body in blocks if "b.Property<" in body]
if order != sorted(order):
    errors.append(f"snapshot: entities must be in alphabetical order: {order}")

ctx = (ROOT / "AppDbContext.cs").read_text()
dbsets = re.findall(r"public DbSet<(\w+)> (\w+) =>", ctx)
if sorted(t for t, _ in dbsets) != sorted(models):
    errors.append(f"AppDbContext: DbSets {dbsets} do not match models {sorted(models)}")

ids = []
for f in sorted((ROOT / "Migrations").glob("*.cs")):
    m = re.match(r"(\d{14})_(\w+)\.cs$", f.name)
    if not m or f.name.endswith(".Designer.cs"):
        continue
    mid, name = f"{m.group(1)}_{m.group(2)}", m.group(2)
    ids.append(mid)
    designer = f.with_name(f"{mid}.Designer.cs")
    if not designer.exists():
        errors.append(f"migration {mid}: missing Designer file")
    elif f'[Migration("{mid}")]' not in designer.read_text() or f"partial class {name}" not in designer.read_text():
        errors.append(f"migration {mid}: Designer does not match")
    if f"public partial class {name} : Migration" not in f.read_text():
        errors.append(f"migration {mid}: class name does not match file")
if len(ids) != len(set(ids)):
    errors.append("duplicate migration ids")

known = {n for p in models.values() for _, n in p} | {n for _, n in dbsets} | LINQ
for f in sorted((ROOT / "Services").glob("*.cs")):
    for chain in re.findall(r"\b[a-z]\w*((?:\.[A-Z]\w*)+)", f.read_text()):
        for member in chain.strip(".").split("."):
            if member not in known:
                errors.append(f"{f.name}: unknown member {member}")

for e in errors:
    print(e)
print("model check: " + ("OK" if not errors else f"{len(errors)} problem(s)"))
sys.exit(1 if errors else 0)
