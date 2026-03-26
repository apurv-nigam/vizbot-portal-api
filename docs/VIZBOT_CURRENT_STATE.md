# Vizbot — Current State Narrative

## What Vizbot Is

Vizbot is a multi-tenant SaaS platform for managing field operations. Companies send people to physical locations to collect structured data — photos, readings, checklist responses. Vizbot lets them define what to collect, assign the work, track it, and review submissions.

The first customer is a telecom infrastructure company managing 500+ cell towers across India. But the platform works for any field operations: retail store audits, construction inspections, agricultural surveys, insurance assessments.

---

## The Core Entities

### Organization

An organization is the top-level tenant. When someone signs up for Vizbot, they create an org — "ZRC Associates". Everything belongs to exactly one org. Data is completely isolated between orgs. A user from ZRC cannot see anything from another company.

### Users

People who use Vizbot. They sign up via Auth0 (email/password or social), then join an org either by creating one or accepting an invitation. A user belongs to exactly one org.

### Workflow Templates

A workflow template defines **what work needs to be done**. It contains a `capture_config` — a JSON structure describing tasks and fields. For example, ZRC's "Monthly Tower PM" has 14 tasks (Site Condition, Gate & Fencing, SPS, DG, Aircon, etc.) with fields like photo capture, dropdown selections, and numeric readings.

Workflows are org-level. They're not tied to a group or a location. The same "Monthly Tower PM" workflow applies to all 500 towers regardless of who manages them. Think of it as a reusable form template.

### Sites

A site is a physical location — a telecom tower, a retail store, a construction site. It has a name ("Kistampet"), a code ("T-187"), GPS coordinates, state, district, and type (indoor/outdoor). Sites exist independently. The Kistampet tower is a site whether it has a job assigned this month or not.

Sites can be **assigned** to a group or **unassigned**. When a company first imports their locations via CSV, all sites land as unassigned. The admin then organizes them into groups.

### Groups

Groups organize sites and control who sees what. A group is a **named container** with a manager. Nothing more.

A group has:
- A name (e.g., "Telangana", "Hyderabad Cluster")
- An optional parent group (`parent_id`) — for nesting
- Members — people assigned to this group with roles (admin, member, viewer)
- Sites — physical locations assigned to this group

Groups have **no predefined type**. There is no dropdown to pick "Circle" vs "Zone" vs "Cluster". The label displayed in the UI is computed from nesting depth — a root-level group might be called "Circle", its child "Zone", its grandchild "Cluster". But this is purely cosmetic. The backend stores only `parent_id`.

**How groups are created:**

Groups are built bottom-up, not top-down. The typical flow:

1. Admin imports 500 sites — all unassigned
2. On the All Sites page, admin clicks "+ Add Group", creates "Telangana"
3. Selects 50 sites from the table, clicks "Assign to Group", picks Telangana
4. Creates more groups: "Hyderabad Cluster", "Warangal Cluster", assigns sites
5. Later, nests them: opens Hyderabad Cluster settings, clicks "Move under...", picks Telangana

The result:
```
Telangana
  ├── Hyderabad Cluster (25 sites)
  └── Warangal Cluster (25 sites)
```

Or the admin might never nest — just use flat groups. That's fine too. A company with 26 sites might just have 3 flat groups. A company with 500 sites might have 3 levels of nesting.

**Where groups appear in the UI:**

Groups live in the **sidebar** as a tree under "All Sites". They are not a separate page. The sidebar shows:

```
SITES
⊙ All Sites                    500
    ▸ Telangana                  50
        Hyderabad Cluster        25
        Warangal Cluster         25
      UP West                    50
      Unassigned                400
```

Clicking a group navigates to a drill-down view in the main content area. The sidebar tree auto-builds as groups are created. If no groups exist, only "All Sites" and "Unassigned" appear.

**Sites can only be assigned to leaf groups** — groups that have no children. This prevents ambiguity. If Telangana has child groups, sites go into the children, not Telangana directly.

### Jobs

A job connects three things: a workflow template (what to do), a site (where to do it), and a person (who does it), with a due date. "Perform the Monthly Tower PM checklist at Kistampet tower, assigned to Vikram, due March 31" is a job.

Jobs go through a lifecycle:

```
pending → in_progress → submitted → reviewed
                ↑                       |
                └── rework (sent back) ←┘
```

