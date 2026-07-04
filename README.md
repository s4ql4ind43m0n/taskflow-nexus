# Task Manager API + React Dashboard

A FastAPI task manager backend with a modern React dashboard inspired by futuristic system panels, neon mission boards, and rank-style productivity feedback.

## Backend Setup

```bash
cd /Users/maryam/FastAPI/task-manager
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The API runs at:

```text
http://127.0.0.1:8000
```

Swagger docs are available at:

```text
http://127.0.0.1:8000/docs
```

## Frontend Setup

In a second terminal:

```bash
cd /Users/maryam/FastAPI/task-manager
npm install
npm run dev
```

The React app runs at:

```text
http://127.0.0.1:5173
```

## Frontend Environment

The frontend uses `http://127.0.0.1:8000` by default. To override it, create a `.env` file:

```bash
VITE_API_BASE_URL=http://127.0.0.1:8000
```

## Features

- Dashboard overview with users, projects, tasks, task status counts, and high-priority tasks.
- Users page with create, list, and delete actions.
- Projects page with create, user assignment, listing, delete, and user filtering.
- Tasks page with create, project assignment, status and priority filters, status updates, priority updates, and soft delete.
- Loading states, empty states, error toasts, success notifications, responsive sidebar navigation, glass panels, neon borders, and polished screenshot-ready dashboard styling.

## Tech Stack

- FastAPI
- SQLite
- SQLAlchemy
- React
- Vite
- TypeScript
- Tailwind CSS
- Axios
