# Qarshi HR Document System

A professional, full-featured HR document-gathering and verification portal for
Qarshi Industries. Candidates upload their joining documents one by one, watch
their progress fill in real time, and apply for verification. HR receives a
single compiled PDF by email, reviews each file (with optional AI assistance),
leaves notes, and responds back to the candidate — whose status tracker updates
automatically.

Built with **FastAPI + SQLAlchemy** on the backend and **vanilla HTML/CSS/JS**
on the frontend, served as a single deployable app. Every external integration
(SMTP, Google Sign-In, Groq AI) **degrades gracefully**, so the system runs
out-of-the-box with zero configuration.

---

## Features

- **Document upload workflow** — separate uploader per document type, grouped
  into Testimonials, Declarations, and Insurance & Allowances. Single-file and
  multi-file (e.g. photographs, guarantee bonds) types both supported.
- **Visual progress tracking** — a percentage ring plus a signature stepper of
  circles and connecting lines that complete as each section is finished.
- **Verification workflow** — "Apply for verification" compiles all documents
  into one PDF, emails it to HR, and moves the candidate through
  Collecting → Submitted → Under review → Verified / Changes requested / Rejected.
- **HR portal** — queue of submissions, one-click compiled-PDF view, per-file
  review with AI flags, a notes panel, decision controls, and
  "Respond back to candidate" (emails the note and updates their tracker).
- **Authentication** — email/password with **mandatory email verification**,
  plus optional **Google Sign-In**.
- **AI assistance (optional)** — Groq validates each upload (vision model for
  images, text model for PDFs) and returns an advisory pass/warning/flag. Never
  blocks a submission.
- **Audit trail** — every meaningful action is recorded.
- **Brand-accurate UI** — white background, `#D31820` red accent, logo
  prominent, fully responsive.

---

## Quick start

Requirements: **Python 3.10+**.

```bash
# 1. (optional) create and fill your environment file
cp .env.example .env

# 2. install dependencies
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 3. run
uvicorn app.main:app --reload
```

Then open **http://localhost:8000**.

> Or just run `./run.sh`, which does all of the above.

On first start the app creates the SQLite database and a **seed HR account**:

| Role | Email | Password |
|------|-------|----------|
| HR   | `hr@qarshi.com` | `ChangeMe#123` |

Change these via `SEED_HR_*` in your `.env` (and change the password after first
login in production).

### Try the full flow locally (no secrets needed)

1. Open the app, click **Create account**, register as a candidate.
2. Because SMTP isn't configured, the verification email is written to
   `uploads/_outbox/*.eml`. Open that file and click the confirmation link
   (or copy the `verify-email?token=...` URL into your browser).
3. Sign in, upload the required documents, and click **Apply for verification**.
   The compiled PDF and the HR notification are written to `uploads/_outbox/`
   and `uploads/_compiled/`.
4. Sign out, sign in as `hr@qarshi.com`, open the request in the verification
   portal, review the documents, leave a note, pick a decision, and click
   **Respond back to candidate**.
5. Sign back in as the candidate — the status tracker and HR notes have updated.

---

## Configuration

All configuration is via environment variables (see `.env.example` for the full
list). Nothing is required to run.

### Email (SMTP)
Set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, and
`HR_EMAIL`. When `SMTP_HOST` is empty, all mail is written to
`uploads/_outbox/` as `.eml` files instead of being sent — ideal for testing.

### Google Sign-In
1. In Google Cloud Console, create an **OAuth 2.0 Client ID** (type: Web).
2. Add your `BASE_URL` (e.g. `http://localhost:8000`) to
   **Authorized JavaScript origins**.
3. Set `GOOGLE_CLIENT_ID`. The Google button appears automatically once it's set.

### Groq AI (optional document validation)
1. Get a free key at <https://console.groq.com>.
2. Set `GROQ_API_KEY`. Optionally override `GROQ_TEXT_MODEL` /
   `GROQ_VISION_MODEL`.
   When unset, uploads are simply marked "AI validation disabled" and the
   workflow is unaffected.

