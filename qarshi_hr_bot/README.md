# Qarshi Virtual HR Recruiter ("Sehat")

A Django chatbot that runs **first-round HR screening interviews** for Qarshi.
The recruiter pastes a Job Description; the bot uses your **local Ollama** model to
generate generic (non-technical) screening questions, conducts the interview
(intro → JD questions → personal questions), extracts the answers into
**structured fields**, and appends every candidate to a **structured Excel file**.

## Interview flow

1. **Introduction** — greeting + role intro.
2. **JD-based questions** — 5 generic, non-technical questions auto-generated from
   the pasted JD (with a safe fallback set if Ollama is unreachable).
3. **Personal questions** — name, city, education, experience, employment status,
   current company, current salary, expected salary, notice period.
4. **Done** — answers are extracted and written to `data/candidates.xlsx`.

### Salary / employment logic
When the candidate answers **"No"** to *"Are you currently employed?"*, the bot
**skips** the current-company and current-salary questions and records both as
`N/A (not currently employed)`. If **"Yes"**, both are asked normally.

## Structured Excel fields (`data/candidates.xlsx`)
Session ID · Interview Date · Applied Position · Candidate Name · Email · Phone ·
City of Residence · Highest Education · Years of Experience · Currently Employed ·
Current Company · Current Salary · Expected Salary · Notice Period ·
JD Answers Summary · Overall Summary · Recommendation

Each interview = one row. A blank styled template is provided as
`candidates_template.xlsx` (next to this project folder).

## Setup

```bash
# 1. Create and activate a virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/Mac:
source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
copy .env.example .env      # Windows   (or: cp .env.example .env)
#   then edit .env and set OLLAMA_MODEL to a model you have pulled.

# 4. Point to your Ollama server on the RDC (in .env)
#    OLLAMA_BASE_URL=http://192.168.168.19:11434   (your Ollama server)
#    OLLAMA_MODEL=qwen2.5:7b-instruct              (must match `ollama list`)

# 5. Confirm which models you have pulled + that the bot can reach Ollama:
python manage.py check_ollama

# 6. Set up the database
python manage.py migrate

# 7. (optional) create an admin login to browse interviews
python manage.py createsuperuser

# 8. Run the server
python manage.py runserver 0.0.0.0:8000
```

Open **http://localhost:8000/** → paste a job title + JD → click **Start Interview**.
Admin panel: **http://localhost:8000/admin/**.
Download all results: **http://localhost:8000/download/candidates.xlsx**.

## Making the Ollama server (192.168.168.19) reachable
By default Ollama only listens on `127.0.0.1`, so other machines can't connect.
On the server (192.168.168.19):
1. Set the environment variable **`OLLAMA_HOST=0.0.0.0`** (System Properties →
   Environment Variables) and **restart Ollama**.
2. Allow inbound **TCP port 11434** in Windows Defender Firewall.
3. Test from the machine running Django:
   `curl http://192.168.168.19:11434/api/tags`

## Confirming your Ollama model
You said the exact model still needs to be confirmed. Run:

```bash
python manage.py check_ollama
```

It prints your Ollama URL, the configured model, and **every model you have
pulled**, and warns if the configured `OLLAMA_MODEL` isn't among them. Then set
`OLLAMA_MODEL` in `.env` accordingly. (Equivalent to running `ollama list`.)

## Project structure
```
qarshi_hr_bot/
├── manage.py
├── requirements.txt
├── .env.example
├── qarshi_hr_bot/            # Django project settings
│   ├── settings.py           # Ollama config lives here (from .env)
│   ├── urls.py / wsgi.py / asgi.py
├── interview/                # the app
│   ├── ollama_client.py      # talks to Ollama /api/chat and /api/tags
│   ├── prompts.py            # persona, JD-question & extraction prompts, question set
│   ├── engine.py             # interview flow + salary/employment logic
│   ├── excel_export.py       # structured Excel headers + export/template
│   ├── models.py             # InterviewSession
│   ├── views.py / urls.py    # setup page, chat page, message API, download
│   ├── management/commands/check_ollama.py
│   └── templates/interview/  # base / setup / chat UI
└── data/                     # candidates.xlsx is written here
```

## Notes
- **Ollama model is fully configurable** via `OLLAMA_MODEL` in `.env` — no code changes.
- If Ollama is down, the bot still runs using built-in fallback questions so an
  interview is never blocked; extraction then relies on the directly-captured answers.
- For production: set `DEBUG=False`, a real `SECRET_KEY`, restrict `ALLOWED_HOSTS`,
  and run behind gunicorn/whitenoise or IIS on your RDC.

## Recent improvements
- Whole-word employment detection (answers like "I am working now" are no longer misread as "no").
- Email and Phone are now asked during the interview and captured into the sheet.
- One smart LLM follow-up is asked when an open-ended answer is too short/vague (JD questions, education, experience, current company).
- "Currently Employed" is normalised to a clean Yes/No in the Excel.
