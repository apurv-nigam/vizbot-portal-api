"""Import the AESL colocation inventory sheet into asset_types and site_assets.

Reads Sheet1 of the inventory workbook, matches each row to a site already in the
database, and records what equipment the site has. Also fills the site's address
and remarks. Tenancy, site type, tower number and coordinates are left as they are.

    venv/bin/python scripts/import_site_inventory.py <workbook.xlsx>            # dry run: prints the plan, writes nothing
    venv/bin/python scripts/import_site_inventory.py <workbook.xlsx> --apply    # writes, in one transaction

Run the c7a91e42d5b8 migration before --apply. Running --apply again replaces the
inventory of the matched sites with what the sheet says.
"""
import asyncio
import re
import sys
from collections import Counter
from uuid import uuid4

import asyncpg
import openpyxl
from dotenv import dotenv_values

# Sheet1 columns (0-based). The header spans rows 1-3; data starts at row 4.
COL = dict(state=1, district=2, name=3, code=4, site_type=5, address=6, dg=10, ps_delta=11, ps_intelux=12,
           rm=13, battery=14, rack_n=15, rack_make=16, ac_cap=17, ac_n=18, ac_make=19, cabinet=20, remarks=28)

MAKES = {"startronix": "Startronix", "infokool": "Infokool", "infokkol": "Infokool", "delta": "Delta", "intelux": "Intelux"}


def clean(v):
    """Cell text without non-breaking spaces or stray whitespace; None for empty, '-' or '0'."""
    if v is None:
        return None
    s = re.sub(r"\s+", " ", str(v).replace("\xa0", " ")).strip()
    return None if s in ("", "-", "0") else s


def count(v):
    s = clean(v)
    return int(float(s)) if s else 0


def norm_code(code):
    return re.sub(r"[^A-Z0-9]", "", (code or "").upper())


def read_sheet(path):
    ws = openpyxl.load_workbook(path, data_only=True)["Sheet1"]
    rows = []
    for r in ws.iter_rows(min_row=4, values_only=True):
        if not clean(r[0]) or str(r[0]).strip().upper() == "TOTAL" or not clean(r[COL["name"]]):
            continue
        rows.append(r)
    return rows


def assets_for(row, flags):
    """[(category, make, capacity, unit, quantity)] for one sheet row. Appends anything unclear to flags."""
    g = lambda k: row[COL[k]]
    label = f"{clean(g('name'))} ({clean(g('code'))})"
    out = []

    m = re.match(r"(\d+(?:\.\d+)?)\s*KVA", clean(g("dg")) or "", re.I)
    if m:
        out.append(("DG set", None, float(m.group(1)), "kVA", 1))
    elif clean(g("dg")):
        flags.append(f"{label}: DG rating '{g('dg')}' not understood, skipped")

    delta, intelux = count(g("ps_delta")), count(g("ps_intelux"))
    for make, n in (("Delta", delta), ("Intelux", intelux)):
        if n:
            out.append(("Power system (SPS + SMPS)", make, None, None, n))
    # The sheet gives no make for rectifier modules; they belong to the site's power system.
    if count(g("rm")):
        if bool(delta) != bool(intelux):
            out.append(("Rectifier module", "Delta" if delta else "Intelux", None, None, count(g("rm"))))
        else:
            flags.append(f"{label}: {count(g('rm'))} rectifier modules but no single power system make, skipped")

    if count(g("battery")):
        out.append(("Li-ion battery", None, 100.0, "Ah", count(g("battery"))))

    if count(g("rack_n")):
        raw = clean(g("rack_make")) or ""
        make = MAKES.get(raw.lower())
        if make:
            out.append(("Telecom rack", make, None, None, count(g("rack_n"))))
        else:
            flags.append(f"{label}: {count(g('rack_n'))} telecom racks with make '{raw}', not imported (needs a decision)")

    if count(g("ac_n")):
        cap = re.match(r"(\d+(?:\.\d+)?)\s*TR", clean(g("ac_cap")) or "", re.I)
        make = MAKES.get((clean(g("ac_make")) or "").lower())
        if cap and make:
            out.append(("Indoor AC", make, float(cap.group(1)), "TR", count(g("ac_n"))))
        else:
            flags.append(f"{label}: indoor AC '{g('ac_cap')}' / '{g('ac_make')}' not understood, skipped")

    if count(g("cabinet")):
        out.append(("Battery cabinet", None, None, None, count(g("cabinet"))))
    return out


def type_label(t):
    cat, make, cap, unit = t
    return ", ".join(x for x in (cat, make, f"{cap:g} {unit}" if cap is not None else None) if x)


