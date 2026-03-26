# Vizbot — Authentication, Authorization & Permissions Review

**Prepared for:** Security Consultant
**Date:** 2026-03-24
**Codebase:** vizbot-portal-api (FastAPI + PostgreSQL + Auth0)

---

## 0. Product Overview — What Vizbot Is and Who Uses It

### What Vizbot Does

Vizbot is a multi-tenant SaaS platform for managing field operations. Companies that send people to physical locations to collect structured data — photos, readings, checklist responses — use Vizbot to define what data to collect, assign the work, track progress, and review submissions.

The core workflow is: an office-based manager defines a checklist, assigns it to a field worker at a specific location, the field worker goes to the location and fills it out on their phone, and the manager reviews the submission — approving it, or sending it back with feedback for the worker to fix specific items.

The first customer is a telecom infrastructure company (ZRC Associates) that manages 500+ cell towers across India. Their field technicians visit each tower monthly to perform preventive maintenance inspections — checking diesel generators, power systems, air conditioning, fencing, earthing, and more. But the platform is designed to work for any industry with field operations: retail store audits, construction site inspections, agricultural surveys, insurance claim assessments.

### The Entities and Who Owns What

**Organization** is the top-level tenant. When someone from ZRC Associates signs up for Vizbot, they create an organization called "ZRC Associates." Everything — every user, team, site, project, and job — belongs to exactly one organization. Data is completely isolated between organizations. A user from ZRC cannot see anything belonging to another company's organization.

**Users** are people. They authenticate via Auth0 (email/password or social login) and belong to one organization. A user is created in Vizbot's database when they first call the `/auth/sync` endpoint after login. They may exist in the system before joining an org (if they've signed up but haven't been invited or created one yet).

**Projects** are workflow templates. A project defines *what work needs to be done* — it contains a `capture_config` which is a JSON structure describing tasks and fields. For example, ZRC's "Monthly Tower PM" project has 14 tasks (Site Condition, Gate & Fencing, SPS, DG, Aircon, etc.) with fields like photo capture, dropdown selections, and numeric readings. Projects are organization-level — they're not tied to a team or a location. The same "Monthly Tower PM" workflow applies to all 500 towers regardless of which team manages them.

**Teams** are groups of people managing groups of locations. A team is the primary organizational unit for access control. When a cluster manager at ZRC joins Vizbot, they create a team — "Telangana Cluster 1" — and import their 100 tower sites into it. They add their 10 field technicians as team members, and optionally add their zonal manager as a viewer for oversight. The team scopes what each person can see and do:

- The **team admin** (cluster manager) sees only their team's sites, creates jobs for those sites, assigns jobs to their team's technicians, and reviews submitted work.
- **Team members** (field technicians) see only the jobs assigned to them personally. They don't see other technicians' jobs or the team's full site list.
- **Team viewers** (zonal managers, O&M heads) can see everything in the team — all sites, all jobs, all submissions — but can't modify anything. A zonal manager who oversees 10 clusters gets added as a viewer to all 10 teams.

The org **owner** bypasses team scoping entirely and sees everything across all teams.

**Sites** are physical locations where work happens. A site represents a real-world place — a telecom tower with a name ("Kistampet"), a site code ("T-187"), GPS coordinates, state, district, and type (indoor/outdoor). Sites belong to exactly one team. When ZRC's "Telangana Cluster 1" team has 100 towers, those 100 sites are in that team. If a tower gets reassigned to a different cluster, the site is transferred to the other team — its job history stays intact.

Sites are independent of projects. The Kistampet tower exists as a site regardless of whether it has a monthly PM job, a quarterly battery check job, or no job at all. Multiple workflows (projects) can create jobs on the same site.

**Jobs** are the actual work assignments. A job connects three things: a workflow (project), a location (site), and a person (assigned technician), with a due date. "Perform the Monthly Tower PM checklist at Kistampet tower, assigned to Ravi Kumar, due March 31" is a job. When the cluster manager creates March's jobs, they use the bulk create feature to generate one job per site in their team — 100 jobs in one click.

A job goes through a lifecycle:

1. **Pending** — created, assigned, waiting for the technician to start. The manager can *reassign* it to a different technician or *resend* a reminder.
2. **In Progress** — the technician has opened it on their phone and started filling in the checklist.
3. **Submitted** — the technician has completed and submitted the checklist. The manager can now *review* (approve) it or send it for *rework* with per-task feedback ("DG photos are blurry, please retake").
4. **Reviewed** — the manager has approved the submission. The job is complete.

