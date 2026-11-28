from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import users, projects, tasks

# Tables are created and changed by Alembic migrations (migrations/), not here:
# run `alembic upgrade head` before starting the API.

app = FastAPI(
    title="Task Manager API",
    description="A REST API for managing users, projects, and tasks.",
    version="1.0.0",
)

allowed_origins = [
    "http://127.0.0.1:5173",
    "http://localhost:5173",
    "http://127.0.0.1:5174",
    "http://localhost:5174",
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


app.include_router(users.router)
app.include_router(projects.router)
app.include_router(tasks.router)
