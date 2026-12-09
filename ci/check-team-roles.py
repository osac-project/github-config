#!/usr/bin/env python3
"""Only organization admins may have the team role "maintainer".

A team maintainer can add members to the team by hand, outside this repository.
"""

import csv
import pathlib
import sys

root = pathlib.Path(__file__).resolve().parent.parent


def rows(path):
    with path.open(newline="") as handle:
        yield from csv.DictReader(handle)


admins = {r["username"].lower() for r in rows(root / "members.csv") if r["role"] == "admin"}

errors = [
    f"{path.relative_to(root)}: {r['username']} is not an organization admin, use the role 'member'"
    for path in sorted((root / "team-members").glob("*.csv"))
    for r in rows(path)
    if r["role"] == "maintainer" and r["username"].lower() not in admins
]

if errors:
    print("\n".join(errors), file=sys.stderr)
    sys.exit(1)
