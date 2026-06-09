# Career Builder Discovery App

A student-project web app that recommends one best-fit tech career and two runner-up paths through smart scenario-based discovery instead of direct self-reflection questions.

## What is included

- Static frontend: `frontend/index.html` and `frontend/app.js`
- Python FastAPI backend: `backend/app`
- Hidden profile signals: RIASEC + Big Five lite + work-style traits
- Adaptive beginner discovery path with broad questions before specific tech translation
- Mixed journey inputs: cards, drag sorting, drop zones, budget allocation, timeline building, sliders, and text reflection
- AI-assisted reflection polishing for rough notes and non-native English writing support
- Glossary tooltips for technical terms in the user interface
- Eye-soothing newspaper/editorial UI direction
- Deterministic recommendation fallback
- Optional Gemini hosted AI generation through `GEMINI_API_KEY`
- SQLite persistence for local/demo use
- Supabase-ready schema in `supabase/migrations/001_career_builder_schema.sql`
- Market and job-position endpoints for iterative mapping and reality checks

## Run locally

From the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r backend\requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python -m uvicorn app.main:app --app-dir backend --reload
```

In another terminal, serve the frontend:

```powershell
python -m http.server 8080 -d frontend
```

Open:

```text
http://127.0.0.1:8080
```

The frontend defaults to `http://127.0.0.1:8000` for the API and sends `X-Demo-User: demo-user`.

## Optional Gemini setup

Set this in `.env`:

```text
GEMINI_API_KEY=your_key_here
```

The backend uses the Gemini REST `generateContent` endpoint with `gemini-2.5-flash`. If Gemini is not configured or fails, the app uses the deterministic fallback so the demo still works.

## Supabase notes

The app includes Supabase-ready SQL schema and optional JWT verification:

1. Create a Supabase project.
2. Run `supabase/migrations/001_career_builder_schema.sql` in the SQL editor.
3. Set `SUPABASE_JWT_SECRET` on the backend.
4. Extend the frontend settings/auth section to send the Supabase access token as `Authorization: Bearer <token>`.

For local classroom demos, the included `X-Demo-User` flow is intentionally simpler. Production rejects demo-user headers by default. Set `ALLOW_DEMO_AUTH=true` only for a public demo with no private user data; otherwise configure `SUPABASE_JWT_SECRET` and send verified bearer tokens.

## Deployment checklist

- Set `FRONTEND_ORIGIN` on Render to the deployed frontend origin.
- Set `SUPABASE_JWT_SECRET` for authenticated production use, or explicitly opt into `ALLOW_DEMO_AUTH=true` for a disposable public demo.
- Set the frontend API URL in browser local storage as `apiUrl` when the backend is hosted separately.
- Do not commit `.env` files or SQLite databases.

## API

- `POST /runs` starts a discovery journey.
- `POST /runs/{id}/answer` saves an answer and returns the next smart question.
- `POST /runs/{id}/complete` generates the final recommendation.
- `GET /profile` returns the evolving user profile.
- `GET /runs` returns saved discovery history.
- `GET /market/roles` returns career and market metadata.
- `GET /market/reality-check?role_id=...` returns a factual role-readiness snapshot.
- `GET /roles/{id}/positions` returns job-position mapping.
- `GET /glossary` returns beginner-friendly technical term definitions.

## Tests

```powershell
.\.venv\Scripts\python -m pytest backend\tests
```

## Market data framing

The app uses global/remote labels with confidence notes. It intentionally avoids fake “chance to get hired” percentages. The readiness score combines demand, entry barrier, competition, matched skills, and gap size.

Baseline sources:

- BLS Occupational Outlook Handbook: https://www.bls.gov/ooh/computer-and-information-technology/home.htm
- O*NET: https://www.dol.gov/agencies/eta/onet
- CareerOneStop APIs: https://www.careeronestop.org/Developers/WebAPI/web-api.aspx