If sent for rework, the job goes back to In Progress. The system tracks how many times a job has been sent back (`rework_count`) and stores the specific feedback per task (`rework_comments`) so the mobile app can show the technician only the tasks that need fixing.

### A Concrete Scenario

Here's how ZRC Associates uses the system:

1. **Apurv** (IT manager at ZRC) signs up, creates the "ZRC Associates" organization. He becomes org admin.
2. He creates a project "Monthly Tower PM" and builds the 14-task inspection workflow using the workflow builder.
3. **Ravi Kumar** (cluster manager for Telangana) is invited and joins the org. He creates a team "Telangana Cluster" and imports his 100 tower sites via CSV.
4. Ravi adds his 10 field technicians to the team as members, and adds his zonal manager **Susmita** as a viewer.
5. On March 1st, Ravi opens the bulk job creation screen, selects "Monthly Tower PM" workflow and his team, and creates 100 jobs — one per site — all due March 31st, assigned across his technicians.
6. Field technician **Vikram** opens the Vizbot mobile app. He sees his 10 assigned jobs. He drives to Kistampet tower, opens the job, and goes through the checklist — taking photos of the DG, recording voltage readings, checking the gate and fencing.
7. Vikram submits the job. Ravi sees it appear in his review queue.
8. Ravi opens the submission, reviews the photos and readings. The DG photos are blurry and the earth pit values look wrong. He sends it for rework with comments: "DG photos are blurry, please retake" and "Earth pit values seem too low, verify measurement."
9. Vikram sees the rework notification. The app shows only the DG and Earth Pit tasks — he goes back to the tower, retakes the photos, and re-submits.
10. Ravi reviews again and approves. The job is complete.
11. **Susmita** (zonal manager, viewer on Ravi's team and 9 other cluster teams) checks the dashboard and sees that Ravi's cluster has 85 of 100 jobs completed, 10 pending, and 5 overdue.
12. **Apurv** (org owner) can see everything across all 10 clusters — 1000 jobs, 500 sites, completion rates, overdue counts.

### Multi-Tenancy

All of this is happening within ZRC's organization. If another company — say "QuickAudit Retail" — signs up for Vizbot, they get their own completely separate organization with their own users, teams, sites, projects, and jobs. They might use Vizbot for weekly store audits with a completely different workflow. The two organizations never see each other's data. The `org_id` column on every table enforces this isolation.

---

## 1. Authentication

### 1.1 Identity Provider

Authentication is delegated to **Auth0** (tenant: `annotate-vizbot-dev.uk.auth0.com`). The backend never handles passwords, login forms, or session management. All authentication is JWT-based.

**Auth0 configuration (in `.env` / Lambda env vars):**
```
AUTH0_DOMAIN=annotate-vizbot-dev.uk.auth0.com
AUTH0_AUDIENCE=https://api.annotate-vizbot.com
```

### 1.2 Token Validation Flow

File: `app/auth.py`

1. Every API request must include `Authorization: Bearer <jwt>` header
2. The backend fetches Auth0's JWKS (JSON Web Key Set) from `https://{AUTH0_DOMAIN}/.well-known/jwks.json`
3. JWKS is **cached in-memory** for the lifetime of the process (global `_jwks_cache` variable)
4. The JWT is decoded and validated:
   - Algorithm: **RS256** (asymmetric — Auth0 signs, backend verifies)
   - Audience must match: `https://api.annotate-vizbot.com`
   - Issuer must match: `https://annotate-vizbot-dev.uk.auth0.com/`
   - Expiry is checked
5. If validation fails, returns **401 Unauthorized**

**Known considerations for reviewer:**
- JWKS is cached forever — if Auth0 rotates keys, the backend must be restarted. There is no cache TTL or refresh mechanism.
- No token revocation check — a valid JWT cannot be revoked before expiry. This is standard for stateless JWT auth but means compromised tokens remain valid until expiry.

### 1.3 JWT Claims Expected from Auth0

The backend expects these claims in the JWT payload. Auth0 injects them via custom rules/actions using a namespace.

**Standard claims used:**
| Claim | Example | Usage |
|---|---|---|
| `sub` | `auth0\|69b02464...` | Unique Auth0 user ID, used to look up local user |

**Custom namespaced claims** (namespace: `https://api.annotate-vizbot.com`):
| Claim | Example | Usage |
|---|---|---|
| `{NS}/email` | `apurv.mmmec@gmail.com` | User's email, synced to local `users` table |
| `{NS}/name` | `Apurv Nigam` | User's display name |
| `{NS}/picture` | `https://s.gravatar.com/...` | Avatar URL |
| `{NS}/email_verified` | `true` | Must be `true` to proceed with `/auth/sync` |

**Where claims are consumed:**
- `POST /api/v1/auth/sync` — extracts `sub`, `email`, `name`, `picture`, `email_verified` from JWT
- `get_user_context()` — extracts only `sub` to look up the local user

**Important:** The JWT itself contains NO role or permission information. Auth0's `permissions` array is present in the token but is empty (`"permissions": []`). All authorization is handled server-side via database lookups.

### 1.4 User Sync Flow

File: `app/users/router.py`, `app/users/service.py`

After login, the frontend calls `POST /api/v1/auth/sync` to sync the Auth0 user to the local database.

1. Validates `email_verified` claim is `true` (returns 403 if not)
2. Looks up user by `auth0_id` in `users` table
3. If not found, checks by `email` (handles Auth0 account migration)
4. Creates or updates the local `users` record with email, name, avatar
5. Checks for org membership and pending invitations
6. Returns `user_id`, `org_id`, `org_name`, `role`, `is_new`, `pending_invitations`

---

## 2. Authorization — Two-Level Role System

Authorization operates at two levels: **organization-level** and **team-level**. These are independent — a user has one org role and zero or more team roles.

### 2.1 Organization-Level Roles

**Stored in:** `org_members` table
**Columns:** `id`, `org_id`, `user_id`, `role`, `invited_by`, `joined_at`
**Constraint:** Unique on `(org_id, user_id)` — a user belongs to exactly one org
**Loaded per request:** `get_user_context()` in `app/auth.py` reads `OrgMember.role` into `ctx.role`

| Org Role | How Assigned | Description |
|---|---|---|
| `owner` | Set manually in DB (no UI for this yet) | Full access. Sees all teams, all sites, all jobs. Can delete teams, transfer sites. |
| `admin` | Set when creating org (`create_org` defaults to `admin`), or via invitation | Can see all teams. Can create projects, manage jobs. Intended for org-level administrators. |
| `manager` | Via invitation (`InviteRole.manager`) | Can invite members. Other permissions TBD — currently treated same as non-admin for most endpoints. |
| `reviewer` | Via invitation (`InviteRole.reviewer`) | Not currently checked in any endpoint logic. |
| `viewer` | Via invitation (`InviteRole.viewer`) | Not currently checked in any endpoint logic. |
| `annotator` | Via invitation (`InviteRole.annotator`, the default) | Field technician. Can only view assigned jobs and submit. |

**Critical finding for reviewer:** There is a mismatch between the invitation role enum and the roles actually checked in code:
- `InviteRole` enum allows: `annotator`, `reviewer`, `viewer`, `manager`
- Code checks for: `owner`, `admin` (in `_require_admin()`), `manager` (in invite endpoint only)
- `owner` cannot be assigned via invitation — it must be set directly in the database
- `reviewer` and `viewer` org roles are accepted by invitation but have no special behavior — they are treated as generic members with no admin privileges
- When a user creates an org via `POST /api/v1/org/`, their role is set to `admin`, not `owner`

### 2.2 Team-Level Roles

**Stored in:** `team_members` table
**Columns:** `id`, `team_id`, `user_id`, `role`, `added_at`
**Constraint:** Unique on `(team_id, user_id)` — a user has one role per team
**Loaded per request:** Not cached in context — queried on-demand via `_get_team_role()` in `app/teams/router.py`

| Team Role | How Assigned | Description |
|---|---|---|
| `admin` | Auto-assigned to team creator; can also be set via `POST /teams/{id}/members` | Full team management: add/remove members, create/import sites, create jobs, review/rework. |
| `member` | Via `POST /teams/{id}/members` with `role: "member"` | Field technician in this team. Gets assigned jobs. |
| `viewer` | Via `POST /teams/{id}/members` with `role: "viewer"` | Read-only visibility into team's sites and jobs. Intended for supervisors. |

**How team roles are checked:**
```python
def _require_team_admin_or_owner(ctx: UserContext, team_role: str | None) -> None:
    if ctx.role == "owner":       # org-level owner bypasses
        return
    if team_role != "admin":      # must be team admin
        raise HTTPException(403, "Team admin access required.")
```

The org-level `owner` always bypasses team-level checks. Org-level `admin` does NOT automatically get team admin access — they must be added to the team.

### 2.3 How Org Roles and Team Roles Interact

| Org Role | Team Membership | Effective Access |
|---|---|---|
| `owner` | Not required | Full access to everything. Bypasses team membership checks. |
| `admin` | Not required to *list* teams | Can see all teams. But must be team `admin` to modify team resources. |
| `admin` | Added as team `admin` | Full team management. |
| `annotator` | Added as team `member` | Can only see assigned jobs. Cannot see team sites or other jobs. |
| `annotator` | Not in any team | Can only see jobs directly assigned to them via `/jobs/mine`. |

---

## 3. Permission Matrix — Every Endpoint

### 3.1 Auth Endpoints (no role required, just valid JWT)

| Endpoint | Auth | Role Check | Notes |
|---|---|---|---|
| `POST /auth/sync` | JWT | None | Checks `email_verified` claim |
| `GET /users/me` | JWT + user context | None | |
| `PATCH /users/me` | JWT + user context | None | |
| `POST /org/` | JWT + user context | None | Anyone can create an org (if they don't have one) |
| `PATCH /org/` | JWT + user context | None | Creates org if none exists, otherwise updates |

### 3.2 Invitation Endpoints

| Endpoint | Auth | Role Check | Notes |
|---|---|---|---|
| `POST /org/invite` | JWT + org | `owner`, `admin`, `manager` | Checks `ctx.role` |
| `GET /invitations/{id}/details` | None | None | **PUBLIC ENDPOINT — no auth required.** Returns org name, email, role, inviter name. |
| `POST /invitations/{id}/accept` | JWT | None | Validates user email matches invitation email |

**Critical finding:** `GET /invitations/{id}/details` requires no authentication. Anyone with an invitation UUID can view the details. This is likely intentional (the invitee hasn't authenticated yet), but the UUID serves as a secret — if UUIDs are guessable or leaked, invitation details are exposed.

### 3.3 Organization Endpoints

| Endpoint | Auth | Role Check | Notes |
|---|---|---|---|
| `GET /org/members` | JWT + org | None | Any org member can list all members |
| `GET /org/invitations` | JWT + org | None | Any org member can list pending invitations |

**Finding:** No role check on member listing. An `annotator` can see all org members including emails.

### 3.4 Project Endpoints

| Endpoint | Auth | Role Check | Notes |
|---|---|---|---|
| `GET /projects` | JWT + org | None | Any org member |
| `POST /projects` | JWT + org | None | **No admin check — any org member can create projects** |
| `GET /projects/{id}` | JWT + org/user | None | Also allows access if user has a job in this project |
| `PATCH /projects/{id}` | JWT + org | None | **No admin check — any org member can modify projects** |
| `DELETE /projects/{id}` | JWT + org | None | **No admin check — any org member can delete projects** |

**Critical finding:** Project CRUD has no role checks. An `annotator` can create, modify, and delete projects including their `capture_config` (workflow definitions).

### 3.5 Job Endpoints (admin actions)

| Endpoint | Auth | Role Check | Notes |
|---|---|---|---|
| `GET /jobs` | JWT + org | None | Any org member can list all jobs |
| `POST /jobs` | JWT + org | None | **No admin check** |
| `POST /jobs/bulk` | JWT + org | `owner`, `admin` | Checked via `_require_admin()` |
| `GET /jobs/{id}` | JWT + org | None | Any org member |
| `POST /jobs/{id}/review` | JWT + org | `owner`, `admin` | |
| `PATCH /jobs/{id}/reassign` | JWT + org | `owner`, `admin` | |
| `POST /jobs/{id}/rework` | JWT + org | `owner`, `admin` | |
| `POST /jobs/{id}/resend` | JWT + org | `owner`, `admin` | |

**Finding:** Single job creation (`POST /jobs`) has no admin check but bulk creation does. Inconsistent.

### 3.6 Job Endpoints (field worker)

| Endpoint | Auth | Role Check | Notes |
|---|---|---|---|
| `GET /jobs/mine` | JWT + user | None | Filtered by `assigned_to == user_id` |
| `GET /jobs/{id}` | JWT + user | None | Filtered by `assigned_to == user_id` |
| `POST /jobs/{id}/submit` | JWT + user | None | Filtered by `assigned_to == user_id` |

These are secure — the `WHERE assigned_to = user_id` clause ensures users can only access their own jobs.

### 3.7 Team Endpoints

| Endpoint | Auth | Role Check | Notes |
|---|---|---|---|
| `GET /teams` | JWT + org | **Visibility filtered** | Owners/admins see all; others see only their teams |
| `POST /teams` | JWT + org | None | **Any org member can create a team** |
| `GET /teams/{id}` | JWT + org | None | Only checks `org_id` match |
| `PATCH /teams/{id}` | JWT + org | Org `owner` OR team `admin` | |
| `DELETE /teams/{id}` | JWT + org | Org `owner` only | |
| `POST /teams/{id}/members` | JWT + org | Org `owner` OR team `admin` | |
| `DELETE /teams/{id}/members/{uid}` | JWT + org | Org `owner` OR team `admin` | |

**Finding:** Any org member can create a team (`POST /teams`). No role check. An annotator could create their own team.

### 3.8 Site Endpoints (under teams)

| Endpoint | Auth | Role Check | Notes |
|---|---|---|---|
| `GET /teams/{id}/sites` | JWT + org | None | Any org member with org_id match |
| `POST /teams/{id}/sites` | JWT + org | Org `owner` OR team `admin` | |
| `POST /teams/{id}/sites/bulk` | JWT + org | Org `owner` OR team `admin` | |

### 3.9 Site Endpoints (flat)

| Endpoint | Auth | Role Check | Notes |
|---|---|---|---|
| `GET /sites/{id}` | JWT + org | None | Only checks `org_id` match |
| `PATCH /sites/{id}` | JWT + org | None | **No admin check — any org member can edit any site** |
| `DELETE /sites/{id}` | JWT + org | None | **No admin check — any org member can delete any site** |
| `POST /sites/{id}/transfer` | JWT + org | `owner`, `admin` | |

**Critical finding:** Flat site PATCH and DELETE have no role checks. Any org member can modify or delete any site.

---

## 4. Data Storage — Where Roles and Permissions Live

### 4.1 Database Tables

```
users
├── id (UUID, PK)
├── auth0_id (unique, indexed) — links to Auth0 identity
├── email (unique)
├── name, avatar_url
└── timestamps

organizations
├── id (UUID, PK)
├── name, slug (unique)
├── plan ("free" default)
└── timestamps

org_members                          ← ORG-LEVEL ROLES
├── id (UUID, PK)
├── org_id (FK → organizations)
├── user_id (FK → users)
├── role (String: "owner" | "admin" | "manager" | "annotator" | etc.)
├── invited_by (FK → users, nullable)
├── joined_at
└── UNIQUE(org_id, user_id)

teams
├── id (UUID, PK)
├── org_id (indexed)
├── name
├── created_by (FK → users)
└── timestamps

team_members                         ← TEAM-LEVEL ROLES
├── id (UUID, PK)
├── team_id (FK → teams, CASCADE)
├── user_id (FK → users)
├── role (String: "admin" | "member" | "viewer")
├── added_at
└── UNIQUE(team_id, user_id)

invitations
├── id (UUID, PK)
├── org_id (FK → organizations)
├── email (indexed)
├── role (String — role to assign on acceptance)
├── invited_by (FK → users)
├── status ("pending" | "accepted")
├── created_at, expires_at (7-day TTL)
└── UNIQUE(org_id, email)
```

### 4.2 How Roles Are Set

| Role Location | How It Gets Set | Can Be Changed Via |
|---|---|---|
| `org_members.role` | On org creation: `admin`. On invitation acceptance: whatever role was in the invitation. | Direct DB update only (no API endpoint to change org roles). |
| `team_members.role` | On team creation: creator gets `admin`. On member add: specified in request body. | No API endpoint to change team role after creation — must remove and re-add. |
| `invitations.role` | Set by inviter when calling `POST /org/invite`. Enum: `annotator`, `reviewer`, `viewer`, `manager`. | Can be changed by re-inviting (if expired/declined). |

**Finding:** There is no endpoint to change a user's org role or team role after it's been set. The only way to change roles is:
- Org role: Direct database update
- Team role: Remove member and re-add with new role

### 4.3 Where Auth0 Fits

```
Auth0 (external)                    Vizbot Database
┌─────────────────┐                ┌──────────────────┐
│ User Identity    │                │ users             │
│ - sub (auth0_id)│──── synced ───→│ - auth0_id        │
│ - email          │                │ - email           │
│ - name           │                │ - name            │
│ - picture        │                │ - avatar_url      │
│ - email_verified │                │                    │
│                  │                │ org_members        │
│ permissions: []  │  NOT USED      │ - role ← SOURCE   │
│                  │                │                    │
└─────────────────┘                │ team_members       │
                                   │ - role ← SOURCE   │
                                   └──────────────────┘
```

Auth0 handles ONLY authentication (proving who you are). ALL authorization (what you can do) is in the Vizbot database. Auth0's `permissions` array is empty and unused.

---

## 5. Request Authentication Flow (every API call)

```
1. Client sends: Authorization: Bearer <jwt>
                       │
2. HTTPBearer extracts token
                       │
3. get_current_user()
   ├── Fetch JWKS from Auth0 (cached)
   ├── Verify RS256 signature
   ├── Check audience = "https://api.annotate-vizbot.com"
   ├── Check issuer = "https://annotate-vizbot-dev.uk.auth0.com/"
   ├── Check expiry
   └── Return decoded payload (dict)
                       │
4. get_user_context()
   ├── Extract auth0_id from payload["sub"]
   ├── SELECT user FROM users WHERE auth0_id = ?
   │   └── 403 if not found ("User not synced")
   ├── SELECT org_member FROM org_members WHERE user_id = ? LIMIT 1
   └── Return UserContext(user_id, auth0_id, org_id, role)
                       │
5. Endpoint handler
   ├── _require_org(ctx) → 400 if no org
   ├── _require_admin(ctx) → 403 if role not in (owner, admin)
   │   OR
   ├── _require_team_admin_or_owner(ctx, team_role)
   │   ├── SELECT role FROM team_members WHERE team_id=? AND user_id=?
   │   ├── Org "owner" bypasses
   │   └── 403 if team role != "admin"
   └── Service layer query with org_id filter (data isolation)
```

---

## 6. Data Isolation

All data queries include `WHERE org_id = ?` to prevent cross-organization access. This is enforced at the service layer, not middleware. The `org_id` comes from the authenticated user's `OrgMember` record.

**How it works:**
- `get_user_context()` reads `org_id` from `org_members` table
- Every service function receives `org_id` as a parameter
- Every SQL query includes `WHERE ... org_id = org_id`

**Risk:** If a service function forgets to include the `org_id` filter, cross-org data access is possible. There is no middleware-level enforcement.

---

## 7. Summary of Findings for Review

### Critical

1. **Project CRUD has no role checks** — any org member (including annotators) can create, modify, and delete projects and their workflows.

2. **Flat site PATCH/DELETE has no role checks** — any org member can edit or delete any site in the org.

3. **Invitation details endpoint is unauthenticated** — `GET /invitations/{id}/details` is public. UUID is the only secret.

### Important

4. **No endpoint to change roles** — org roles and team roles cannot be updated via API. Requires direct DB access.

5. **Org creator gets `admin` role, not `owner`** — the `create_org` function sets role to `admin`. `owner` must be set manually in DB. This means the org creator doesn't have the highest privilege level by default.

6. **Role enum mismatch** — invitation roles (`annotator`, `reviewer`, `viewer`, `manager`) don't fully align with the roles checked in code (`owner`, `admin`). `reviewer` and `viewer` org roles have no special behavior.

7. **JWKS never refreshes** — cached forever in-memory. Key rotation requires process restart.

8. **Single job creation has no admin check** — `POST /jobs` can be called by any org member, but `POST /jobs/bulk` requires admin.

### Informational

9. **`OrgMember` query uses `LIMIT 1`** — if a user somehow has multiple org memberships, only the first one is used. The unique constraint should prevent this, but the LIMIT 1 masks potential data issues.

10. **No audit logging** — role changes, site transfers, job reviews, and member additions are not logged. There is no activity trail.

11. **No rate limiting** — all endpoints are unprotected against brute force or abuse.

12. **CORS allows all origins** — `allow_origins=["*"]` in production could be a concern depending on deployment.
