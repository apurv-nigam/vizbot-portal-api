# Vizbot — API Specification

**Base URL:** `http://localhost:8000/api/v1` (dev) | `https://873b80nvlg.execute-api.eu-west-1.amazonaws.com/api/v1` (prod)

**Auth:** Bearer token from Auth0 on every request (except `GET /invitations/:id/details`).
```
Authorization: Bearer <jwt-access-token>
Content-Type: application/json
```

**Errors:** `{ "detail": "Error message" }`
**Status codes:** 200 OK, 201 Created, 204 Deleted, 400 Bad request, 401 Unauthorized, 403 Forbidden, 404 Not found, 422 Validation error

---

## Auth & Users

### POST `/auth/sync`
Syncs Auth0 user to Vizbot DB. Call after login.

**Response:**
```json
{
  "user_id": "uuid",
  "org_id": "uuid | null",
  "org_name": "string | null",
  "role": "owner | admin | member | null",
  "is_new": true,
  "pending_invitations": [
    { "id": "uuid", "org_id": "uuid", "org_name": "string", "role": "string", "invited_by_name": "string" }
  ]
}
```
- `org_id` exists → dashboard. Null + invitations → accept screen. Null + no invitations → onboarding.

### GET `/users/me`
Returns current user with org role.

**Response:**
```json
{
  "id": "uuid",
  "email": "apurv@gmail.com",
  "name": "Apurv Nigam",
  "avatar_url": "string | null",
  "org_id": "uuid | null",
  "org_name": "string | null",
  "role": "owner | admin | member | null",
  "created_at": "datetime",
  "updated_at": "datetime"
}
```

### PATCH `/users/me`
Update display name. Body: `{ "name": "New Name" }`

---

## Organization

### GET `/org`
Returns org settings. Any org member.

**Response:**
```json
{
  "id": "uuid",
  "name": "ZRC Associates",
  "slug": "zrc-associates",
  "plan": "free",
  "group_categories": ["Circle", "Zone", "Cluster"],
  "created_at": "datetime",
  "updated_at": "datetime"
}
```
- `group_categories` — admin-configured labels for groups. Empty array if not configured.

### POST `/org`
Create org. User becomes `owner`. Body: `{ "name": "ZRC Associates" }`

### PATCH `/org`
Update org. Owner/admin only for `group_categories`.

**Body (any subset):**
```json
{
  "name": "New Name",
  "group_categories": ["Circle", "Zone", "Cluster"]
}
```
**Category validation:**
- Max 10 items, each max 30 chars, no duplicates
- Cannot remove a category in use — returns 400: "Cannot remove category 'Zone' — X group(s) are using it."

### GET `/org/members`
List all org members with their group memberships. **Owner/admin only** — returns 403 for regular members.

**Response:**
```json
[
  {
    "user_id": "uuid",
    "email": "ravi@zrc.com",
    "name": "Ravi Kumar",
    "avatar_url": "string | null",
    "role": "member",
    "joined_at": "datetime",
    "groups": [
      { "group_id": "uuid", "group_name": "Hyderabad Cluster", "role": "admin" },
      { "group_id": "uuid", "group_name": "Telangana", "role": "surveyor" }
    ]
  }
]
```

### GET `/org/members/search?q=vikram`
Search org members by name or email. Any org member can call. Min 2 chars, max 20 results. Response: same as `/org/members` items but without `groups` array.

### PATCH `/org/members/{user_id}/role`
Change org role. **Owner only.** Cannot demote last owner.

Body: `{ "role": "owner | admin | member" }`

### POST `/org/invite`
Invite member. Owner/admin only.

Body: `{ "email": "new@company.com", "role": "admin | member" }`

### GET `/org/invitations`
List pending invitations. Any org member.

---

## Invitations

### GET `/invitations/{id}/details`
**Public — no auth required.** Returns invite details for the acceptance screen.

Response: `{ "email": "...", "org_name": "...", "role": "...", "invited_by_name": "..." }`

Errors: 404 not found, 409 already accepted, 410 expired.

### POST `/invitations/{id}/accept`
Accept invitation. User must be authenticated.

---

## Workflows

