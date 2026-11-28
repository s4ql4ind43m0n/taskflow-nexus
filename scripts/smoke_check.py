"""End-to-end check of a running API loaded with the default demo dataset.

    python scripts/generate_demo_data.py --reset      # seed 20261127, anchor 2026-11-27
    python scripts/smoke_check.py --api http://127.0.0.1:8000

Logs in as the demo admin and the demo member, calls report endpoints for the
anchor date and compares them with the values the generator produces. Also
checks that a member is refused the admin reports (403) and that requests
without a token are refused (401). Standard library only; exits non-zero on
the first mismatch. Used by the Docker Compose job in CI.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request

AS_OF = "2026-11-27"
EXPECTED_ADMIN = {
    "users": 25,
    "projects": 40,
    "tasks": 2326,
    "open_tasks": 372,
    "done_tasks": 1954,
    "overdue_tasks": 129,
    "completion_rate": 0.8401,
    "median_cycle_time_days": 6.25,
    "completed_last_30_days": 731,
}
EXPECTED_MEMBER = {"projects": 3, "tasks": 329, "done_tasks": 282, "overdue_tasks": 18, "due_next_7_days": 7}


def request(api: str, path: str, token: str | None = None, form: dict | None = None) -> tuple[int, dict]:
    data = urllib.parse.urlencode(form).encode() if form else None
    req = urllib.request.Request(f"{api}{path}", data=data)
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read() or b"{}")


def check(label: str, actual: object, expected: object) -> None:
    status = "ok" if actual == expected else "MISMATCH"
    print(f"{status:8} {label}: {actual!r}" + ("" if actual == expected else f" (expected {expected!r})"))
    if actual != expected:
        sys.exit(1)


def login(api: str, email: str, password: str) -> str:
    status, body = request(api, "/auth/login", form={"username": email, "password": password})
    check(f"login {email}", status, 200)
    return body["access_token"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    api = parser.parse_args().api.rstrip("/")

    check("no token -> 401", request(api, "/tasks")[0], 401)
    check("bad password -> 401", request(api, "/auth/login", form={"username": "admin@example.com", "password": "nope"})[0], 401)

    admin = login(api, "admin@example.com", "demo-admin-2026")
    status, summary = request(api, f"/reports/admin/summary?as_of={AS_OF}", admin)
    check("admin summary status", status, 200)
    for key, value in EXPECTED_ADMIN.items():
        check(f"admin {key}", summary[key], value)
    status, trend = request(api, f"/reports/admin/trend?as_of={AS_OF}&weeks=26", admin)
    check("admin trend weeks", len(trend["points"]), 26)
    status, workload = request(api, f"/reports/admin/workload?as_of={AS_OF}", admin)
    check("workload rows", len(workload), 25)
    check("workload open total", sum(r["open_tasks"] for r in workload), EXPECTED_ADMIN["open_tasks"])

    member = login(api, "alex.rivera@example.com", "demo-member-2026")
    status, mine = request(api, f"/reports/me/summary?as_of={AS_OF}", member)
    check("member summary status", status, 200)
    for key, value in EXPECTED_MEMBER.items():
        check(f"member {key}", mine[key], value)
    check("member -> admin report 403", request(api, f"/reports/admin/summary?as_of={AS_OF}", member)[0], 403)
    check("member -> /users 403", request(api, "/users", member)[0], 403)
    status, projects = request(api, "/projects", member)
    check("member sees own projects only", projects["total"], EXPECTED_MEMBER["projects"])
    print("Smoke check passed.")


if __name__ == "__main__":
    main()
