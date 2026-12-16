# SecondServe — Master Prompt

> Single source of truth for building SecondServe. This document merges
> the original product spec (2026-12-16) with the architecture-review
> gaps, each resolved with an explicit default. Where a default is marked
> CONFIGURABLE, implement it as an environment/config value, never a
> hardcoded constant in business logic. Where a decision is marked
> OPEN, do not implement either option until the product owner decides.
>
> Paste this whole document as the prompt for any new development
> session/agent. Do not rely on earlier drafts or the scrapped v1.

---

Act as a Senior Software Architect, Full-Stack Developer and Technical
Product Engineer. Build SecondServe, an AI-powered hyperlocal surplus
food redistribution platform connecting donors (college canteens,
restaurants, event organizers, food vendors) with student receivers
(individual portions) and NGO receivers (bulk collection).

Build a modular, maintainable, scalable application emphasising usability,
reliable food distribution, location-based discovery and inventory
management.

**Strict rules**

1. Follow this document exactly. Do not introduce features, change
   product decisions or expand scope without discussing first.
2. Develop incrementally in the phases in §19. Before each phase:
   explain what you will build, which files are affected, and the
   expected outcome — then wait for approval before proceeding.
3. Inspect the existing repository before changing anything. Do not
   overwrite working implementations.
4. Business logic lives in service modules, never in route handlers.
5. The AI pipeline is external (another team). Integrate through the
   contract in §10 only. Never implement or redesign it internally.
6. No delivery service. Students self-collect; NGOs arrange transport.
7. AI approval is required before publishing, and never certifies food
   safety. The donor is responsible for accurate information and safe
   handling.
8. All secrets/URLs in environment variables. Never commit credentials.

---

## 1. Problem and solution

Good cooked food is wasted because nearby people and organisations do
not know about its availability in time. Canteens, restaurants and event
organisers frequently have surplus; students need affordable/free food;
NGOs need food for community distribution; donors need to move surplus
before expiry. WhatsApp-style communication is unstructured and provides
no inventory management, location discovery or reservation tracking.

SecondServe: donor posts surplus → external AI pipeline evaluates →
on approval, eligible nearby registered receivers are notified →
students reserve small quantities and self-collect; NGOs request bulk
quantities, donor confirms, NGO collects with its own transport.
Collection records are tracked end to end.

## 2. Finalised stack

**Frontend** (Vercel): React, Vite, TypeScript, Tailwind CSS, shadcn/ui,
Lucide React, React Router, Axios, TanStack Query.
Responsibilities: landing, role selection, auth UI, donor/student/NGO
dashboards, listings, donation creation, location selection,
notifications UI, reservation management.

**Backend** (Render): Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0,
Alembic, JWT auth, secure password hashing (argon2 or bcrypt).
Modular monolithic architecture.

**Database**: PostgreSQL on Supabase, SQLAlchemy ORM, UUID primary keys,
JSONB where appropriate, `timestamptz` everywhere (store UTC, render
Asia/Kolkata in the frontend).

**Image storage** [GAP RESOLVED]: Supabase Storage bucket. Render's
filesystem is ephemeral, so never store uploads on local disk in
production. Backend validates file type/size (CONFIGURABLE max,
default 5 MB, jpg/png/webp), uploads with the service key from env,
stores only `image_url` in Postgres.

**Location**: Browser Geolocation API + Leaflet + OpenStreetMap;
manual map selection when permission is denied. Store latitude,
longitude, address, pickup instructions. Distance via haversine SQL
initially; add PostGIS only if query performance demands it
[GAP RESOLVED — do not add PostGIS pre-emptively].

**Notifications**: PostgreSQL-backed in-app notifications, FastAPI
notification service, frontend polling (CONFIGURABLE interval,
default 30 s). Future: WebSockets, browser push. No WhatsApp/SMS in v1.

**AI**: external service, contract in §10, mock adapter for dev/demo.

**Local development** [GAP RESOLVED]: Docker Postgres locally (or a
Supabase dev project); identical Alembic migrations in every
environment. `.env.example` documents every variable.

## 3. Entry point and roles

Landing page: **SecondServe** — "Give surplus food a second chance."
Three role cards:

1. **DONOR** — "Have surplus food? Share it with nearby students and
   organizations." CTA: Continue as Donor.
2. **RECEIVER – NGO** — "Collect surplus food in bulk and distribute it
   to communities." CTA: Continue as NGO.
3. **RECEIVER – STUDENT** — "Discover and collect free surplus food
   available near you." CTA: Continue as Student.

