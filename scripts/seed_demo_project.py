"""
Seed a "Demo Project" with realistic data for visualization and demos.

Creates under the existing ZRC org:
- 1 project group with 3 child zone groups
- 40 sites across the zones
- 3 workflow templates
- ~200 jobs with mixed statuses and mock submissions

Run: python scripts/seed_demo_project.py
Cleanup: python scripts/seed_demo_project.py --cleanup
Dry run: python scripts/seed_demo_project.py --dry-run
"""
import asyncio
import random
import sys
from datetime import datetime, timedelta
from uuid import UUID, uuid4

sys.path.insert(0, ".")

from sqlalchemy import select, text
from app.db import get_session_maker
from app.workflows.models import Workflow, Job, Site
from app.groups.models import Group, GroupMember
from app.users.models import OrgMember

# ===== CONFIG =====

DEMO_PROJECT_NAME = "Demo Project [SEED]"
SEED_TAG = "[SEED]"

ZONES = [
    {"name": "Zone Alpha - North", "category": "Zone", "sites": [
        ("Delhi Tower-1", "DT-001", "Delhi", "New Delhi", 28.6139, 77.2090, "Outdoor (OD)"),
        ("Delhi Tower-2", "DT-002", "Delhi", "New Delhi", 28.6280, 77.2180, "Indoor (ID)"),
        ("Gurgaon Central", "DT-003", "Haryana", "Gurgaon", 28.4595, 77.0266, "Outdoor (OD)"),
        ("Noida Hub", "DT-004", "Uttar Pradesh", "Gautam Budh Nagar", 28.5355, 77.3910, "Outdoor (OD)"),
        ("Faridabad Station", "DT-005", "Haryana", "Faridabad", 28.4089, 77.3178, "Outdoor (OD)"),
        ("Ghaziabad Tower", "DT-006", "Uttar Pradesh", "Ghaziabad", 28.6692, 77.4538, "Indoor (ID)"),
        ("Rohtak Junction", "DT-007", "Haryana", "Rohtak", 28.8955, 76.5796, "Outdoor (OD)"),
        ("Meerut Central", "DT-008", "Uttar Pradesh", "Meerut", 28.9845, 77.7064, "Outdoor (OD)"),
        ("Panipat Tower", "DT-009", "Haryana", "Panipat", 29.3909, 76.9635, "Outdoor (OD)"),
        ("Karnal Hub", "DT-010", "Haryana", "Karnal", 29.6857, 76.9905, "Indoor (ID)"),
        ("Ambala Tower", "DT-011", "Haryana", "Ambala", 30.3782, 76.7767, "Outdoor (OD)"),
        ("Sonipat Station", "DT-012", "Haryana", "Sonipat", 28.9931, 77.0151, "Outdoor (OD)"),
        ("Mathura Hub", "DT-013", "Uttar Pradesh", "Mathura", 27.4924, 77.6737, "Outdoor (OD)"),
        ("Aligarh Tower", "DT-014", "Uttar Pradesh", "Aligarh", 27.8974, 78.0880, "Indoor (ID)"),
        ("Agra Central", "DT-015", "Uttar Pradesh", "Agra", 27.1767, 78.0081, "Outdoor (OD)"),
    ]},
    {"name": "Zone Beta - West", "category": "Zone", "sites": [
        ("Mumbai Tower-1", "MT-001", "Maharashtra", "Mumbai", 19.0760, 72.8777, "Indoor (ID)"),
        ("Mumbai Tower-2", "MT-002", "Maharashtra", "Mumbai", 19.0176, 72.8562, "Outdoor (OD)"),
        ("Pune Central", "MT-003", "Maharashtra", "Pune", 18.5204, 73.8567, "Outdoor (OD)"),
        ("Nashik Hub", "MT-004", "Maharashtra", "Nashik", 20.0063, 73.7900, "Outdoor (OD)"),
        ("Thane Tower", "MT-005", "Maharashtra", "Thane", 19.2183, 72.9781, "Indoor (ID)"),
        ("Navi Mumbai", "MT-006", "Maharashtra", "Raigad", 19.0330, 73.0297, "Outdoor (OD)"),
        ("Aurangabad Hub", "MT-007", "Maharashtra", "Aurangabad", 19.8762, 75.3433, "Outdoor (OD)"),
        ("Nagpur Central", "MT-008", "Maharashtra", "Nagpur", 21.1458, 79.0882, "Outdoor (OD)"),
        ("Kolhapur Station", "MT-009", "Maharashtra", "Kolhapur", 16.7050, 74.2433, "Outdoor (OD)"),
        ("Solapur Tower", "MT-010", "Maharashtra", "Solapur", 17.6599, 75.9064, "Indoor (ID)"),
        ("Surat Hub", "MT-011", "Gujarat", "Surat", 21.1702, 72.8311, "Outdoor (OD)"),
        ("Ahmedabad Tower", "MT-012", "Gujarat", "Ahmedabad", 23.0225, 72.5714, "Outdoor (OD)"),
        ("Vadodara Central", "MT-013", "Gujarat", "Vadodara", 22.3072, 73.1812, "Outdoor (OD)"),
        ("Rajkot Hub", "MT-014", "Gujarat", "Rajkot", 22.3039, 70.8022, "Indoor (ID)"),
        ("Bhavnagar Station", "MT-015", "Gujarat", "Bhavnagar", 21.7645, 72.1519, "Outdoor (OD)"),
    ]},
    {"name": "Zone Gamma - South", "category": "Zone", "sites": [
        ("Chennai Tower-1", "CH-001", "Tamil Nadu", "Chennai", 13.0827, 80.2707, "Outdoor (OD)"),
        ("Chennai Tower-2", "CH-002", "Tamil Nadu", "Chennai", 13.0674, 80.2376, "Indoor (ID)"),
        ("Coimbatore Hub", "CH-003", "Tamil Nadu", "Coimbatore", 11.0168, 76.9558, "Outdoor (OD)"),
        ("Madurai Central", "CH-004", "Tamil Nadu", "Madurai", 9.9252, 78.1198, "Outdoor (OD)"),
        ("Salem Tower", "CH-005", "Tamil Nadu", "Salem", 11.6643, 78.1460, "Outdoor (OD)"),
        ("Bangalore Tower-1", "BG-001", "Karnataka", "Bangalore", 12.9716, 77.5946, "Indoor (ID)"),
        ("Bangalore Tower-2", "BG-002", "Karnataka", "Bangalore", 12.9352, 77.6245, "Outdoor (OD)"),
        ("Mysore Hub", "BG-003", "Karnataka", "Mysore", 12.2958, 76.6394, "Outdoor (OD)"),
        ("Hubli Station", "BG-004", "Karnataka", "Dharwad", 15.3647, 75.1240, "Outdoor (OD)"),
        ("Mangalore Tower", "BG-005", "Karnataka", "Dakshina Kannada", 12.9141, 74.8560, "Indoor (ID)"),
    ]},
]

