# SecondServe

Give surplus food a second chance. SecondServe connects donors with surplus food to nearby students and NGOs.

- Product spec: [docs/MASTER_PROMPT.md](docs/MASTER_PROMPT.md)
- Technical notes: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- Going live: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)

## Run locally

You need Python 3.12, Node 22 or newer, and PostgreSQL 16.

### 1. Database

```bash
brew services start postgresql@16
createdb secondserve
createdb secondserve_test
```

### 2. Backend

```bash
cd backend
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env   # then set JWT_SECRET
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload
```

The API runs at http://localhost:8000, with interactive docs at http://localhost:8000/docs.

To create the first admin, set `ADMIN_EMAIL` and `ADMIN_PASSWORD` in `.env`, then run:

```bash
.venv/bin/python seed.py
```

### 3. Frontend

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

The app runs at http://localhost:5173.

## Checks

```bash
cd backend && .venv/bin/pytest && .venv/bin/ruff check .
cd frontend && npm run build && npm run lint
```

The tests drop and recreate every table in `TEST_DATABASE_URL`. They refuse to run unless the database name ends in `_test`.