1. **Pending** — created, assigned, waiting for the technician. Admin can reassign or send a reminder.
2. **In Progress** — technician has started filling the checklist on their phone.
3. **Submitted** — technician completed and submitted. Admin can review (approve) or send for rework with per-task feedback.
4. **Reviewed** — admin approved. Job is complete.

If sent for rework, the job returns to In Progress. The system tracks how many times it's been sent back (`rework_count`) and stores specific feedback per task (`rework_comments`).

Jobs are flat resources — accessed by ID at `/api/v1/jobs/{id}`. They're not nested under workflows or groups.

---

## Roles and Permissions

Permissions exist at two levels: **org-level** and **group-level**. They are independent.

### Org-Level Roles

Stored in the `org_members` table. Every user in an org has exactly one org role.

| Role | Who | What they can do |
|------|-----|-----------------|
| **owner** | The person who created the org, or anyone promoted to owner | Everything. Sees all groups, all sites, all jobs. Can delete groups, transfer sites, change org roles. Bypasses all group-level checks. |
| **admin** | Invited with admin role, or promoted | Can create workflows, create groups, see all groups, invite members. Cannot delete groups or change org roles. |
| **member** | Default for invited users | Can only see groups they've been added to. No admin capabilities at org level. Their power comes from group roles. |

The person who creates an org gets `owner` role. Others join via invitation. Only owners can change org roles (`PATCH /org/members/{id}/role`). The last owner cannot be demoted — the system prevents it.

### Group-Level Roles

Stored in the `group_members` table. A user can be in multiple groups with different roles.

| Role | Who | What they can do |
|------|-----|-----------------|
| **admin** | Cluster manager (auto-assigned when creating a group) | Full control over this group: add/remove members, create sites, create jobs for this group's sites, review/rework/reassign jobs. |
| **member** | Field technician | Sees only jobs assigned to them personally. Can submit jobs. Cannot see the group's site list or other people's jobs. |
| **viewer** | Zonal manager, supervisor | Read-only access to everything in this group — all sites, all jobs, all submissions. Cannot modify anything. |

A zonal manager who oversees 10 clusters gets added as `viewer` on all 10 groups. They see everything across those groups without needing a special hierarchy role.

The org `owner` bypasses all group-level checks — they don't need to be a member of any group to access it.

### How roles interact

| Org Role | Group Membership | Effective Access |
|----------|-----------------|-----------------|
| owner | Not required | Full access to everything |
| admin | Not required to list/see groups | Can see all groups, but must be group admin to modify group resources |
| member | Must be added to group | Access depends on group role (admin/member/viewer) |

### Where roles are stored

- **Org role** → `org_members` table (`user_id`, `org_id`, `role`)
- **Group role** → `group_members` table (`user_id`, `group_id`, `role`)

There is no permissions table. All permissions are derived from these two roles at runtime. The backend checks org role first (owner bypasses everything), then group role for group-scoped operations.

### Who can do what — quick reference

| Action | Required |
|--------|----------|
| View all sites | Any org member |
| Create/edit/delete site | Org owner or admin |
| Create group | Org owner or admin |
| Delete group | Org owner only |
| Add group member | Org owner or group admin |
| Create workflow | Org owner or admin |
| Create job | Org owner or admin |
| Review/rework/reassign job | Org owner or admin |
| Submit job | The assigned technician (group member) |
| View all groups | Org owner or admin; members see only their groups |
| Change org roles | Org owner only |
| Invite to org | Org owner or admin |

---

## How Everything Connects

```
Organization (ZRC Associates)
│
├── Workflow Templates (org-level, reusable)
│     "Monthly Tower PM" (14 tasks)
│     "Quarterly Battery Check" (5 tasks)
│
├── Sites (org-level, physical locations)
│     26 towers across India, each with name/code/GPS/state/district
│     Some assigned to groups, some unassigned
│
├── Groups (org-level, hierarchical containers)
│     Telangana
│       ├── Hyderabad Cluster (25 sites, 5 members)
│       └── Warangal Cluster (25 sites, 4 members)
│     UP West (50 sites, 6 members)
│
└── Jobs (org-level, flat)
      Each job = workflow + site + assignee + due date
      "Monthly PM at Kistampet, assigned to Vikram, due Mar 31"
      Status: pending → in_progress → submitted → reviewed
```

A job doesn't "belong to" a group or a workflow. It references both:
- `workflow_id` → which checklist to fill
- `site_id` → which location
- `assigned_to` → which person
- The group is derived from the site's `group_id`

This means the same site can have jobs from different workflows. And the same workflow can create jobs across sites in different groups.