WORKFLOW_DEFS = [
    {
        "name": "Preventive Maintenance [SEED]",
        "description": "Monthly preventive maintenance inspection for tower sites",
        "capture_config": {
            "layout": "multi_page",
            "tasks": [
                {"id": "task_site", "name": "Site Condition", "icon": "🏗️", "description": "Overall site cleanliness", "fields": [
                    {"id": "f_site_photo", "label": "Site Photo", "type": "image", "required": True},
                    {"id": "f_vegetation", "label": "Vegetation", "type": "single_select", "required": True, "options": ["Clean", "Not Clean"]},
                    {"id": "f_waste", "label": "Waste Material", "type": "single_select", "required": True, "options": ["Ok", "Not Ok"]},
                ]},
                {"id": "task_power", "name": "Power Systems", "icon": "⚡", "description": "SPS and power readings", "fields": [
                    {"id": "f_power_photo", "label": "Power Panel Photo", "type": "image", "required": True},
                    {"id": "f_input_v", "label": "Input Voltage", "type": "number", "required": True},
                    {"id": "f_output_v", "label": "Output Voltage", "type": "number", "required": True},
                    {"id": "f_frequency", "label": "Frequency (Hz)", "type": "number", "required": True},
                ]},
                {"id": "task_dg", "name": "DG Inspection", "icon": "🏭", "description": "Diesel generator check", "fields": [
                    {"id": "f_dg_photo", "label": "DG Photo", "type": "image", "required": True},
                    {"id": "f_battery_v", "label": "Battery Voltage", "type": "number", "required": True},
                    {"id": "f_fuel_level", "label": "Fuel Level (L)", "type": "number", "required": True},
                    {"id": "f_oil_status", "label": "Lube Oil", "type": "single_select", "required": True, "options": ["Good", "Low", "Critical"]},
                ]},
                {"id": "task_obs", "name": "Observations", "icon": "📝", "description": "Any issues", "fields": [
                    {"id": "f_obs_photo", "label": "Photo", "type": "image", "required": False},
                    {"id": "f_notes", "label": "Notes", "type": "text", "required": False},
                ]},
            ],
        },
    },
    {
        "name": "Battery Health Check [SEED]",
        "description": "Quarterly battery bank assessment",
        "capture_config": {
            "layout": "multi_page",
            "tasks": [
                {"id": "task_bank", "name": "Battery Bank", "icon": "🔋", "fields": [
                    {"id": "f_bank_photo", "label": "Battery Photo", "type": "image", "required": True},
                    {"id": "f_bank_v", "label": "Bank Voltage", "type": "number", "required": True},
                    {"id": "f_electrolyte", "label": "Electrolyte Level", "type": "single_select", "required": True, "options": ["Ok", "Low", "Critical"]},
                ]},
                {"id": "task_charger", "name": "Charger Status", "icon": "⚡", "fields": [
                    {"id": "f_float_v", "label": "Float Voltage", "type": "number", "required": True},
                    {"id": "f_boost_v", "label": "Boost Voltage", "type": "number", "required": True},
                ]},
                {"id": "task_recommend", "name": "Recommendations", "icon": "📝", "fields": [
                    {"id": "f_replace", "label": "Replacement Needed", "type": "single_select", "required": True, "options": ["Yes", "No"]},
                    {"id": "f_rec_notes", "label": "Notes", "type": "text", "required": False},
                ]},
            ],
        },
    },
    {
        "name": "Emergency Inspection [SEED]",
        "description": "Rapid damage assessment after outages",
        "capture_config": {
            "layout": "single_page",
            "tasks": [
                {"id": "task_damage", "name": "Damage Assessment", "icon": "⚠️", "fields": [
                    {"id": "f_dmg_photo1", "label": "Damage Photo 1", "type": "image", "required": True},
                    {"id": "f_dmg_photo2", "label": "Damage Photo 2", "type": "image", "required": False},
                    {"id": "f_severity", "label": "Severity", "type": "single_select", "required": True, "options": ["Minor", "Moderate", "Severe", "Critical"]},
                    {"id": "f_dmg_desc", "label": "Description", "type": "text", "required": True},
                ]},
                {"id": "task_action", "name": "Actions Taken", "icon": "🔧", "fields": [
                    {"id": "f_action_photo", "label": "Action Photo", "type": "image", "required": True},
                    {"id": "f_actions", "label": "Actions Taken", "type": "text", "required": True},
                    {"id": "f_escalate", "label": "Escalation Required", "type": "single_select", "required": True, "options": ["Yes", "No"]},
                ]},
            ],
        },
    },
]

