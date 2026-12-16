# Deployment

The website runs on Vercel, the backend on Render, and the database and photos on Supabase. Do the steps in this order, because each one needs an address from the one before.

Type passwords and keys only into the Render and Supabase pages. Never put them in chat or in this repository.

## 1. Supabase

1. Choose a new database password made of letters and digits only. Other characters can break the address below.
2. Click **Connect** and copy the **Session pooler** address. It ends in `:5432/postgres`. Put your password where it says `[YOUR-PASSWORD]`. The direct address does not work on Render, and the transaction pooler (port 6543) is not supported.
3. Check that the `listing-images` bucket is public and allows `image/jpeg`, `image/png` and `image/webp`.

## 2. Render (backend)

1. Click **New**, then **Blueprint**, and choose this repository. Render reads [render.yaml](../render.yaml).
2. Fill in what it asks for:

| Name | Value |
|---|---|
| `DATABASE_URL` | The session pooler address, with your password |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | The login you want for the live admin. The password needs at least 8 characters |
| `SUPABASE_URL` | `https://<project>.supabase.co` |
| `SUPABASE_SERVICE_KEY` | The same key as in `backend/.env` |
| `CORS_ORIGINS` | `http://localhost:5173` for now. Step 4 changes it |

3. When the deploy is done, open `https://<your-backend>.onrender.com/api/v1/health`. It should show `"database":"ok"`.

Every push to `main` deploys again. The build creates and updates the database tables and creates the admin.

## 3. Vercel (website)

1. Click **Add New**, then **Project**, and import this repository.
2. Set **Root Directory** to `frontend`.
3. Add the environment variable `VITE_API_URL` with the value `https://<your-backend>.onrender.com/api/v1`.
4. Click **Deploy**.

## 4. Connect them

In Render, open the service's **Environment** page, set `CORS_ORIGINS` to the website's address, such as `https://<your-site>.vercel.app`, and save. Separate several addresses with commas. Vercel's preview addresses do not work unless you add them.

## 5. Demo data

Run this from the `backend` folder shortly before a demo. It asks for a password for the demo accounts and for the admin login.

```bash
.venv/bin/python demo.py https://<your-backend>.onrender.com
```

It creates a donor, a student and a verified NGO, and publishes three donations that stay open for 3 to 5 hours. Without photos it draws simple pictures. Add `--photos <folder>` to use your own JPG files, and `--latitude`, `--longitude` and `--address` to move the demo from Kandivali West.

## 6. AI service

Until it is connected, every donation waits for the admin. To connect it, deploy it as its [README](../ai_pipeline/README.md) says, then set `AI_MOCK_MODE=false`, `AI_PIPELINE_URL` and `AI_PIPELINE_API_KEY` on the backend in Render.

## Limits of the free plan

- The backend sleeps after 15 minutes without visitors and takes about a minute to wake up. Open the site a few minutes before a demo.
- While it sleeps, reminders, expiry and the release of student portions wait. They catch up when it wakes.
- Render gives 750 free hours a month, shared by all services in the workspace.