Workflow templates define what data to collect (checklists with tasks and fields). Org-level — not tied to groups or sites.

### GET `/workflows`
List all. Any org member.

**Response item:**
```json
{
  "id": "uuid",
  "org_id": "uuid",
  "name": "Monthly Tower PM",
  "description": "string | null",
  "asset_type": "image",
  "capture_config": { "layout": "multi_page", "tasks": [...] },
  "created_by": "uuid",
  "created_at": "datetime",
  "updated_at": "datetime",
  "job_count": 18,
  "task_count": 14
}
```

### POST `/workflows`
Create. Owner/admin only.

Body: `{ "name": "...", "description": "...", "asset_type": "image" }`

### GET `/workflows/{id}`
Get with full capture_config. Any org member (field workers can access if they have a job using it).

### PATCH `/workflows/{id}`
Update. Owner/admin only. Body: any subset of `name`, `description`, `asset_type`, `capture_config`.

### DELETE `/workflows/{id}`
Delete. Owner/admin only. Cascades to jobs.

---

## Groups

Groups organize sites into a hierarchy. Support nesting via `parent_id`. Each group has a designated manager.

**Visibility scoping:**
- Org owner/admin → see all groups
- Org member → see only groups they belong to + descendant groups

### GET `/groups`
List groups. Scoped by role.

**Response item:**
```json
{
  "id": "uuid",
  "org_id": "uuid",
  "parent_id": "uuid | null",
  "name": "Telangana",
  "category": "Circle | null",
  "manager_id": "uuid | null",
  "manager_name": "Ravi Kumar | null",
  "created_by": "uuid",
  "created_at": "datetime",
  "updated_at": "datetime",
  "member_count": 5,
  "site_count": 25,
  "my_role": "admin | surveyor | null"
}
```
- `parent_id` — null = root level. Frontend builds tree client-side.
- `category` — from org's `group_categories`. Null if not set.
- `manager_id` / `manager_name` — the designated manager (one person). Null if not assigned.
- `site_count` — direct sites in this group only, not descendants.
- `my_role` — calling user's role in this group. Null if not a direct member (visible via descendant access).

### POST `/groups`
Create. Owner/admin only. Creator auto-becomes group admin. If `manager_id` is set and different from creator, the manager is also auto-added as group admin.

**Body:**
```json
{
  "name": "Telangana",
  "parent_id": "uuid | null",
  "category": "Circle | null",
  "manager_id": "uuid | null"
}
```
- `category` must be in org's `group_categories` array (if categories are configured). 422 if invalid.

### GET `/groups/{id}`
Detail with members list. Scoped — 403 if user can't see this group.

**Response:** Same as list item plus:
```json
{
  "members": [
    { "id": "uuid", "user_id": "uuid", "name": "Ravi Kumar", "email": "ravi@zrc.com", "role": "admin", "added_at": "datetime" },
    { "id": "uuid", "user_id": "uuid", "name": "Vikram Singh", "email": "vikram@zrc.com", "role": "surveyor", "added_at": "datetime" }
  ]
}
```

### PATCH `/groups/{id}`
Update. Org owner/admin or group admin.

**Body (any subset):**
```json
{
  "name": "Telangana Zone",
  "parent_id": "uuid | null",
  "category": "Zone",
  "manager_id": "uuid"
}
```
- Change `parent_id` to nest/move groups. Set `null` to make root level.
- Setting `manager_id` auto-adds the person as group admin if not already.
- `category` validated against org's `group_categories`.

### DELETE `/groups/{id}`
Delete. **Org owner only.** Fails if group has sites — transfer/delete sites first.

### POST `/groups/{id}/members`
Add member. Org owner/admin or group admin.

Body: `{ "user_id": "uuid", "role": "admin | surveyor" }`

Errors: 400 if user not in org, 400 if already a member.

### PATCH `/groups/{id}/members/{user_id}`
Change member role. Org owner/admin or group admin.

Body: `{ "role": "admin | surveyor" }`

### DELETE `/groups/{id}/members/{user_id}`
Remove member. Org owner/admin or group admin.

---

## Sites

Physical locations. Org-level, optionally assigned to a group.