# Status distribution by how recent the month is
# oldest months = mostly reviewed, recent months = mixed
def get_status_distribution(months_ago: int) -> dict:
    if months_ago >= 12:
        return {"reviewed": 90, "submitted": 5, "in_progress": 0, "pending": 0, "rework": 5}
    elif months_ago >= 6:
        return {"reviewed": 80, "submitted": 8, "in_progress": 2, "pending": 0, "rework": 10}
    elif months_ago >= 3:
        return {"reviewed": 60, "submitted": 15, "in_progress": 10, "pending": 5, "rework": 10}
    elif months_ago == 2:
        return {"reviewed": 40, "submitted": 25, "in_progress": 15, "pending": 10, "rework": 10}
    else:  # current month
        return {"reviewed": 10, "submitted": 20, "in_progress": 25, "pending": 35, "rework": 10}

REWORK_COMMENTS_POOL = [
    {"task_site": "Site photos are too dark, please retake during daylight"},
    {"task_power": "Voltage readings seem incorrect, please verify with calibrated meter"},
    {"task_dg": "DG photos are blurry, please retake clearly showing the meter"},
    {"task_bank": "Battery terminals not visible in photo, retake close-up"},
    {"task_damage": "Damage description is too vague, please provide specific details"},
]


# ===== HELPER FUNCTIONS =====

