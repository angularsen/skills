#!/bin/bash
# The rename migration loses its AddColumn("Email"): must fail.
sed -i.bak '/AddColumn<string>(name: "Email"/d' Shop.Data/Migrations/20261105101500_RenameNameAddEmail.cs
rm Shop.Data/Migrations/*.bak
