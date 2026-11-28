"""Load a small set of fictional demo data through the TaskFlow API.

Usage (with the API running):
    python scripts/seed_demo_data.py                       # http://127.0.0.1:8000
    python scripts/seed_demo_data.py --api http://127.0.0.1:8010

Uses only the standard library. People, emails and projects are fictional
(emails use the reserved example.com domain). Run it against an empty
database: users are unique by email, so a second run stops with HTTP 409.
"""

from __future__ import annotations

import argparse
import json
import urllib.request

USERS = [
    ("Alex Rivera", "alex.rivera@example.com"),
    ("Jordan Lee", "jordan.lee@example.com"),
    ("Sam Patel", "sam.patel@example.com"),
    ("Taylor Kim", "taylor.kim@example.com"),
]

# (owner index, title, description)
PROJECTS = [
    (0, "Website relaunch", "New marketing site with a headless CMS"),
    (1, "Data warehouse migration", "Move reporting from spreadsheets to a warehouse"),
    (2, "Mobile app beta", "Closed beta for the iOS and Android apps"),
    (3, "Customer onboarding", "Shorten time-to-first-value for new accounts"),
    (1, "Q1 reporting pack", "Monthly KPI pack for the leadership team"),
]

# (project index, title, status, priority, due date)
TASKS = [
    (0, "Finalise sitemap and page inventory", "DONE", "MEDIUM", "2026-12-02"),
    (0, "Migrate blog posts to the new CMS", "IN_PROGRESS", "HIGH", "2026-12-10"),
    (0, "Set up redirects for retired URLs", "TODO", "HIGH", "2026-12-12"),
    (0, "Accessibility review of templates", "TODO", "MEDIUM", "2026-12-15"),
    (1, "Model sales and returns fact tables", "IN_PROGRESS", "HIGH", "2026-12-08"),
    (1, "Write data-quality checks for orders", "TODO", "HIGH", "2026-12-11"),
    (1, "Document source-to-target mappings", "DONE", "LOW", "2026-11-30"),
    (1, "Schedule nightly loads", "TODO", "MEDIUM", "2026-12-18"),
    (2, "Fix login crash on Android 14", "IN_PROGRESS", "HIGH", "2026-12-05"),
    (2, "Invite second beta cohort", "TODO", "MEDIUM", "2026-12-09"),
    (2, "Collect beta feedback survey", "DONE", "LOW", "2026-11-29"),
    (3, "Draft welcome email sequence", "DONE", "MEDIUM", "2026-11-28"),
    (3, "Add in-app checklist for new accounts", "IN_PROGRESS", "MEDIUM", "2026-12-14"),
    (3, "Track activation rate in the dashboard", "TODO", "HIGH", "2026-12-16"),
    (4, "Reconcile November revenue", "TODO", "HIGH", "2026-12-04"),
    (4, "Refresh churn and retention charts", "TODO", "LOW", "2026-12-06"),
    (4, "Review KPI definitions with finance", "DONE", "MEDIUM", "2026-11-27"),
]


def _post(api: str, path: str, payload: dict) -> dict:
    request = urllib.request.Request(
        f"{api}{path}",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request) as response:
        return json.loads(response.read())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--api", default="http://127.0.0.1:8000", help="Base URL of the running API.")
    api = parser.parse_args().api.rstrip("/")

    user_ids = [_post(api, "/users", {"name": n, "email": e})["id"] for n, e in USERS]
    project_ids = [
        _post(api, "/projects", {"title": t, "description": d, "user_id": user_ids[o]})["id"]
        for o, t, d in PROJECTS
    ]
    for p, title, status, priority, due in TASKS:
        _post(
            api,
            "/tasks",
            {"title": title, "status": status, "priority": priority, "due_date": due, "project_id": project_ids[p]},
        )
    print(f"Created {len(USERS)} users, {len(PROJECTS)} projects and {len(TASKS)} tasks at {api}.")


if __name__ == "__main__":
    main()