Each leads to its registration/login flow. Role is stored on the user
record, bound at registration together with the role profile in one
transaction, and enforced by the backend on every request. A user must
never change role by manipulating frontend requests; the JWT role claim
is a hint only — always re-check the DB user row.

Roles: `DONOR`, `STUDENT`, `NGO`, `ADMIN`.

**Auth** [GAP RESOLVED]: email + password, short-lived JWT access token
+ refresh token, hashed passwords, `account_status`
(ACTIVE / SUSPENDED). First admin is created by `seed.py` from env
credentials (`ADMIN_EMAIL`, `ADMIN_PASSWORD`) — never a public
registration path for ADMIN.

## 4. Donor workflow

After login, donor dashboard. Create donation with:

1. Food photograph (required, §2 image storage).
2. Food name/type.
3. Description (optional).
4. **Total quantity in portions** [GAP RESOLVED — was missing from the
   spec; allocation is impossible without it].
5. **Distribution split**: student allocation + NGO allocation, must
   sum exactly to total quantity; either side may be 0. Validated
   server-side.
6. Prepared-at time.
7. **Pickup deadline** (= donor-estimated expiry) [GAP RESOLVED: one
   field, `pickup_deadline`, in v1]. Validate `prepared_at <
   pickup_deadline` and deadline in the future at submission.
8. Pickup location: current location (geolocation) or manual map pin.
   Store latitude, longitude, address.