def pick_status(months_ago: int) -> str:
    """Pick a random status based on how old the job is."""
    dist = get_status_distribution(months_ago)
    choices = []
    for s, weight in dist.items():
        if s == "rework":
            choices.extend(["in_progress"] * weight)
        else:
            choices.extend([s] * weight)
    return random.choice(choices)


def generate_submission(workflow_def: dict) -> dict:
    """Generate mock submission data matching a workflow's capture_config."""
    submissions = {}
    for task in workflow_def["capture_config"]["tasks"]:
        task_data = {}
        for field in task.get("fields", []):
            fid = field["id"]
            ftype = field["type"]
            if ftype == "image":
                task_data[fid] = [f"projects/demo/images/{uuid4()}/photo.jpg"]
            elif ftype == "number":
                if "voltage" in fid.lower() or "_v" in fid:
                    task_data[fid] = round(random.uniform(220, 250), 1)
                elif "frequency" in fid.lower():
                    task_data[fid] = round(random.uniform(49.5, 50.5), 1)
                elif "fuel" in fid.lower():
                    task_data[fid] = round(random.uniform(50, 300), 1)
                elif "battery" in fid.lower() or "bank" in fid.lower():
                    task_data[fid] = round(random.uniform(48, 54), 1)
                else:
                    task_data[fid] = round(random.uniform(10, 500), 1)
            elif ftype == "single_select":
                task_data[fid] = random.choice(field.get("options", ["Ok"]))
            elif ftype == "text":
                task_data[fid] = random.choice([
                    "All good, no issues observed",
                    "Minor wear noticed, monitoring",
                    "Needs attention next visit",
                    "Replaced damaged component",
                    "",
                ])
            elif ftype == "boolean":
                task_data[fid] = random.choice([True, False])
        submissions[task["id"]] = task_data
    return submissions


def make_due_date(months_ago: int) -> datetime:
    """Generate a due date for a job N months ago."""
    now = datetime.utcnow()
    # Go back N months from the 1st of current month
    year = now.year
    month = now.month - months_ago
    while month <= 0:
        month += 12
        year -= 1
    day = random.randint(1, 28)
    return datetime(year, month, day)


def make_created_at(due_date: datetime) -> datetime:
    """Job created 5-15 days before due date."""
    return due_date - timedelta(days=random.randint(5, 15))


# ===== MAIN FUNCTIONS =====

async def get_org_id(db) -> UUID:
    """Get the ZRC org ID."""
    result = await db.execute(text("""
        SELECT o.id FROM organizations o
        JOIN org_members om ON om.org_id = o.id
        GROUP BY o.id
        ORDER BY count(om.id) DESC
        LIMIT 1
    """))
    row = result.first()
    if not row:
        raise RuntimeError("No org found. Run the app first.")
    return row[0]


async def get_admin_user_id(db, org_id: UUID) -> UUID:
    """Get an admin/owner user to create things as."""
    result = await db.execute(text(
        "SELECT user_id FROM org_members WHERE org_id = :org_id AND role IN ('owner', 'admin') LIMIT 1"
    ), {"org_id": org_id})
    row = result.first()
    if not row:
        raise RuntimeError("No admin user found.")
    return row[0]


async def get_assignable_users(db, org_id: UUID) -> list[UUID]:
    """Get all org members who can be assigned jobs."""
    result = await db.execute(text(
        "SELECT user_id FROM org_members WHERE org_id = :org_id"
    ), {"org_id": org_id})
    return [row[0] for row in result.all()]


