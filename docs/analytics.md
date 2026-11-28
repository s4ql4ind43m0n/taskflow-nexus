# Analytics in TaskFlow Nexus

This note describes how task history is captured, how the dashboard metrics are computed, and how the same data could feed a data warehouse. It describes what the code in this repository does; the warehouse section is a design sketch, not something that is implemented here.

## 1. Two layers of data

| Layer | Tables | Written by | Answers |
| --- | --- | --- | --- |
| Current state | `users`, `projects`, `tasks` (with `created_at`, `updated_at`, `completed_at`, `due_date`, `is_deleted`) | `app/crud.py` | "What is open now?", "What is overdue?", "How long did finished tasks take?" |
| History | `task_events` | `app/crud.py` (`record_task_event`), in the same transaction as the change | "When did this task change status, and who changed it?", "How often are tasks reopened?" |

The dashboards read the current-state layer: one indexed `completed_at` column is cheaper to aggregate than replaying events. `task_events` is the audit trail and the source for anything the columns cannot express.

## 2. The event model

One row per change:

| Column | Meaning |
| --- | --- |
| `task_id` | The task (`ON DELETE CASCADE`) |
| `actor_id` | The signed-in user who made the change; `NULL` if that user was later deleted (`ON DELETE SET NULL`) |
| `event_type` | `created`, `status_changed`, `priority_changed`, `due_date_changed`, `project_changed`, `details_updated`, `deleted` |
| `old_value`, `new_value` | Text values before and after (dates as `YYYY-MM-DD`, ids as numbers). `created` carries the initial status; `details_updated` carries the changed field names, e.g. `title,description`; `deleted` has neither |
| `occurred_at` | UTC timestamp, indexed |

Rules the service layer follows:

- An update that does not change a value writes no event.
- A status change to `DONE` sets `tasks.completed_at` to the event time; any other status clears it, so a reopened task is not counted as completed until it is finished again.
- Every change sets `tasks.updated_at`.
- A soft delete writes `deleted`; hard deletes (project or user removal) delete the tasks and their events.

Revision `0003` back-fills one `created` event for each task that existed before the table, so every task has at least one event. Earlier changes were never recorded and are not invented.

In the default demo dataset (seed `20261127`) the 7,354 events break down as 2,400 `created`, 4,406 `status_changed`, 324 `priority_changed`, 150 `due_date_changed` and 74 `deleted`.

## 3. Metrics and their SQL

All metric code is in `app/reports.py` and uses SQLAlchemy Core expressions, so one implementation runs on SQLite and PostgreSQL. The SQL below is the PostgreSQL shape of what SQLAlchemy emits, simplified for reading (`:as_of` is the report date, `:owner` restricts to one user's projects in the personal reports).

**Summary counts** (one pass over the table):

```sql
SELECT count(t.id)                                                        AS tasks,
       sum(CASE WHEN t.status <> 'DONE' THEN 1 ELSE 0 END)                AS open_tasks,
       sum(CASE WHEN t.status = 'IN_PROGRESS' THEN 1 ELSE 0 END)          AS in_progress_tasks,
       sum(CASE WHEN t.status = 'DONE' THEN 1 ELSE 0 END)                 AS done_tasks,
       sum(CASE WHEN t.status <> 'DONE' AND t.due_date IS NOT NULL
                 AND t.due_date < :as_of THEN 1 ELSE 0 END)               AS overdue_tasks,
       sum(CASE WHEN t.completed_at >= :as_of - interval '30 days'
                 AND t.completed_at <  :as_of + interval '1 day'
                THEN 1 ELSE 0 END)                                        AS completed_last_30_days
FROM tasks t
WHERE t.is_deleted IS false
  -- personal reports only:
  AND t.project_id IN (SELECT id FROM projects WHERE user_id = :owner);
```

Completion rate is `done_tasks / tasks`, computed in Python and rounded to four decimals.

**Cycle time** (median of created → completed):

```sql
SELECT EXTRACT(EPOCH FROM t.completed_at) - EXTRACT(EPOCH FROM t.created_at)
FROM tasks t
WHERE t.is_deleted IS false AND t.status = 'DONE' AND t.completed_at IS NOT NULL;
```

The durations are returned and the median is taken with Python's `statistics.median`, because SQLite has no `percentile_cont`. On SQLite the epoch expression is `(julianday(col) - 2440587.5) * 86400.0`.

**Weekly trend** (created and completed per ISO week, Monday start, UTC):

```sql
SELECT CAST(date_trunc('week', timezone('UTC', t.created_at)) AS DATE) AS week_start,
       count(t.id)
FROM tasks t
WHERE t.is_deleted IS false
  AND t.created_at >= :first_monday AND t.created_at < :monday_after_as_of
GROUP BY 1;
-- the same query on completed_at for "completed"
```

On SQLite the bucket is `date(col, '-6 days', 'weekday 1')` (the Monday on or before the date). Weeks with no rows are filled with zero in Python. These two expressions are the only dialect-specific SQL; they are SQLAlchemy `FunctionElement` subclasses with a `@compiles` function per dialect.

**Workload per user** joins two grouped subqueries (task counts by project owner, project counts by owner) to `users` with outer joins, so users without projects appear with zeros. **Project progress** outer-joins non-deleted tasks to projects and groups by project. **Overdue** and **upcoming** lists join tasks to their project and owner, filter, order by due date and apply a limit, with the total counted separately.

**Checking the two databases agree.** The tests assert exact numbers on a hand-built dataset on both databases (CI runs the suite on SQLite and on PostgreSQL 17). On the 2,400-task demo dataset, all eleven report endpoints returned byte-identical JSON on SQLite and PostgreSQL when this was written.

## 4. Feeding a warehouse (design sketch, not implemented)

The schema already has what an incremental load needs:

- `task_events` is append-only with an increasing `id` and an indexed `occurred_at`, so it can be extracted incrementally with a high-water mark (`WHERE id > :last_loaded_id`) and loaded as a fact table at event grain.
- `tasks.updated_at` changes on every edit, so a snapshot of current task state can be extracted with `WHERE updated_at > :last_run` (soft deletes included, because they set `updated_at` too). Hard deletes are not visible this way; a warehouse would need either a full reconciliation or a delete log.
- `users` and `projects` are small and can be copied in full as dimensions. `users.password_hash` must be excluded from any export.

A possible dimensional model: `fact_task_event` (one row per event, with task, project, owner and actor keys and the event date), `fact_task_snapshot` (one row per task per day, from the current-state extract), and `dim_user`, `dim_project`, `dim_date`. Metrics such as cycle time, time spent in each status or reopen rate could then be computed in the warehouse from events, instead of on the operational database for every dashboard request.

Things that would need to change before doing this for real: a stable export job (none exists here), handling of hard deletes, and agreement on time zones (everything here is stored and bucketed in UTC).

## 5. Reproducible numbers

`scripts/generate_demo_data.py` builds the same dataset for the same seed and anchor date and prints a SHA-256 fingerprint over every loaded row except password hashes (which are salted). With the defaults the fingerprint is `e56ef17c0dc3aafd7953a3dc600194df45202a379bf3c868a2612229fa3b10e4` on both SQLite and PostgreSQL. Because every report accepts `as_of`, the figures for the anchor date are fixed, and the CI smoke test (`scripts/smoke_check.py`) checks them against a freshly built Docker Compose stack.