**Visibility scoping:**
- Org owner/admin → all sites including unassigned
- Org member → only sites in their groups. No unassigned sites.

### GET `/sites`
List all with filters. Scoped by role.

**Query params (all optional):**
| Param | Example | Description |
|-------|---------|-------------|
| `state` | `Telangana` | Exact match |
| `district` | `Siddipet` | Exact match |
| `site_type` | `Outdoor (OD)` | Exact match |
| `search` | `kist` | Name or code, case-insensitive |
| `assigned` | `unassigned` or `assigned` | Filter by group assignment |
| `group_id` | `uuid` | Filter by specific group |

**Response item:**
```json
{
  "id": "uuid",
  "group_id": "uuid | null",
  "org_id": "uuid",
  "name": "Kistampet",
  "code": "T-187",
  "state": "Telangana",
  "district": "Siddipet",
  "latitude": 18.4461,
  "longitude": 79.5704,
  "site_type": "Outdoor (OD)",
  "technician_id": "uuid | null",
  "technician_name": "Vikram Singh | null",
  "metadata": {},
  "created_at": "datetime",
  "updated_at": "datetime"
}
```
- `group_id` null = unassigned site.
- `technician_id` / `technician_name` — the field worker assigned to this site. Null if not assigned.

### GET `/sites/{id}`
Get single site. Scoped — 403 if user can't see this site's group.

### PATCH `/sites/{id}`
Update. Org owner/admin only. Body: any subset of site fields including `technician_id`.

**Assigning a technician:**
```json
{ "technician_id": "uuid" }
```
Validation: The technician must be a member of the site's group. Returns 400 if not.

### DELETE `/sites/{id}`
Delete. Org owner/admin only.

### POST `/sites/{id}/transfer`
Move site to a group (or between groups). Org owner/admin only.

Body: `{ "target_group_id": "uuid" }`

### GET `/groups/{id}/sites`
List sites in a specific group. Same filters as `GET /sites`. Scoped — 403 if user can't see the group.

### POST `/groups/{id}/sites`
Create site in a group. Org owner/admin only.

Body: `{ "name": "Kistampet", "code": "T-187", "state": "Telangana", "district": "Siddipet", "latitude": 18.4, "longitude": 79.5, "site_type": "Outdoor (OD)", "metadata": {} }`

Only `name` is required.

### POST `/groups/{id}/sites/bulk`
Bulk create. Org owner/admin only. Body: array of site objects. Used for CSV import.

---

## Jobs

Jobs connect a workflow + site + person. Flat resources — not nested.

**Visibility scoping:**
- Org owner/admin → all jobs
- Group admin → all jobs in their groups' sites + own assigned jobs
- Group surveyor → only own assigned jobs

### GET `/jobs`
List with filters. Scoped by role.

**Query params (all optional):**
| Param | Example | Description |
|-------|---------|-------------|
| `workflow_id` | `uuid` | Filter by workflow |
| `site_id` | `uuid` | Filter by site |
| `group_id` | `uuid` | Filter by group (via site) |
| `status` | `submitted` | `pending`, `in_progress`, `submitted`, `reviewed` |

**Response item:**
```json
{
  "id": "uuid",
  "workflow_id": "uuid",
  "org_id": "uuid",
  "site_id": "uuid | null",
  "site_name": "Kistampet",
  "title": "Kistampet (T-187) — Mar 2026",
  "status": "submitted",
  "assigned_to": "uuid",
  "assigned_to_name": "Vikram Singh",
  "assigned_to_email": "vikram@zrc.com",
  "due_date": "datetime | null",
  "location": "string | null",
  "instructions": "string | null",
  "submissions": null,
  "reviewed_at": "datetime | null",
  "reviewed_by": "uuid | null",
  "rework_comments": null,
  "rework_count": 0,
  "created_by": "uuid",
  "created_at": "datetime",
  "updated_at": "datetime"
}
```

### POST `/jobs`
Create single job. Org owner/admin only.

Body:
```json
{
  "title": "Kistampet (T-187) — Mar 2026",
  "workflow_id": "uuid",
  "site_id": "uuid",
  "assigned_to": "uuid",
  "due_date": "datetime",
  "instructions": "string"
}
```