async def main(path, apply):
    url = re.sub(r"^postgresql\+\w+://", "postgresql://", dotenv_values(".env")["DATABASE_URL"]).split("?")[0]
    conn = await asyncpg.connect(url, ssl="require")
    rows = read_sheet(path)
    flags = []

    # The sites of this sheet all belong to one organization: find it from the first row.
    first = rows[0]
    org_id = await conn.fetchval("select org_id from sites where lower(name)=lower($1) and code=$2",
                                 clean(first[COL["name"]]), clean(first[COL["code"]]))
    if not org_id:
        sys.exit("Could not find the first sheet row among the sites; nothing done.")
    sites = await conn.fetch("select id, name, code from sites where org_id=$1", org_id)
    by_name = {s["name"].lower(): s for s in sites}
    by_code = Counter(norm_code(s["code"]) for s in sites)
    sheet_codes = Counter(norm_code(clean(r[COL["code"]])) for r in rows)
    sheet_addresses = Counter(clean(r[COL["address"]]) for r in rows)

    plan = []  # (site, address, remarks, assets)
    for r in rows:
        name, code = clean(r[COL["name"]]), clean(r[COL["code"]])
        site = by_name.get(name.lower())
        if not site and sheet_codes[norm_code(code)] == 1 and by_code[norm_code(code)] == 1:
            site = next(s for s in sites if norm_code(s["code"]) == norm_code(code))
            flags.append(f"{name} ({code}): matched by tower number to site '{site['name']}'")
        if not site:
            flags.append(f"{name} ({code}): no matching site in the database, row skipped")
            continue
        if norm_code(site["code"]) != norm_code(code):
            flags.append(f"{name}: sheet says {code}, database says {site['code']} (tower number left unchanged)")
        address = clean(r[COL["address"]])
        if address and sheet_addresses[address] > 1 and r is not next(x for x in rows if clean(x[COL["address"]]) == address):
            flags.append(f"{name} ({code}): address is a copy of another row's, not imported")
            address = None
        plan.append((site, address, clean(r[COL["remarks"]]), assets_for(r, flags)))

    types = sorted({a[:4] for _, _, _, assets in plan for a in assets}, key=lambda t: (t[0], t[1] or "", t[2] or 0))
    totals = Counter()
    for _, _, _, assets in plan:
        for a in assets:
            totals[a[:4]] += a[4]

    print(f"Sheet rows: {len(rows)}   matched to sites: {len(plan)}   asset types: {len(types)}   "
          f"site_assets rows: {sum(len(a) for *_, a in plan)}")
    print("\nAsset types and total quantity across sites")
    for t in types:
        print(f"  {totals[t]:>4}  {type_label(t)}")
    print("\nPer site")
    for site, address, remarks, assets in plan:
        print(f"  {site['name']} ({site['code']}): " + "; ".join(f"{a[4]} x {type_label(a[:4])}" for a in assets))
        print(f"      address: {address or '-'}" + (f"\n      remarks: {remarks}" if remarks else ""))
    print("\nNeeds attention" if flags else "\nNothing flagged")
    for f in flags:
        print("  - " + f)

    if not apply:
        print("\nDry run: nothing was written. Add --apply to write.")
        await conn.close()
        return

    async with conn.transaction():
        type_ids = {}
        for t in types:
            cat, make, cap, unit = t
            tid = await conn.fetchval(
                "select id from asset_types where org_id=$1 and category=$2 and coalesce(make,'')=coalesce($3,'') "
                "and coalesce(capacity,-1)=coalesce($4::numeric,-1) and coalesce(unit,'')=coalesce($5,'')",
                org_id, cat, make, cap, unit)
            if not tid:
                tid = uuid4()
                await conn.execute("insert into asset_types (id, org_id, category, make, capacity, unit) values ($1,$2,$3,$4,$5,$6)",
                                   tid, org_id, cat, make, cap, unit)
            type_ids[t] = tid
        for site, address, remarks, assets in plan:
            await conn.execute("update sites set address=coalesce($2, address), remarks=coalesce($3, remarks), updated_at=now() where id=$1",
                               site["id"], address, remarks)
            await conn.execute("delete from site_assets where site_id=$1", site["id"])
            for a in assets:
                await conn.execute("insert into site_assets (id, site_id, asset_type_id, quantity) values ($1,$2,$3,$4)",
                                   uuid4(), site["id"], type_ids[a[:4]], a[4])
    print(f"\nWritten: {await conn.fetchval('select count(*) from asset_types where org_id=$1', org_id)} asset types, "
          f"{await conn.fetchval('select count(*) from site_assets')} site_assets rows.")
    await conn.close()


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--apply"]
    if len(args) != 1:
        sys.exit(__doc__)
    asyncio.run(main(args[0], "--apply" in sys.argv))