### Database
Defaults to SQLite. For production, set `DATABASE_URL` to a Postgres URL — no
code changes needed, e.g.
`postgresql+psycopg://user:pass@host:5432/qarshi_hr`.

---

## Deployment

### Docker (recommended)

```bash
cp .env.example .env      # edit as needed
docker compose up --build
```

This builds the image, mounts persistent volumes for uploads and the database,
and serves on port 8000. Set `SECRET_KEY`, `BASE_URL`, SMTP, etc. in `.env`.

### Manual / VPS

Run behind a reverse proxy (nginx/Caddy) with a process manager. Example:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2
```

Set `ENV=production` (locks CORS to `BASE_URL`) and a strong `SECRET_KEY`.

---

## Document types

The document taxonomy lives in `app/document_config.py` and is the single source
of truth — the stepper, uploaders, and compiled PDF are all generated from it.
Add, remove, or reorder documents by editing that one list.

| Section | Documents |
|---------|-----------|
| **Testimonials** (attested) | CNIC, passport photographs, academic certificates, experience certificates *(optional)*, previous offer letter *(optional)*, medical fitness + blood group, original medical reports |
| **Declarations** | Undertaking, Undertaking (IPR), Guarantee bonds (2) |
| **Insurance & Allowances** | Group life insurance, medical health insurance, Covid-19 certificate, vehicle allowance *(optional)* |

---

## API overview

Interactive docs are available at **`/docs`** (Swagger) when the app is running.

| Area | Endpoint | Purpose |
|------|----------|---------|
| Auth | `POST /api/auth/signup` | Register (sends verification email) |
| Auth | `GET /api/auth/verify-email` | Email confirmation link target |
| Auth | `POST /api/auth/login` | Email/password login |
| Auth | `POST /api/auth/google` | Google Sign-In |
| Docs | `GET /api/documents/progress` | Progress + per-type status (drives the UI) |
| Docs | `POST /api/documents/upload/{doc_type}` | Upload a file (runs AI validation) |
| Docs | `DELETE /api/documents/{id}` | Remove a file |
| Verify | `POST /api/verification/apply` | Compile PDF + email HR |
| Verify | `GET /api/verification/queue` | HR queue |
| Verify | `POST /api/verification/{id}/note` | HR note + optional decision |
| Verify | `POST /api/verification/{id}/respond` | Email latest note to candidate |

---

## Project structure

```
qarshi-hr-docs/
├── app/                     FastAPI backend
│   ├── main.py              app + routers + static frontend + HR seed
│   ├── config.py            env-driven settings
│   ├── document_config.py   document taxonomy (single source of truth)
│   ├── database.py          engine + session
│   ├── models.py            User / Document / VerificationRequest / Note / AuditLog
│   ├── schemas.py           Pydantic request/response models
│   ├── security.py          bcrypt + JWT
│   ├── deps.py              auth dependencies
│   ├── email_utils.py       SMTP with local .eml fallback
│   ├── pdf_utils.py         compiles uploads into one verification PDF
│   ├── ai_utils.py          Groq validation (advisory, non-blocking)
│   └── routers/             auth, documents, verification
├── frontend/                vanilla HTML/CSS/JS
│   ├── index.html           sign in / create account / Google
│   ├── dashboard.html       candidate portal (upload + progress + status)
│   ├── verify.html          HR verification portal
│   ├── css/styles.css       brand stylesheet
│   ├── js/                  api.js, auth.js, dashboard.js, verify.js
│   └── assets/logo.png
├── requirements.txt
├── .env.example
├── Dockerfile
├── docker-compose.yml
└── run.sh
```

---

## Security notes for production

- Set a strong, random `SECRET_KEY` and `ENV=production`.
- Change the seed HR password (or set `SEED_HR_PASSWORD`) and rotate it.
- Serve over HTTPS behind a reverse proxy.
- Uploaded files are stored on disk under `UPLOAD_DIR`; mount a persistent,
  backed-up volume and restrict access.
- Consider adding rate limiting at the proxy layer for auth endpoints.
