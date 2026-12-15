#!/bin/bash
# The RenameColumn call split over lines: must pass.
python3 - <<'PY'
p = "Shop.Data/Migrations/20261105101500_RenameNameAddEmail.cs"
s = open(p).read()
s = s.replace('RenameColumn(name: "Name", table: "Customers", newName: "FullName");',
              'RenameColumn(\n            name: "Name",\n            table: "Customers",\n            newName: "FullName");')
open(p, "w").write(s)
PY
