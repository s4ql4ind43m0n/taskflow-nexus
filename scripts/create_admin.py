"""Create an admin account, or promote an existing user and set their password.

    python scripts/create_admin.py --email you@example.org --name "Your Name"

The password is read from the TASKFLOW_ADMIN_PASSWORD environment variable if
set, otherwise prompted for (not echoed). Uses DATABASE_URL like the API; run
`alembic upgrade head` first. Useful for a database that existed before
authentication was added (revision 0002), where nobody can log in yet.
"""

from __future__ import annotations

import argparse
import getpass
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pydantic import TypeAdapter, ValidationError  # noqa: E402
from sqlalchemy import func, select  # noqa: E402

from app import models, schemas  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.security import hash_password  # noqa: E402


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", default="Administrator")
    args = parser.parse_args(argv)

    try:
        email = TypeAdapter(schemas.Email).validate_python(args.email)
    except ValidationError:
        parser.error(f"not a valid email address: {args.email}")
    password = os.getenv("TASKFLOW_ADMIN_PASSWORD") or getpass.getpass("Password (min 8 characters): ")
    if len(password) < 8:
        parser.error("the password must be at least 8 characters")

    with SessionLocal() as db:
        user = db.scalar(select(models.User).where(func.lower(models.User.email) == email))
        if user is None:
            user = models.User(name=args.name, email=email)
            db.add(user)
            action = "Created"
        else:
            action = "Updated"
        user.role = models.ROLE_ADMIN
        user.password_hash = hash_password(password)
        db.commit()
        print(f"{action} admin {email} (id {user.id}).")


if __name__ == "__main__":
    main()
