# IncidentIQ PostgreSQL Edition

Full Flask + PostgreSQL incident management application with admin/engineer roles, incidents, SLA, local monitoring, and a rule-based chatbot.

## 1. Create database in pgAdmin 4
- PostgreSQL **server** must be installed and running. pgAdmin is only the graphical administration client.
- Open pgAdmin 4, connect to your local PostgreSQL server (commonly `localhost:5432`).
- Right-click **Databases** > **Create** > **Database**. Name: `incidentiq`. Save.
- You do not need to create tables manually; the `init-db` command creates them.

## 2. Configure and run (Windows PowerShell in VS Code)
```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:DATABASE_URL = 'postgresql://postgres:YOUR_PASSWORD@localhost:5432/incidentiq'
$env:SECRET_KEY = 'replace-with-a-long-random-string'
python -m flask --app app init-db
python app.py
```
Replace `YOUR_PASSWORD` with your PostgreSQL server user's password. If the password contains `@`, `#`, `/`, `:` or other URL special characters, URL-encode it. Environment settings must be set in every new terminal, or use your preferred local environment manager. Never commit passwords. If your PostgreSQL username, host, or port differs, update the URL.

Open http://127.0.0.1:5000 . Register the first user as Admin, then log in and create tickets. Additional accounts can be engineers. Admin can assign engineers.

## 3. Inspect saved data in pgAdmin
Expand **Servers > your server > Databases > incidentiq > Schemas > public > Tables**. Right-click `users` or `incidents` > **View/Edit Data > All Rows**. Or open Query Tool and execute:
```sql
SELECT id, name, email, role FROM users;
SELECT id, title, application, priority, status, assigned_to, created_at FROM incidents ORDER BY id DESC;
```
Do not share stored password hashes. PostgreSQL persists records even after Flask stops.

## 4. API endpoints
`POST /api/register`, `POST /api/login`, `POST /api/logout`, `GET/PATCH /api/me`, `POST /api/me/password`, `GET /api/engineers`, `GET/POST /api/incidents`, `PATCH /api/incidents/{id}`, `DELETE /api/incidents/{id}` (admin only; archives the incident), `GET /api/incidents/{id}/history`, `GET /api/admin/incident-history` (admin only), `GET /api/dashboard`, `GET /api/monitoring`, `POST /api/chat`.

## 5. Git
```bash
git init
git add .
git commit -m "Build IncidentIQ with PostgreSQL"
git branch -M main
git remote add origin YOUR_REPOSITORY_URL
git push -u origin main
```

## Notes
- This edition uses PostgreSQL via `psycopg` and `DATABASE_URL`, not SQLite.
- Data is stored on the PostgreSQL server, managed and inspected through pgAdmin.
- Passwords are hashed; session login is cookie-based.
- Chatbot is rule-based, not an external AI API. Chat history and monitoring history are not persisted.
- Monitoring reports Flask host CPU/memory and a PostgreSQL `SELECT 1` query's latency, not remote application response times.
- SLA policy is a demo: P1=4h, P2=8h, P3=24h.
- For production, add CSRF protection, throttling, verified registrations, audit logs, ownership checks, HTTPS and secure deployment configuration.