async def cleanup_demo_data(db, org_id: UUID):
    """Remove all demo project data."""
    # Find the demo project group
    result = await db.execute(text(
        "SELECT id FROM groups WHERE org_id = :org_id AND name = :name"
    ), {"org_id": org_id, "name": DEMO_PROJECT_NAME})
    project = result.first()
    if not project:
        print("No demo project found. Nothing to clean up.")
        return

    project_id = project[0]

    # Find all descendant groups
    result = await db.execute(text(
        "SELECT id FROM groups WHERE org_id = :org_id AND (id = :pid OR parent_id = :pid)"
    ), {"org_id": org_id, "pid": project_id})
    group_ids = [row[0] for row in result.all()]

    # Find sites in these groups
    result = await db.execute(text(
        "SELECT id FROM sites WHERE group_id = ANY(:gids)"
    ), {"gids": group_ids})
    site_ids = [row[0] for row in result.all()]

    # Delete jobs for these sites
    if site_ids:
        await db.execute(text("DELETE FROM jobs WHERE site_id = ANY(:sids)"), {"sids": site_ids})
        print(f"  Deleted jobs for {len(site_ids)} sites")

    # Delete sites
    if site_ids:
        await db.execute(text("DELETE FROM sites WHERE id = ANY(:sids)"), {"sids": site_ids})
        print(f"  Deleted {len(site_ids)} sites")

    # Delete workflows for this project
    await db.execute(text("DELETE FROM workflows WHERE project_id = :pid"), {"pid": project_id})
    print(f"  Deleted seed workflows")

    # Delete group members
    for gid in group_ids:
        await db.execute(text("DELETE FROM group_members WHERE group_id = :gid"), {"gid": gid})

    # Delete groups (children first, then project)
    for gid in group_ids:
        if gid != project_id:
            await db.execute(text("DELETE FROM groups WHERE id = :gid"), {"gid": gid})
    await db.execute(text("DELETE FROM groups WHERE id = :gid"), {"gid": project_id})
    print(f"  Deleted {len(group_ids)} groups")

    await db.commit()
    print("Cleanup complete.")


async def create_project_group(db, org_id: UUID, admin_id: UUID) -> UUID:
    """Create the demo project group."""
    project_id = uuid4()
    await db.execute(text("""
        INSERT INTO groups (id, org_id, parent_id, name, category, is_project, manager_id, created_by, created_at, updated_at)
        VALUES (:id, :org_id, NULL, :name, 'Project', true, :manager_id, :created_by, :now, :now)
    """), {
        "id": project_id, "org_id": org_id, "name": DEMO_PROJECT_NAME,
        "manager_id": admin_id, "created_by": admin_id, "now": datetime.utcnow(),
    })
    return project_id


async def add_project_members(db, project_id: UUID, admin_id: UUID, users: list[UUID]):
    """Add all users to the project group. Admin as admin, others as surveyor."""
    for uid in users:
        role = "admin" if uid == admin_id else "surveyor"
        await db.execute(text("""
            INSERT INTO group_members (id, group_id, user_id, role, added_at)
            VALUES (:id, :gid, :uid, :role, :now)
            ON CONFLICT (group_id, user_id) DO NOTHING
        """), {"id": uuid4(), "gid": project_id, "uid": uid, "role": role, "now": datetime.utcnow()})


async def create_zone_groups(db, org_id: UUID, project_id: UUID, admin_id: UUID, users: list[UUID]) -> list[dict]:
    """Create zone groups under the project. Returns list of {id, name, sites}."""
    zones = []
    for zone_def in ZONES:
        zone_id = uuid4()
        await db.execute(text("""
            INSERT INTO groups (id, org_id, parent_id, name, category, is_project, manager_id, created_by, created_at, updated_at)
            VALUES (:id, :org_id, :parent_id, :name, :category, false, :manager_id, :created_by, :now, :now)
        """), {
            "id": zone_id, "org_id": org_id, "parent_id": project_id,
            "name": f"{zone_def['name']} {SEED_TAG}", "category": zone_def["category"],
            "manager_id": admin_id, "created_by": admin_id, "now": datetime.utcnow(),
        })
        # Add all users as group members
        for uid in users:
            role = "admin" if uid == admin_id else "surveyor"
            await db.execute(text("""
                INSERT INTO group_members (id, group_id, user_id, role, added_at)
                VALUES (:id, :gid, :uid, :role, :now)
                ON CONFLICT (group_id, user_id) DO NOTHING
            """), {"id": uuid4(), "gid": zone_id, "uid": uid, "role": role, "now": datetime.utcnow()})
        zones.append({"id": zone_id, "name": zone_def["name"], "sites_def": zone_def["sites"]})
    return zones


async def create_sites(db, org_id: UUID, zones: list[dict]) -> list[dict]:
    """Create sites in each zone. Returns flat list of {id, name, group_id}."""
    all_sites = []
    for zone in zones:
        for site_def in zone["sites_def"]:
            name, code, state, district, lat, lng, site_type = site_def
            site_id = uuid4()
            await db.execute(text("""
                INSERT INTO sites (id, group_id, org_id, name, code, state, district, latitude, longitude, site_type, created_at, updated_at)
                VALUES (:id, :gid, :org_id, :name, :code, :state, :district, :lat, :lng, :type, :now, :now)
            """), {
                "id": site_id, "gid": zone["id"], "org_id": org_id,
                "name": name, "code": code, "state": state, "district": district,
                "lat": lat, "lng": lng, "type": site_type, "now": datetime.utcnow(),
            })
            all_sites.append({"id": site_id, "name": name, "code": code, "group_id": zone["id"]})
    return all_sites


