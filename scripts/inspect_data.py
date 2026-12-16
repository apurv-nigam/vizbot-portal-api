"""
Inspect existing data to understand what we have before seeding jobs.
Run: python scripts/inspect_data.py
"""
import asyncio
import sys
sys.path.insert(0, ".")

from app.db import get_session_maker
from sqlalchemy import text


async def main():
    async with get_session_maker()() as db:

        # 1. Org
        print("=" * 60)
        print("ORGANIZATION")
        print("=" * 60)
        r = await db.execute(text("SELECT id, name FROM organizations"))
        for row in r.all():
            print(f"  {row[0]}  {row[1]}")

        # 2. Users and their org roles
        print("\n" + "=" * 60)
        print("USERS (org members)")
        print("=" * 60)
        r = await db.execute(text("""
            SELECT u.id, u.name, u.email, om.role
            FROM users u
            JOIN org_members om ON om.user_id = u.id
            ORDER BY om.role, u.name
        """))
        for row in r.all():
            print(f"  {row[0]}  {row[1] or '(no name)':20s}  {row[2]:35s}  org_role={row[3]}")

        # 3. Groups (hierarchy)
        print("\n" + "=" * 60)
        print("GROUPS (hierarchy)")
        print("=" * 60)
        r = await db.execute(text("""
            SELECT id, name, parent_id, category, is_project, manager_id
            FROM groups
            ORDER BY parent_id NULLS FIRST, name
        """))
        for row in r.all():
            indent = "  " if row[2] is None else "    "
            print(f"{indent}{row[0]}  {row[1]:30s}  parent={str(row[2])[:8] if row[2] else 'ROOT':8s}  cat={row[3] or '-':10s}  project={row[4]}  manager={str(row[5])[:8] if row[5] else '-'}")

        # 4. Group members
        print("\n" + "=" * 60)
        print("GROUP MEMBERS")
        print("=" * 60)
        r = await db.execute(text("""
            SELECT g.name as group_name, u.name as user_name, gm.role
            FROM group_members gm
            JOIN groups g ON g.id = gm.group_id
            JOIN users u ON u.id = gm.user_id
            ORDER BY g.name, gm.role, u.name
        """))
        for row in r.all():
            print(f"  {row[0]:30s}  {row[1] or '(no name)':20s}  role={row[2]}")

        # 5. Workflows
        print("\n" + "=" * 60)
        print("WORKFLOWS")
        print("=" * 60)
        r = await db.execute(text("""
            SELECT w.id, w.name, w.project_id, g.name as project_name,
                   (SELECT count(*) FROM jobs j WHERE j.workflow_id = w.id) as job_count
            FROM workflows w
            LEFT JOIN groups g ON g.id = w.project_id
            ORDER BY w.name
        """))
        for row in r.all():
            print(f"  {row[0]}  {row[1]:40s}  project={row[3] or 'org-level':15s}  jobs={row[4]}")

        # 6. Sites by group
        print("\n" + "=" * 60)
        print("SITES BY GROUP")
        print("=" * 60)
        r = await db.execute(text("""
            SELECT g.name as group_name, count(s.id) as site_count
            FROM sites s
            LEFT JOIN groups g ON g.id = s.group_id
            GROUP BY g.name
            ORDER BY g.name NULLS LAST
        """))
        for row in r.all():
            print(f"  {row[0] or 'UNASSIGNED':30s}  {row[1]} sites")

        # 7. Sites detail
        print("\n" + "=" * 60)
        print("SITES (first 10 per group)")
        print("=" * 60)
        r = await db.execute(text("""
            SELECT s.id, s.name, s.code, g.name as group_name, u.name as technician
            FROM sites s
            LEFT JOIN groups g ON g.id = s.group_id
            LEFT JOIN users u ON u.id = s.technician_id
            ORDER BY g.name, s.name
        """))
        current_group = None
        count = 0
        for row in r.all():
            group = row[3] or "UNASSIGNED"
            if group != current_group:
                current_group = group
                count = 0
                print(f"\n  [{group}]")
            count += 1
            if count <= 10:
                print(f"    {row[0]}  {row[1]:25s}  {row[2] or '-':8s}  tech={row[4] or '-'}")
            elif count == 11:
                print(f"    ... and more")

        # 8. Jobs summary
        print("\n" + "=" * 60)
        print("JOBS SUMMARY")
        print("=" * 60)
        r = await db.execute(text("""
            SELECT status, count(*) FROM jobs GROUP BY status ORDER BY status
        """))
        for row in r.all():
            print(f"  {row[0]:15s}  {row[1]} jobs")

        r = await db.execute(text("SELECT count(*) FROM jobs"))
        print(f"\n  Total: {r.scalar()} jobs")

        # 9. Jobs detail
        print("\n" + "=" * 60)
        print("JOBS (all)")
        print("=" * 60)
        r = await db.execute(text("""
            SELECT j.id, j.title, j.status, j.due_date,
                   s.name as site_name, g.name as group_name,
                   w.name as workflow_name, u.name as assignee
            FROM jobs j
            LEFT JOIN sites s ON s.id = j.site_id
            LEFT JOIN groups g ON g.id = s.group_id
            LEFT JOIN workflows w ON w.id = j.workflow_id
            LEFT JOIN users u ON u.id = j.assigned_to
            ORDER BY j.created_at DESC
        """))
        for row in r.all():
            print(f"  {str(row[0])[:8]}  {row[1][:40]:40s}  {row[2]:12s}  due={str(row[3])[:10] if row[3] else '-':10s}  site={row[4] or '-':15s}  group={row[5] or '-':20s}  wf={row[6] or '-':30s}  assignee={row[7] or '-'}")


asyncio.run(main())
