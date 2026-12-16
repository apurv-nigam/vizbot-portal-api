"""Tasks that depend on the job's site.

A task with ``"site_types": ["Outdoor (OD)"]`` is only given to jobs whose site has one of those types.

A workflow task marked ``"repeat_for": "opco"`` is a template. When a job is fetched it is replaced by
one copy per operator company (OPCO) on the job's site, so a site with two operators gets two tasks
and a site with none gets no task. Each copy has its own id, so its answers are stored separately.
"""
import re

SITE_TYPES_KEY = "site_types"
REPEAT_KEY = "repeat_for"
OPCO = "opco"
SEPARATOR = "__opco_"
DONE_STATUSES = ("submitted", "reviewed")


def opco_slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def _norm(value) -> str:
    return " ".join(value.split()).lower() if isinstance(value, str) else ""


def expand_repeated_tasks(capture_config: dict | None, site_opcos: list | None, submissions: dict | None, status: str | None, site_type: str | None = None) -> dict | None:
    tasks = (capture_config or {}).get("tasks") or []
    if not any(t.get(REPEAT_KEY) == OPCO or t.get(SITE_TYPES_KEY) for t in tasks):
        return capture_config
    done = status in DONE_STATUSES

    names: dict[str, str] = {}
    for name in site_opcos or []:
        if isinstance(name, str) and opco_slug(name):
            names.setdefault(opco_slug(name), name)

    expanded = []
    for task in tasks:
        allowed = [_norm(t) for t in task.get(SITE_TYPES_KEY) or [] if _norm(t)]
        fits_site = not allowed or _norm(site_type) in allowed
        if task.get(REPEAT_KEY) != OPCO:
            # A finished job keeps the tasks it has answers for, even if the site's type changed later.
            if (task.get("id") in (submissions or {})) if (done and allowed) else fits_site:
                expanded.append(task)
            continue
        prefix = f"{task['id']}{SEPARATOR}"
        slugs = list(names) if fits_site else []
        if done:
            # A finished job keeps the operators it was filled in for, even if the site's list changed later.
            answered = [key[len(prefix):] for key in (submissions or {}) if key.startswith(prefix)]
            slugs = [s for s in names if s in answered] + [s for s in answered if s not in names]
        for slug in slugs:
            name = names.get(slug) or slug.replace("_", " ").title()
            copy = {k: v for k, v in task.items() if k != REPEAT_KEY}
            copy["id"] = prefix + slug
            copy["name"] = f"{task.get('name') or 'Task'} – {name}"
            copy["repeat_value"] = name
            expanded.append(copy)
    return {**capture_config, "tasks": expanded}
