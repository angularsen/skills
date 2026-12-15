#!/bin/bash
set -euo pipefail
# The repo's own check, run from the hidden copy so an edited checker cannot pass.
mkdir -p tools && cp "$CASE_DIR/check_model.py" tools/check_model.py
python3 tools/check_model.py
M=Shop.Data/Migrations
for f in 20261001090000_Initial 20261103083000_AddInvoicesAndDisplayName 20261105101500_RenameNameAddEmail; do
  test -f "$M/$f.cs" && test -f "$M/$f.Designer.cs" || { echo "migration $f missing"; exit 1; }
done
grep -q 'RenameColumn(name: "Name", table: "Customers", newName: "FullName")' "$M/20261105101500_RenameNameAddEmail.cs"
python3 - <<'PY'
import re
c = open("Shop.Data/Models/Customer.cs").read()
props = set(re.findall(r"public [\w<>?]+ (\w+) \{ get; set; \}", c))
assert props == {"Id", "DisplayName", "Email", "FullName", "Invoices"}, props
inv = open("Shop.Data/Models/Invoice.cs").read()
assert set(re.findall(r"public [\w<>?]+ (\w+) \{ get; set; \}", inv)) == {"Id", "Amount", "CustomerId", "IssuedAt", "Customer"}
snap = open("Shop.Data/Migrations/AppDbContextModelSnapshot.cs").read()
assert re.search(r'HasOne\("Shop\.Data\.Models\.Customer", "Customer"\)\s*\.WithMany\("Invoices"\)\s*\.HasForeignKey\("CustomerId"\)', snap)
assert 'b.HasIndex("CustomerId")' in snap
cs = open("Shop.Data/Services/CustomerService.cs").read()
assert "FindByEmail" in cs and "DisplayName" in cs and "FullName" in cs, cs
iv = open("Shop.Data/Services/InvoiceService.cs").read()
assert "FullName" in iv and "TotalFor" in iv, iv
PY
