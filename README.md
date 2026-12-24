# Job Match API

![CI](https://github.com/yuhancano33-blip/job-match-api/actions/workflows/ci.yml/badge.svg)

REST API in **Python + FastAPI** to track job applications and score how well a job offer matches a developer profile.

Paste the text of an offer and the API detects the technologies it asks for (in Spanish or English), the years of experience, the seniority and the work modality, compares them with your skills and returns a 0–100 score with concrete advice: what to highlight in your cover letter and what you are missing.

## Features

- **Applications CRUD** with filters (status, platform, text search) and pagination.
- **Statistics**: totals by status, platform and modality, response rate (interviews and offers over submitted applications) and average match score.
- **Offer analysis** (`POST /match`): skill extraction with a catalogue of aliases (`csharp` → C#, `asp.net` → .NET, `t-sql` → SQL Server…), years requested, seniority, modality, score and advice.
- **Score saved applications** (`POST /applications/{id}/match`) using the offer text stored in its notes.
- Errors as **RFC 9457 Problem Details** (`application/problem+json`) with field-level validation messages.
- Pydantic v2 validation (salary range, URLs, lengths), SQLAlchemy 2.0, health check.
- **34 tests** with pytest, lint and formatting with Ruff, CI on GitHub Actions (Python 3.12 and 3.13) and Docker image with a smoke test.

## Stack

Python 3.12 · FastAPI · Pydantic v2 · SQLAlchemy 2.0 · SQLite (any SQLAlchemy URL works) · pytest · Ruff · Docker · GitHub Actions

## Project structure

```
app/
├── main.py              # App factory, error handlers, health check
├── config.py            # Settings from environment variables
├── database.py          # Engine, session and FastAPI dependency
├── models.py            # SQLAlchemy models
├── schemas.py           # Pydantic request/response models
├── routers/
│   ├── applications.py  # CRUD, filters, pagination, stats
│   └── match.py         # Offer analysis endpoints
└── services/
    └── matcher.py       # Matching engine (pure functions, no I/O)
tests/                   # API and unit tests (in-memory SQLite)
```

The matching logic lives in `services/matcher.py` as pure functions, so it is tested without HTTP or a database, and the routers only orchestrate.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Interactive documentation: http://localhost:8000/docs

### With Docker

```bash
docker build -t job-match-api .
docker run -p 8000:8000 -v job-match-data:/data job-match-api
```

### Tests and lint

```bash
pytest
ruff check . && ruff format --check .
```

## Example

```bash
curl -X POST http://localhost:8000/match \
  -H "Content-Type: application/json" \
  -d '{
    "offer_text": "Desarrollador Full Stack Semi Senior, mínimo 2 años. C#, ASP.NET Core, SQL Server y Vue.js. Deseable Docker. 100% remoto.",
    "profile": { "skills": ["C#", ".NET", "SQL Server", "Vue.js", "Git"], "years_experience": 1.5 }
  }'
```

```json
{
  "score": 74,
  "verdict": "Alta coincidencia: postúlate.",
  "required_skills": ["C#", ".NET", "Vue.js", "SQL Server", "Docker"],
  "matched_skills": ["C#", ".NET", "Vue.js", "SQL Server"],
  "missing_skills": ["Docker"],
  "extra_skills": ["Git"],
  "required_years": 2,
  "years_gap": 0.5,
  "seniority": "semi senior",
  "modality": "remote",
  "advice": [
    "Destaca en tu carta: C#, .NET, Vue.js, SQL Server.",
    "Te falta o no lo muestras: Docker. Si lo conoces, agrégalo a la hoja de vida."
  ]
}
```

### How the score works

`score = coverage × 100 − 12 × missing years` (penalty capped at 48), clamped to 0–100.
Coverage is the share of the offer's technologies that the profile has. 70 or more: apply; 45–69: apply and highlight what you have; below 45: probably not a fit yet.

## Endpoints

| Method | Route | Description |
|---|---|---|
| POST | `/applications` | Create an application (201 + `Location`) |
| GET | `/applications` | List with `status`, `platform`, `q`, `page`, `page_size` |
| GET | `/applications/stats` | Statistics |
| GET | `/applications/{id}` | Get one |
| PATCH | `/applications/{id}` | Partial update |
| DELETE | `/applications/{id}` | Delete (204) |
| POST | `/match` | Analyze an offer against a profile |
| POST | `/applications/{id}/match` | Analyze a saved application and store its score |
| GET | `/health` | Health check |

---

Built by [Yorlan Marroquín](https://yuhancano33-blip.github.io) · [LinkedIn](https://www.linkedin.com/in/yorlan-cano)
