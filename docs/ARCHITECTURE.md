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

## Auth

- Registration is one request that creates the user and the role profile in one transaction. `ADMIN` is not an accepted role there; `seed.py` creates admins.
- Every request loads the user row. The role in the token is never trusted, and a suspension or role change applies at once.
- Protect a route with `Depends(require_role(UserRole.DONOR))` from `app/api/deps.py`.
- Refresh tokens are signed JWTs with no server-side record, because the schema has no table for them. Logging out removes them from the browser only, so a stolen refresh token works until it expires or the account is suspended.
- The frontend keeps tokens in `localStorage`, because the app and the API are on different domains in production.

## Errors

Every error response is `{"error": {"code", "message", "fields"}}`. Services raise the classes in `app/core/errors.py`. `fields` maps a form field to its problem.

## Donations

- A donation starts as `PENDING_AI` with both allocations `CLOSED`. Approval sets the listing and its allocations to `ACTIVE` in one transaction, so nothing can be claimed before approval.
- Both allocation rows always exist, even at 0 portions, because unclaimed student portions can move to the NGO side later.
- Donors can edit only the pickup instructions. The AI check covers the other details, so changing them after approval would bypass it.
- Only an `ACTIVE` donation can be cancelled, because the state machine in the spec has no path from `PENDING_AI` to `CANCELLED`.
- Photos are checked by reading the file, not by trusting its name or declared type.
- The frontend reads and shows all times in India time, whatever the device is set to.

## Discovery

- `app/services/location.py` decides who may receive food (`get_receiver`) and holds the distance rules. `app/services/discovery.py` uses both. Notifications should use the same rules.
- Students see only student portions and verified NGOs see only NGO portions. The other side's quantity is never sent to them.
- A listing is visible while it is `ACTIVE`, before its deadline and inside the radius. The feed also hides food with no portions left, but its page still opens.
- Exact pickup instructions are shown to every eligible user, which is the default for that open decision in the spec.
- `PUT /location` updates the location of a student or an NGO. The spec asks for this but names no endpoint.

## Inventory and distribution

- `app/services/allocation.py` holds the only functions that move portions for a claim: `reserve`, `restore` and `collect`. Each is one conditional UPDATE, so simultaneous requests cannot oversell. They run inside the caller's transaction, so a claim and its portions are saved together.
- `app/services/transfer.py` moves unclaimed student portions to the NGO side, when the donor asks or when `pickup_deadline - RELEASE_LEAD_MINUTES` is reached. The total never changes. Reserved and collected portions never move.
- Student portions that come back after the timed release are released on the next run.
- A donation whose deadline is closer than `RELEASE_LEAD_MINUTES` when it is approved goes to NGOs almost at once. This follows the rule in the spec.
- Lock the listing before its allocations, and use `with_for_update(key_share=True)`. A plain `FOR UPDATE` would block the foreign key check of a new claim and could deadlock.
- The time-based jobs run every `SWEEP_SECONDS`.

## AI pipeline

- `app/services/ai_integration.py` is the only file that knows the AI contract. `AI_MOCK_MODE` switches between the mock and the real service, and `AI_MOCK_RESULT` sets the mock's answer.
- The `/ai/submissions` calls in the spec are methods of this adapter, not public API routes. Donors see the status on the listing.
- A background job runs every `AI_POLL_SECONDS`. It submits new listings and checks outstanding ones. After an outage the listing stays `PENDING_AI` and the next run tries again.
- A Postgres advisory lock keeps two backend instances from running the job together.

### Fallback text check

- When the AI service cannot be reached after every retry, or refuses or garbles a request, `TextFallback` checks the donation with the ML team's pipeline in `app/ml_pipeline`. The user asked for this on 2026-12-16. It extends the spec, which leaves such donations pending.
- It reads the food name and description only and never sees the photo. It approved "Paneer curry, smells bad" in a test, so it cannot publish anything. The user decided this on 2026-12-16.
- Its opinion is saved as `ai_review_note` and the listing becomes `NEEDS_REVIEW`. An admin approves or rejects it. If the AI service recovers first, its answer counts.
- Switch it off with `AI_FALLBACK_ENABLED=false`. It adds about 170 MB of memory once used.
- The `.joblib` model files run code when loaded, so replace them only with files from the ML team.

## Notifications

- `app/services/notification.py` adds rows inside the caller's transaction. Targeting uses the radius and NGO rules in `location.py`.
- Each type is sent once per user and listing, except the types about one claim (`REPEATABLE_TYPES`), because a listing can have many claims. The partial unique index enforces this.
- The app asks for new notifications every `NOTIFICATION_POLL_SECONDS`. The server sends that number with each answer.

## Local development

Local development uses Homebrew PostgreSQL 16 instead of Docker, approved on 2026-12-16. Production uses Supabase with the same migrations.

Row level security is on for every table, with no policies. Supabase serves the `public` schema over its own web API, and this closes it. The backend is the owner of the tables and is not affected. Every new table needs `ENABLE ROW LEVEL SECURITY` in its migration, and a test checks this.

## Reservation and collection

- `app/services/claim.py` locks the listing before every change, so everything that happens to one listing happens in order. Keep this order: listing first, then allocations and claims.
- The student limit counts reserved and collected portions on one listing. Cancelled ones do not count.
- An NGO can have one open request per listing. It holds no portions. If too few are left when the donor accepts, the request stays open.
- The receiver sees the pickup code only while the food is reserved. The donor's answers from the API never contain it. A donor can collect without a code, but a wrong code is refused.
- Nobody can cancel, accept or collect after the deadline. A cancellation in time returns the portions to the same channel.
- `close_listing` ends a listing in every case: cancelled, expired, or completed when the last portion is collected.

## Expiry, reports and admin

- The sweep in `app/services/expiry.py` expires active listings, and also pending ones that never got an answer. The spec does not mention those.
- Reserved claims become `EXPIRED`, which counts as not collected. Unanswered requests become `CANCELLED`.
- Reminders go out `PICKUP_REMINDER_MINUTES` before the deadline.
- `claims.cancelled_by_id` tells a person's own cancellations apart from the donor's, so the admin numbers are fair.
- Reports never suspend anyone. Suspending a donor also hides their donations.

## Added to the spec

- `NGO_REQUEST_RECEIVED` notification, because the spec has no type that tells a donor about a new request.
- `POST /claims/{id}/report`, `POST /listings/{id}/report` and the admin endpoints for donations. The spec asks for the features but names no endpoints.