async def create_workflows(db, org_id: UUID, project_id: UUID, admin_id: UUID) -> list[dict]:
    """Create workflow templates. Returns list of {id, name, def}."""
    workflows = []
    for wf_def in WORKFLOW_DEFS:
        wf_id = uuid4()
        import json
        await db.execute(text("""
            INSERT INTO workflows (id, org_id, project_id, name, description, asset_type, capture_config, created_by, created_at, updated_at)
            VALUES (:id, :org_id, :pid, :name, :desc, 'image', :config, :created_by, :now, :now)
        """), {
            "id": wf_id, "org_id": org_id, "pid": project_id,
            "name": wf_def["name"], "desc": wf_def["description"],
            "config": json.dumps(wf_def["capture_config"]),
            "created_by": admin_id, "now": datetime.utcnow(),
        })
        workflows.append({"id": wf_id, "name": wf_def["name"], "def": wf_def})
    return workflows


async def get_zone_members(db, zone_id: UUID) -> list[UUID]:
    """Get user IDs of members in a specific zone group."""
    result = await db.execute(text(
        "SELECT user_id FROM group_members WHERE group_id = :gid"
    ), {"gid": zone_id})
    return [row[0] for row in result.all()]


async def create_jobs(db, org_id: UUID, sites: list[dict], workflows: list[dict], users: list[UUID], admin_id: UUID) -> dict:
    """Create jobs for 24 months of history. Returns stats."""
    stats = {"total": 0, "reviewed": 0, "submitted": 0, "in_progress": 0, "pending": 0}

    # Build a map of zone_id -> member user IDs
    zone_members_cache = {}
    for site in sites:
        gid = site["group_id"]
        if gid not in zone_members_cache:
            zone_members_cache[gid] = await get_zone_members(db, gid)

    pm_wf = workflows[0]         # Preventive Maintenance — every site, every month
    battery_wf = workflows[1]    # Battery Health Check — every site, every month
    emergency_wf = workflows[2]  # Emergency Inspection — 2-3 per site per month (random)

    for months_ago in range(23, -1, -1):  # 23 months ago down to 0 (current month)
        for site in sites:
            zone_users = zone_members_cache.get(site["group_id"], users)

            # 1 PM job per site per month (mandatory)
            await _create_one_job(db, org_id, site, pm_wf, months_ago, zone_users, admin_id, stats)

            # 1 Battery/diesel job per site per month (mandatory)
            await _create_one_job(db, org_id, site, battery_wf, months_ago, zone_users, admin_id, stats)

            # 2-3 Emergency jobs per site per month (random 2 or 3)
            emergency_count = random.randint(2, 3)
            for _ in range(emergency_count):
                await _create_one_job(db, org_id, site, emergency_wf, months_ago, zone_users, admin_id, stats)

    return stats


async def _create_one_job(db, org_id, site, workflow, month_offset, users, admin_id, stats):
    """Create a single job with appropriate status and optional submission."""
    import json

    job_id = uuid4()
    status = pick_status(month_offset)
    due_date = make_due_date(month_offset)
    created_at = make_created_at(due_date)
    assignee = random.choice([u for u in users if u != admin_id]) if len(users) > 1 else users[0]
    title = f"{site['name']} ({site['code']}) — {workflow['name'].replace(SEED_TAG, '').strip()}"

    # Build submission for completed jobs
    submissions = None
    if status in ("submitted", "reviewed", "in_progress"):
        submissions = json.dumps(generate_submission(workflow["def"]))

    # Rework data
    rework_comments = None
    rework_count = 0
    if status == "in_progress" and random.random() < 0.4:
        rework_comments = json.dumps(random.choice(REWORK_COMMENTS_POOL))
        rework_count = random.randint(1, 2)

    # Reviewed metadata
    reviewed_at = None
    reviewed_by = None
    if status == "reviewed":
        reviewed_at = due_date + timedelta(days=random.randint(1, 5))
        reviewed_by = admin_id

    await db.execute(text("""
        INSERT INTO jobs (id, workflow_id, org_id, site_id, title, status, assigned_to, due_date,
                         location, instructions, submissions, reviewed_at, reviewed_by,
                         rework_comments, rework_count, created_by, created_at, updated_at)
        VALUES (:id, :wid, :org_id, :sid, :title, :status, :assignee, :due, :loc, :instr,
                :subs, :reviewed_at, :reviewed_by, :rework_comments, :rework_count,
                :created_by, :created_at, :updated_at)
    """), {
        "id": job_id, "wid": workflow["id"], "org_id": org_id, "sid": site["id"],
        "title": title, "status": status, "assignee": assignee, "due": due_date,
        "loc": f"{site.get('lat', '')},{site.get('lng', '')}" if 'lat' in str(site) else None,
        "instr": "Standard inspection procedure",
        "subs": submissions, "reviewed_at": reviewed_at, "reviewed_by": reviewed_by,
        "rework_comments": rework_comments, "rework_count": rework_count,
        "created_by": admin_id, "created_at": created_at, "updated_at": due_date,
    })

    stats["total"] += 1
    stats[status] = stats.get(status, 0) + 1


