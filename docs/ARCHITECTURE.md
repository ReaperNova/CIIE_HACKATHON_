# Architecture

`MASTER_PROMPT.md` is the specification. This file records how the code implements it and the choices the spec left open to implementation.

## Layout

- `backend/app/api/v1`: route handlers. They validate input, call a service and shape the response.
- `backend/app/services`: all business logic.
- `backend/app/jobs`: periodic jobs that call services.
- `backend/app/models`: SQLAlchemy models. `backend/migrations` holds the matching Alembic migrations.
- `backend/app/core`: configuration and database access.
- `frontend/src`: `pages` use `hooks`, which call `services`, which call the API. `components/ui` is shadcn/ui code.

## Configuration

Every setting comes from the environment through `app/core/config.py`. `DATABASE_URL` and `JWT_SECRET` are required, and the rest have defaults.

## Database choices

- Enum columns are text with a CHECK constraint, not native Postgres enums, so a new value needs only a simple migration.
- Timestamps are `timestamptz`, stored in UTC.
- `listings.donor_id` and `claims.claimer_id` reference `users.id`.
- Inventory invariants are CHECK constraints on `distribution_allocations`, so a service bug cannot oversell. The sum may be lower than `allocated_quantity`, because expiry and late cancellation void portions.

The spec names these status columns but does not list all their values:

- `distribution_allocations.status`: `ACTIVE`, `CLOSED`
- `abuse_reports.status`: `OPEN`, `RESOLVED`, `DISMISSED`

## Known question for Phase 6

Notifications are unique per (user, listing, type), as the spec requires. A donor would therefore get only one `RESERVATION_CANCELLED` notification per listing, even if several students cancel.

## Local development

Local development uses Homebrew PostgreSQL 16 instead of Docker, approved on 2026-12-16. Production uses Supabase with the same migrations.