9. Specific pickup point / instructions (e.g. "Main Canteen, Ground
   Floor").

On submit: listing stored as `PENDING_AI`, sent to the AI pipeline
(§10), published only on approval, then eligible nearby receivers are
notified (§8). Donor can view AI status, active donations and inventory,
and cancel a donation (cancellation restores/voids inventory and
notifies affected claimers).

## 5. Distribution channels and split inventory

- **Individual**: available to eligible students, small quantities.
- **NGO bulk**: available to verified NGOs only, large quantities.
- **Split**: donor divides total between channels at creation.
  Separate `distribution_allocations` rows (STUDENT / NGO). Students
  and NGOs can never reserve the same portions.

**Remaining-food redistribution** [GAP RESOLVED — trigger was
undefined]: unclaimed student allocation becomes available for NGO bulk
collection when **either** the release time is reached
(`pickup_deadline − RELEASE_LEAD_MINUTES`, CONFIGURABLE, default 60)
**or** the donor triggers release manually. A periodic backend job
checks for due releases. The transfer is one transaction: decrement
student allocation `available_quantity` and `allocated_quantity`,
increment NGO allocation `available_quantity` and
`allocated_quantity` by the same amount, notify eligible NGOs.
Never create duplicate inventory; never move reserved/collected
portions; never transfer after the pickup deadline.

## 6. Receiver workflows

**Student**: register/login → nearby feed, listing details (photo, food
info, prepared/expiry, pickup location + distance, available portions)
→ reserve small quantity instantly (§9) → confirmation + pickup
instructions → self-collect → history. Configurable claiming limits
[GAP RESOLVED defaults]: max 2 portions per listing
(`STUDENT_MAX_PER_LISTING`), no commercial bulk claiming,
no-reselling policy accepted at registration.

**NGO**: register with organisation profile (name, registration
number, location, authorised representative) → verification status
starts `PENDING`; only `VERIFIED` NGOs get bulk privileges and bulk
notifications → browse bulk donations → request quantity → donor
confirms (§9) → collection instructions → own transport → collection
recorded → history. No commercial resale; community distribution only.

## 7. Location-based discovery

Donors set exact pickup coordinates per listing. Students/NGOs set
location at registration (geolocation, manual pin, or
college/organisation location) and can update it.

On AI approval: find eligible students within student radius and
verified NGOs within NGO radius of the listing, check role/eligibility
(and channel allocation > 0), create notifications, show the listing in
their dashboards. Radii CONFIGURABLE [GAP RESOLVED defaults]:
`STUDENT_RADIUS_KM=3`, `NGO_RADIUS_KM=10`. Never hardcode a permanent
radius. Receivers see pickup location and distance from their location.
Exact pickup point/instructions are shown on the listing; if privacy
concerns arise, gate exact instructions behind a confirmed reservation
(OPEN decision, default: show to logged-in eligible users).

## 8. Notifications

Dedicated module + table. Types: `NEW_FOOD_STUDENT`, `NEW_FOOD_NGO`,
`RESERVATION_CONFIRMED`, `NGO_ALLOCATION_ACCEPTED`,
`NGO_ALLOCATION_REJECTED`, `DONATION_EXPIRED`, `PICKUP_REMINDER`,
`COLLECTION_COMPLETED`, `RESERVATION_CANCELLED`,
`STUDENT_ALLOCATION_RELEASED`, `DONATION_CANCELLED`.

Student example: "New Food Available! Paneer Thali · 40 portions ·
KES College Canteen · Pickup by 4 PM — View Food."
NGO example: "New Bulk Food Donation Available! Paneer Thali ·
60 portions · KES College Canteen · Pickup by 4 PM — View Donation."

Rules: only eligible receivers (role, verification, radius, channel
allocation > 0); deduplicate per (user, listing, type); polling
frontend; mark-read endpoint. No WhatsApp/SMS in v1.

## 9. Reservation and collection

**State machines** [GAP RESOLVED]:

- Listing: `PENDING_AI → ACTIVE | AI_REJECTED`; `ACTIVE → EXPIRED |
  CANCELLED | COMPLETED`.
- Claim: student `RESERVED → COLLECTED | CANCELLED | EXPIRED`;
  NGO `REQUESTED → RESERVED | REJECTED | CANCELLED`, then
  `RESERVED → COLLECTED | CANCELLED | EXPIRED`.

**Student reservation** (instant): open listing → request portions →
backend checks role, limits, listing ACTIVE and not past deadline →
atomic inventory decrement + claim creation in one transaction →
confirmation with pickup instructions → student self-collects.

**NGO reservation** (donor-confirmed): NGO requests quantity (claim
`REQUESTED`, **no inventory held yet**) → donor accepts or rejects →
on acceptance, atomic conditional decrement; if insufficient remains
(another acceptance won the race), acceptance fails cleanly with a
clear error and the claim stays REQUESTED/rejectable → NGO notified →
representative collects.

**Collection verification** [GAP RESOLVED]: donor marks the claim
collected from the donor dashboard. Each claim also gets a short
pickup code shown to the receiver; donor may enter it to confirm the
right person (code optional in UI, enforced single-use in backend).

**Cancellation**: receiver or donor cancels before deadline →
inventory restored atomically to the same allocation **only if** the
listing is still ACTIVE and before deadline; otherwise portions are
void (expired food never returns to available). Counterpart notified.

## 10. External AI integration contract

The pipeline is built by another team. Integrate behind an adapter
interface (`ai_integration_service`) with two implementations:
`MockAIClient` (dev/demo, deterministic approve/reject by config) and
`HttpAIClient` (real endpoint from `AI_PIPELINE_URL` +
`AI_PIPELINE_API_KEY` env vars). Switching is config-only.

Proposed contract (confirm with the AI team; adapt the adapter, not
the rest of the system):

- `POST /submissions` — {listing_id, food_name, description,
  image_url, prepared_at, pickup_deadline, total_quantity, location}
  → {submission_id, status: PENDING}
- `GET /submissions/{submission_id}` →
  {status: PENDING | APPROVED | REJECTED | NEEDS_REVIEW, reason?}

Behaviour: listing stays `PENDING_AI` until APPROVED; REJECTED →
`AI_REJECTED` with reason shown to donor; NEEDS_REVIEW stays pending
with donor-visible status; timeout/network failure leaves `PENDING_AI`
with retry (CONFIGURABLE attempts/backoff) and **never auto-publishes**.
Store `ai_submission_id`, `ai_approval_status`, `ai_rejection_reason`
on the listing. Poll status from a backend job; webhook support can be
added later without schema change. AI approval never certifies safety.

## 11. Inventory management (core correctness)

Each allocation tracks allocated / available / reserved / collected.
Invariants, enforced with DB check constraints + transactions:

- No negative quantities; no overselling; no duplicate allocation.
- `available + reserved + collected <= allocated` per allocation
  (transfer adjusts `allocated` on both sides atomically).
- Reservation creation and inventory reduction in the same transaction.
- Atomic conditional update pattern:

```sql
UPDATE distribution_allocations
SET available_quantity = available_quantity - :qty,
    reserved_quantity  = reserved_quantity + :qty
WHERE id = :allocation_id
  AND available_quantity >= :qty
  AND status = 'ACTIVE'
RETURNING id;
-- 0 rows returned => insufficient portions, fail the claim cleanly
```

Collection moves reserved → collected. Cancellation restores
reserved → available (only pre-deadline, §9). Expiry voids available
and uncollected reserved portions. Concurrent-reservation and
split/transfer tests are mandatory (§18).

## 12. Food safety and expiry

Donor provides prepared-at and pickup deadline; AI evaluates; app
stores and displays both. Backend rules: expired food never appears in
active listings, cannot be reserved, cannot be collected after the
deadline; a periodic job marks listings/claims EXPIRED and notifies;
donor cancellation updates inventory and notifies claimers. Never claim
AI approval guarantees safety; donor remains responsible.

**OPEN decision — diet/allergen fields**: the original spec has no
diet-type or allergen fields. Do not add them silently. If the product
owner approves, add `diet_type` (VEG/VEGAN/NON_VEG) and allergen tags
to listings plus receiver-side filters as a defined schema change.
Default until decided: not implemented.

## 13. Anti-reselling and accountability

Students: claiming limits, no bulk claiming, no-reselling acceptance.
NGOs: verification, authorised representatives, bulk privileges tied
to verification, no resale, community purpose. Track repeated
uncollected reservations, suspicious bulk claiming, repeated
cancellations, misuse reports (`abuse_reports` table). Admins
investigate; **no automatic suspension on unverified complaints**.
All limits CONFIGURABLE.

## 14. Database schema

Core tables (UUID PKs, FKs, indexes, constraints):

- `users`: id, name, email (unique), password_hash, role
  (DONOR/STUDENT/NGO/ADMIN), account_status, created_at, updated_at.
- `donor_profiles`: id, user_id FK unique, organisation_name,
  contact_information, created_at.
- `student_profiles`: id, user_id FK unique, college_name, latitude,
  longitude, address, created_at.
- `ngo_profiles`: id, user_id FK unique, organisation_name,
  registration_number, verification_status
  (PENDING/VERIFIED/REJECTED), authorised_representative, latitude,
  longitude, address, created_at.
- `listings`: id, donor_id FK, food_name, description, image_url,
  prepared_at, pickup_deadline, pickup_address, pickup_instructions,
  latitude, longitude, total_quantity, status, ai_approval_status,
  ai_submission_id, ai_rejection_reason, created_at, updated_at.
- `distribution_allocations`: id, listing_id FK, allocation_type
  (STUDENT/NGO), allocated_quantity, available_quantity,
  reserved_quantity, collected_quantity, status;
  UNIQUE(listing_id, allocation_type); quantity check constraints.
- `claims`: id, listing_id FK, allocation_id FK, claimer_id FK,
  quantity, status, pickup_code, claimed_at, collected_at, created_at.
- `notifications`: id, user_id FK, listing_id FK nullable,
  notification_type, title, message, is_read, created_at;
  dedupe index on (user_id, listing_id, notification_type).
- `abuse_reports`: id, reported_user_id FK, reporter_id FK,
  listing_id FK nullable, reason, status, created_at.

Indexes: listings(status, pickup_deadline), listings(latitude,
longitude), notifications(user_id, is_read, created_at),
claims(claimer_id, status), claims(allocation_id, status).

## 15. Frontend pages

Public: landing with three role cards, login, registration (per role).
Donor: dashboard, create donation (photo upload, details, total +
split, prepared/deadline, map location picker), AI status, active
donations, inventory management, incoming NGO requests, mark collected.
Student: dashboard, nearby feed, listing detail, notifications,
reserve, collection info, history.
NGO: dashboard, nearby bulk donations, detail, allocation request,
collection info, notifications, history.
Admin: user management, NGO verification queue, abuse reports,
donation monitoring.

Design: deep green primary, warm cream secondary, orange accent,
rounded cards, clear typography, Lucide icons, mobile-first
responsive, distinct role workflows on one design system, no generic
admin-template look. Landing communicates the three categories
immediately.

## 16. Project structure

```
backend/
  app/
    main.py
    api/v1/      auth, donors, students, ngos, listings, allocations,
                 claims, notifications, location, admin, ai_integration
    core/        config, database, security
    models/      user, donor, student, ngo, listing, allocation,
                 claim, notification, abuse_report
    schemas/     auth, user, listing, allocation, claim, notification
    services/    auth, listing, allocation, claim, notification,
                 location, ai_integration, expiry, transfer
    jobs/        expiry sweep, allocation release, ai status polling
  tests/  migrations/  seed.py  requirements.txt  .env.example
frontend/
  src/  components/ pages/ layouts/ hooks/ services/ context/ utils/
  package.json  .env.example
docs/  MASTER_PROMPT.md  ARCHITECTURE.md
```

## 17. API design (`/api/v1`)

Auth: `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`,
`GET /auth/me`.
Listings: `POST /listings` (multipart incl. photo + split),
`GET /listings`, `GET /listings/nearby`, `GET /listings/{id}`,
`PATCH /listings/{id}`, `DELETE /listings/{id}` (cancel),
`POST /listings/{id}/release-student-allocation` (manual transfer).
AI: `POST /ai/submissions`, `GET /ai/submissions/{id}/status`
(internal adapter surface; donor sees status via listing).
Allocations: `GET /allocations`, `POST /allocations/{id}/accept`
(NGO request acceptance by donor — see claims).
Claims: `POST /claims`, `GET /claims/my`, `GET /claims/incoming`
(donor), `POST /claims/{id}/accept`, `POST /claims/{id}/reject`,
`POST /claims/{id}/cancel`, `POST /claims/{id}/collect`.
Notifications: `GET /notifications`, `PATCH /notifications/{id}/read`,
`PATCH /notifications/read-all`.
Admin: `GET /admin/ngos/pending`, `PATCH /admin/ngos/{id}/verify`,
`GET /admin/reports`, `PATCH /admin/reports/{id}`,
`GET /admin/users`, `PATCH /admin/users/{id}/status`.

Proper authorisation per role on every endpoint, Pydantic validation,
consistent error shape, correct HTTP status codes (409 for
insufficient inventory / invalid state transitions).

## 18. Testing (Pytest + FastAPI TestClient, real Postgres test DB)

Mandatory: registration; role authorisation (incl. role-escalation
attempts); donor listing creation incl. split-sum validation; image
upload validation; AI mock approve/reject/review/timeout handling;
location discovery + radius config; student + NGO notification
targeting and dedupe; student claim limits; NGO bulk request →
donor accept/reject; split distribution isolation; student→NGO
transfer (timed + manual, no duplication); atomic inventory;
**concurrent reservations for the last portions (exactly one wins)**;
cancellation restoration rules; expiry validation and sweep;
collection tracking + pickup code single-use; NGO verification gating.
Inventory consistency and student/NGO distribution correctness are the
highest-priority tests.

## 19. Development phases (approval gate before each)

1. **Foundation**: repo setup, frontend/backend scaffolds, DB config,
   models, initial migration, health check, test setup, env examples.
2. **Auth and roles**: landing, three registration flows, login,
   refresh, role-based access, admin seed.
3. **Donor workflow**: donation form, photo upload to Supabase Storage,
   total + split, times, map location, AI adapter + mock, status UI.
4. **Receiver workflow**: student/NGO dashboards, nearby discovery,
   distance filtering, listing details.
5. **Distribution**: allocations, split isolation, student→NGO
   transfer, inventory invariants.
6. **Notifications**: in-app system, location targeting, polling UI.
7. **Reservation and collection**: student instant claims, NGO
   request/accept, pickup codes, collection, cancellation, expiry job.
8. **Testing and deployment**: full test pass, frontend integration,
   Vercel + Render + Supabase deployment, env verification, demo seed.

## 20. Configuration (env, with defaults)

`DATABASE_URL`, `JWT_SECRET`, `ACCESS_TOKEN_MINUTES`,
`REFRESH_TOKEN_DAYS`, `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`,
`SUPABASE_IMAGE_BUCKET`, `AI_PIPELINE_URL`, `AI_PIPELINE_API_KEY`,
`AI_MOCK_MODE`, `STUDENT_RADIUS_KM=3`, `NGO_RADIUS_KM=10`,
`STUDENT_MAX_PER_LISTING=2`, `RELEASE_LEAD_MINUTES=60`,
`NOTIFICATION_POLL_SECONDS=30`, `MAX_IMAGE_MB=5`,
`ADMIN_EMAIL`, `ADMIN_PASSWORD`, `CORS_ORIGINS`.

## 21. Final expected workflow (acceptance scenario)

1. User opens SecondServe, sees Donor / NGO / Student cards.
2. Donor logs in, uploads photo, enters food, total quantity and
   student/NGO split, prepared time, pickup deadline, pickup location.
3. Submission goes to the external AI pipeline; listing is PENDING_AI.
4. AI approves → listing ACTIVE.
5. Nearby students notified (individual allocation); nearby verified
   NGOs notified (bulk allocation).
6. Students reserve small quantities instantly; NGOs request bulk,
   donor confirms, inventory decrements atomically per channel.
7. Unclaimed student allocation releases to NGO availability at the
   configured lead time or donor trigger, without duplicating stock.
8. Students self-collect; NGOs collect with their own transport;
   donor marks collection (pickup code optional check).
9. Expired listings/claims are swept and notified; records complete.

**Build exactly this product. Prioritise correctness, usability and
reliable food redistribution over unnecessary complexity.**