def print_plan(sites, workflows, users):
    """Print what will be created without writing to DB."""
    num_sites = len(sites) if isinstance(sites[0], dict) else len(sites)
    avg_emergency = 2.5  # random 2 or 3
    jobs_per_site_per_month = 1 + 1 + avg_emergency  # PM + Battery + Emergency
    total_months = 24
    total_jobs = int(num_sites * jobs_per_site_per_month * total_months)

    print(f"  Sites: {num_sites}")
    print(f"  Months: {total_months} (past 24 months)")
    print(f"  Per site per month: 1 PM + 1 Battery + 2-3 Emergency")
    print(f"  Estimated total: ~{total_jobs} jobs")
    print(f"  Workflows: {', '.join(w['name'] for w in WORKFLOW_DEFS)}")
    print(f"  Users available: {len(users)}")


# ===== MAIN =====

async def main():
    dry_run = "--dry-run" in sys.argv
    cleanup = "--cleanup" in sys.argv

    async with get_session_maker()() as db:
        org_id = await get_org_id(db)
        admin_id = await get_admin_user_id(db, org_id)
        users = await get_assignable_users(db, org_id)

        print(f"Org: {org_id}")
        print(f"Admin: {admin_id}")
        print(f"Users: {len(users)}")
        print()

        if cleanup:
            print("Cleaning up demo data...")
            await cleanup_demo_data(db, org_id)
            return

        if dry_run:
            print("DRY RUN — nothing will be written\n")
            print_plan(
                [s for z in ZONES for s in z["sites"]],
                WORKFLOW_DEFS,
                users,
            )
            return

        # Check if demo project already exists
        result = await db.execute(text(
            "SELECT id FROM groups WHERE org_id = :org_id AND name = :name"
        ), {"org_id": org_id, "name": DEMO_PROJECT_NAME})
        if result.first():
            print(f"Demo project already exists. Run with --cleanup first to remove it.")
            return

        print("Creating demo project...")
        project_id = await create_project_group(db, org_id, admin_id)
        print(f"  Project: {project_id}")

        print("Adding members to project...")
        await add_project_members(db, project_id, admin_id, users)
        print(f"  Added {len(users)} members to project")

        print("Creating zone groups...")
        zones = await create_zone_groups(db, org_id, project_id, admin_id, users)
        for z in zones:
            print(f"  {z['name']}: {len(z['sites_def'])} sites")

        print("Creating sites...")
        sites = await create_sites(db, org_id, zones)
        print(f"  Total: {len(sites)} sites")

        print("Creating workflows...")
        workflows = await create_workflows(db, org_id, project_id, admin_id)
        for w in workflows:
            print(f"  {w['name']}")

        print("Creating jobs...")
        stats = await create_jobs(db, org_id, sites, workflows, users, admin_id)
        print(f"  Total: {stats['total']} jobs")
        print(f"  Reviewed: {stats.get('reviewed', 0)}")
        print(f"  Submitted: {stats.get('submitted', 0)}")
        print(f"  In Progress: {stats.get('in_progress', 0)}")
        print(f"  Pending: {stats.get('pending', 0)}")

        await db.commit()
        print("\nDone! Demo project seeded successfully.")


if __name__ == "__main__":
    asyncio.run(main())
