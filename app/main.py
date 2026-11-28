import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import auth, projects, reports, tasks, users

# Tables are created and changed by Alembic migrations (migrations/), not here:
# run `alembic upgrade head` before starting the API.

app = FastAPI(
    title="Task Manager API",
    description=(
        "A REST API for managing users, projects and tasks, with JWT authentication, "
        "role-based access (admin, member), a task event history and dashboard reports."
    ),
    version="2.0.0",
)

DEFAULT_CORS_ORIGINS = [
    "http://127.0.0.1:5173",
    "http://localhost:5173",
    "http://127.0.0.1:5174",
    "http://localhost:5174",
]
# Comma-separated list, for example "https://tasks.example.com,http://localhost:5173".
allowed_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", ",".join(DEFAULT_CORS_ORIGINS)).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {"message": "Welcome to Task Manager API"}


app.include_router(auth.router)
app.include_router(users.router)
app.include_router(projects.router)
app.include_router(tasks.router)
app.include_router(reports.router)
