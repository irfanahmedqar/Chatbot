# AI Recruiter Platform — Multi-Agent Hiring System

Production-grade multi-agent AI recruitment platform. Eight specialized LLM agents collaborate to analyze job descriptions, parse CVs, score candidates across five dimensions, and produce HR-style hiring recommendations.

## Architecture

```
Frontend (Next.js)
        ↓
FastAPI Gateway (/api/v1)
        ↓
Agent Orchestrator (async)
        ↓
┌──────────────────────────────────────┐
│ JD Analyst → CV Parser               │
│ Parallel: Skill | Experience | Edu   │
│           Project | Semantic         │
└──────────────────────────────────────┘
        ↓
HR Decision Agent → Ranking Engine
        ↓
PostgreSQL + Redis cache
```

### Agents & models

Each agent routes to a dedicated local model via **Ollama** (OpenAI-compatible API). Embeddings use **BGE-small** with **E5** fallback.

| Agent | Model | Role |
|-------|--------|------|
| JD Analyst | **Qwen2.5 7B Instruct** | Structured job understanding |
| CV Parser | **Mistral 7B Instruct v0.3** | Fast, clean extraction |
| Skill Matching | **Qwen2.5 7B Instruct** | Accurate scoring + JSON |
| Experience | **Qwen2.5 7B Instruct** | Timeline / seniority reasoning |
| Education | **Qwen2.5 7B Instruct** | Degree / certification fit |
| Project | **Mistral 7B Instruct v0.3** | Fast summarization |
| Semantic | **BGE-small / E5** embeddings + Qwen reasoning | Similarity + context |
| HR Decision | **LLaMA 3.1 8B Instruct** | Human-like judgment + explanation |

| Agent | Max Score | Output |
|-------|-----------|--------|
| JD Analyst | — | Structured JD JSON + weights |
| CV Parser | — | Candidate profile JSON |
| Skill Matching | 40 | matched / missing / related skills |
| Experience Evaluation | 25 | alignment Low/Medium/High |
| Education & Qualification | 10 | education fit |
| Project Evaluation | 15 | Weak/Moderate/Strong |
| Semantic Intelligence | 10 | embedding similarity + reasoning |
| HR Decision (final) | 100 | recommendation + strengths/weaknesses |

Inspect live assignments: `GET /api/v1/agent-models`

### Ranking tiers

- **Green (Top 3 + score ≥90):** Strong Hire highlight
- **Yellow (70–89):** Hire / Maybe band
- **Red (<70):** Reject band

## Quick Start (Docker + Ollama)

### 1. Pull local models (Ollama)

```bash
ollama pull qwen2.5:7b-instruct
ollama pull mistral:7b-instruct-v0.3
ollama pull llama3.1:8b-instruct
```

Or run `scripts/pull_ollama_models.ps1` on Windows.

BGE/E5 embeddings download automatically on first request (`sentence-transformers`).

### 2. Start stack

```bash
cp .env.example .env
# Ensure Ollama is running: ollama serve
# Docker backend uses host.docker.internal:11434

docker compose up -d --build
```

Set `USE_MOCK_LLM=true` to run without Ollama (heuristic scoring only).

- **API:** http://localhost:8000/docs  
- **UI:** http://localhost:3000  

### Demo script

```bash
pip install httpx
python scripts/demo_evaluate.py
```

## Local Development

### Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate   # Windows
pip install -r requirements.txt

# Start Postgres + Redis (or docker compose up postgres redis -d)
set DATABASE_URL=postgresql+asyncpg://recruiter:recruiter@localhost:5432/recruiter_db
set REDIS_URL=redis://localhost:6379/0
set USE_MOCK_LLM=true

uvicorn app.main:app --reload --app-dir .
```

### Frontend

```bash
cd frontend
npm install
set NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
npm run dev
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/create-job` | Store JD + run JD Analyst |
| POST | `/api/v1/upload-cvs` | Upload multiple CV files |
| POST | `/api/v1/evaluate` | Full multi-agent pipeline |
| GET | `/api/v1/candidate/{id}` | Agent-wise breakdown + radar |
| GET | `/api/v1/dashboard` | Analytics & skill gaps |
| GET | `/api/v1/jobs/{job_id}` | Job + candidates summary |

## Example workflow (UI)

1. Paste job description from `examples/job_description.txt`
2. Click **Create Job & Analyze JD**
3. Upload CVs from `examples/cvs/`
4. Click **Run Multi-Agent Pipeline**
5. Open candidate details for per-agent JSON + radar chart

## Cost-aware LLM design

- **Per-agent model routing** — no single monolithic model; right-sized 7B/8B locals
- Temperature **0.2** on all agents
- **JSON-only** structured outputs (`response_format: json_object` with prompt fallback)
- **Redis cache** for CV parsing (hash-based TTL)
- **Parallel** evaluation agents via `asyncio.gather`
- **BGE-small** primary embeddings, **E5** fallback (no paid embedding API required)
- **Mock mode** via `USE_MOCK_LLM=true` for CI / offline demos

## Database schema

- `jobs` — title, description, `jd_structure` (JSONB)
- `candidates` — profile, `agent_outputs`, `final_evaluation`, scores
- `audit_logs` — per-agent actions for compliance

## Advanced features

- Redis CV parse cache
- Embedding-based skill similarity (OpenAI or pseudo-vectors in mock mode)
- Audit log on JD analysis, CV parse, HR decision
- Explainable AI report on candidate detail endpoint
- Bias / consistency flags in `bias_detection` module

## Project structure

```
backend/app/
  agents/          # 8 specialized agents
  orchestrator/    # Async pipeline
  api/             # FastAPI routes
  services/        # embeddings, ranking, cache
  db/              # SQLAlchemy models
frontend/
  app/             # Next.js pages
  components/      # Radar chart, badges
examples/          # Sample JD + 3 CVs
```

## Extending for SaaS

- Add tenant_id to `Job` / `Candidate` models
- Swap mock LLM for provider abstraction (Azure OpenAI, Anthropic)
- Wire Celery (`app/tasks/celery_app.py`) for long-running batch evaluate
- Add FAISS index persistence in `EmbeddingService` for large talent pools

## License

MIT — built for demonstration and extension into production HR SaaS.