### POST `/jobs/bulk?workflow_id={uuid}`
Bulk create — one job per site in a group. Org owner/admin only.

Body:
```json
{
  "group_id": "uuid",
  "assigned_to": "uuid",
  "due_date": "datetime",
  "instructions": "string",
  "site_ids": ["uuid", "..."]
}
```
`site_ids` optional — omit to create for ALL sites in the group.

### GET `/jobs/{id}`
Full detail including `capture_config` from the workflow. Scoped — 403 if user can't see this job.

**Additional fields beyond list response:**
- `capture_config` — full workflow definition for rendering the checklist

### POST `/jobs/{id}/review`
Approve. Org owner/admin only. Status must be `submitted`.
Sets status → `reviewed`, records `reviewed_at` and `reviewed_by`.

### POST `/jobs/{id}/rework`
Send back. Org owner/admin only. Status must be `submitted`.

Body: `{ "comments": { "task_dg": "Photos blurry", "task_earthpits": "Values too low" } }`

Sets status → `in_progress`, stores `rework_comments`, increments `rework_count`.

### PATCH `/jobs/{id}/reassign`
Change assignee. Org owner/admin only. Status must be `pending`.

Body: `{ "assigned_to": "uuid" }`

### POST `/jobs/{id}/resend`
Send reminder. Org owner/admin only. Status must be `pending`. Stub — returns `{ "message": "Notification sent" }`.

### GET `/jobs/mine`
List jobs assigned to current user. For mobile app. No `capture_config` — lightweight for list view.

**Response item (MyJobResponse):**
```json
{
  "id": "uuid",
  "workflow_id": "uuid",
  "workflow_name": "Monthly Tower PM",
  "org_id": "uuid",
  "title": "string",
  "status": "string",
  "assigned_to": "uuid",
  "due_date": "datetime | null",
  "location": "string | null",
  "instructions": "string | null",
  "submissions": {},
  "rework_comments": {},
  "rework_count": 0,
  "created_at": "datetime",
  "updated_at": "datetime"
}
```

**Mobile flow:** `GET /jobs/mine` for list → `GET /jobs/{id}` for detail with `capture_config`.

### POST `/jobs/{id}/submit`
Submit checklist. Assigned field worker only. Status must be `pending` or `in_progress`.

Body:
```json
{
  "submissions": {
    "task_site_condition": {
      "field_site_photo": ["projects/uuid/images/uuid/photo.jpg"],
      "field_vegetation": "Clean"
    },
    "task_sps": {
      "field_mains_ry": 440,
      "field_automation_working": "Yes"
    }
  }
}
```

---

## Images

### GET `/workflows/{id}/images`
List images for a workflow.

### POST `/workflows/{id}/images/upload?filename=photo.jpg`
Get presigned S3 upload URL.

Response: `{ "upload_url": "https://s3...", "s3_key": "projects/uuid/images/uuid/photo.jpg", "image_id": "uuid" }`

Upload flow: call this → PUT file to `upload_url` → store `s3_key` in submission data.

---

## Roles Reference

### Org Roles (`org_members.role`)
| Role | Description |
|------|-------------|
| `owner` | Full access. Can change roles, delete groups. |
| `admin` | Can manage workflows, groups, jobs. Can invite. |
| `member` | Access depends on group roles. |

### Group Roles (`group_members.role`)
| Role | Description |
|------|-------------|
| `admin` | Manage group members/sites, review jobs for group's sites. |
| `surveyor` | Field worker. Sees sites in group, but only own assigned jobs. |

### Manager (`groups.manager_id`)
Not a role. A single designated person per group shown on group cards. Setting `manager_id` auto-adds the person as group admin.

### Job Status
```
pending → in_progress → submitted → reviewed
                ↑                       |
                └──── rework ───────────┘
```

---

## Data Visibility Scoping

| Tier | Who | Sites | Jobs | Groups |
|------|-----|-------|------|--------|
| 1 | Org owner/admin | All + unassigned | All | All |
| 2 | Group admin | Their groups + descendants | All jobs in their groups + own assigned | Their groups + descendants |
| 3 | Group surveyor | Their groups + descendants | Only own assigned | Their groups + descendants |
