# OJT Manager – Automated Internship & Capstone Tracking System
ICT 07 Senior Project · Option C · Django 4.2+/5/6 · Bootstrap 5 · Vanilla JS (Fetch) · Chart.js

## Quick start (about 5 minutes)

**Requirements:** Python 3.10+ and an internet connection (Bootstrap and Chart.js load from a CDN).

```bash
# 1. Open a terminal in the project-root folder
python -m venv venv

# 2. Activate it
#    Windows (PowerShell):  venv\Scripts\Activate.ps1
#    Windows (cmd):         venv\Scripts\activate.bat
#    macOS / Linux:         source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Create your .env  (Windows: copy .env.example .env)
cp .env.example .env
#    Generate a secret key and paste it after SECRET_KEY= in .env :
python -c "from django.core.management.utils import get_random_secret_key as k; print(k())"

# 5. Create tables + load demo data
cd backend
python manage.py migrate
python manage.py loaddata ../database_seed.json

# 6. Run
python manage.py runserver
```
Open **http://127.0.0.1:8000/**

## Demo accounts (from `database_seed.json`)
| Role | Username | Password |
|---|---|---|
| Advisor | `advisor1` (has 3 students) | `Advisor@2026` |
| Advisor | `advisor2` (has 2 students) | `Advisor@2026` |
| Student | `student1` … `student5` | `Student@2026` |

New students can self-register at `/register/`. Advisors are created by the admin: `python manage.py createsuperuser`,
open `/admin/`, add a user and set **Role = advisor**. Change the demo passwords before any real deployment.

## Using MySQL or PostgreSQL (instead of the default SQLite)
1. Create an empty database and user.
2. `pip install mysqlclient` (MySQL) or `pip install psycopg2-binary` (PostgreSQL).
3. In `.env` set `DB_ENGINE=mysql` (or `postgres`) plus `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`.
4. Run `migrate` and `loaddata` again.

## Run the automated tests
```bash
cd backend && python manage.py test app
```
14 tests cover hashing, RBAC (redirect/401/403), CSRF, role escalation, IDOR, upload validation, hour aggregation and grading.

## Project structure
```
project-root/
├── backend/{app,config,manage.py}   models, views, forms, RBAC middleware, settings
├── static/{css,js}                  style.css, api.js (CSRF fetch wrapper), student/advisor/reports JS
├── templates/                       base, auth, student, advisor, 403
├── docs/                            ERD.md, SRS.md, API.md
├── .env.example  .gitignore  requirements.txt
├── database_seed.json               Django fixture (hashed demo passwords)
└── README.md
```
> Seed file: the spec says "SQL script / Django fixture", so it is a **Django fixture** (`.json`) because it must carry hashed passwords.

## Rubric checklist
| Requirement | Where |
|---|---|
| 3NF, FKs, indexes | `backend/app/models.py`, `docs/ERD.md` |
| ORM only (no raw SQL) | everywhere; hours via `Sum(F(out) - F(in))` in `Placement.with_hours()` |
| Custom RBAC middleware (redirect / 403) | `backend/app/middleware.py` |
| `.env` isolation | `backend/config/settings.py`, `.gitignore` |
| ≥ 3 async fetch features | clock in/out, submit/resubmit log, advisor approve/reject modal, AJAX student filter, report upload, grading |
| Chart.js from JSON | `/api/student/summary/`, `/api/advisor/students/` |
| Dual-layer validation | HTML5/JS in `static/js/*.js` + server checks in `views.py` / `forms.py` |
| CSRF | Django middleware + `X-CSRFToken` header in `api.js` |
| XSS | Django auto-escaping; JS uses `App.esc()` / `textContent` |
| Password hashing | Django PBKDF2-SHA256 + salt |
| Secure file upload | `ReportUploadForm`: ext + MIME + `%PDF-` magic bytes + 5 MB; random filename; authorised download view |
| Hour-calculation aggregation | `models.py` (`with_hours`, `approved_hours`) |
| API docs | `docs/API.md` |

## Git tips (for the Git Best Practices points)
Commit in small steps (`feat: clock-in API`, `fix: ...`), never commit `.env`, `db.sqlite3` or `media/`.

## Production notes
Set `DEBUG=False`, a strong `SECRET_KEY`, real `ALLOWED_HOSTS`, serve over HTTPS, run `collectstatic`, use gunicorn + nginx.
