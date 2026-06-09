# Career Builder Discovery App - Project Specification

## 1. Project Overview

Career Builder is a beginner-friendly web app that helps people who are new to tech discover a realistic career direction. The app should narrow a user's path to:

- one best-fit tech career
- two runner-up careers
- a plain-language explanation of why those paths fit
- a practical learning roadmap
- beginner portfolio ideas
- realistic market and hiring-readiness context

The experience should feel like guided self-discovery, not a technical exam. Early questions must use everyday language and infer career patterns indirectly. Technical career labels and jargon should appear later, mainly in the results and roadmap.

Future agents should treat this file as the main product source of truth before making changes.

## 2. Current Implemented Stack

The current project already includes:

- Frontend: HTML, Tailwind CSS via CDN, and vanilla JavaScript.
- Backend: Python FastAPI.
- Persistence: SQLite for local/demo use.
- Auth shape: demo user flow through `X-Demo-User`; Supabase-ready SQL schema exists.
- AI: optional Gemini result generation through `GEMINI_API_KEY`.
- Recommendation fallback: deterministic scoring when Gemini is not configured or fails.
- Deployment shape:
  - frontend can be deployed as a static site on Vercel
  - backend can be deployed on Render
  - Supabase can be used for auth/database in a fuller deployment

Important existing files:

- `frontend/index.html`
- `frontend/app.js`
- `backend/app/main.py`
- `backend/app/data.py`
- `backend/app/discovery.py`
- `backend/app/ai.py`
- `backend/app/repository.py`
- `supabase/migrations/001_career_builder_schema.sql`
- `README.md`

## 3. Current Implemented Features

The app currently supports:

- Starting a discovery run.
- Answering a sequence of questions.
- Updating hidden profile signals from answers.
- Returning one best career and two runner-up careers.
- Showing fit explanation, roadmap, skill gaps, readiness score, and starter projects.
- Saving profile/history locally through SQLite.
- Showing a market role map.
- Optional Gemini generation with deterministic fallback.
- Basic backend tests for scoring, mixed question styles, result shape, and full run flow.

Current backend routes:

- `POST /runs`
- `POST /runs/{id}/answer`
- `POST /runs/{id}/complete`
- `GET /profile`
- `GET /runs`
- `GET /market/roles`
- `GET /roles/{role_id}/positions`
- `GET /health`

## 4. Product Direction

The product should evolve from a fixed quiz into an adaptive beginner discovery guide.

Core direction:

- Beginner-friendly career discovery.
- Non-invasive guided self-discovery.
- Adaptive, non-linear question path.
- Subtle verification when answers conflict.
- Practical recommendations grounded in user patterns and market reality.
- No fake certainty about hiring outcomes.

The journey should behave like a careful guide. If user answers are not aligned, the app should not force a straight path. It should gently go back and verify intent with neutral follow-up questions.

Example:

If a user repeatedly chooses helping people but also chooses quiet solo work, the app may ask:

"Some people help best by explaining things directly. Others help by quietly building or organizing things behind the scenes. Which feels more natural most days?"

The tone must stay non-judgmental.

## 5. Question Design Rules

Questions must be arranged from broad to specific.

Difficulty levels:

- Level 1: everyday self-discovery, no tech terms.
- Level 2: learning style, work rhythm, time commitment, collaboration, confidence.
- Level 3: indirect skill evidence through activities.
- Level 4: broad tech area translation.
- Level 5: specific role/job-position verification.

Ordering rules:

- First 4-6 questions must be Level 1 only.
- Highly specific technical questions must not appear early.
- Time commitment and life-context questions should appear after the user is already engaged.
- Specific role or job-position questions should only appear after at least 8 answered items or high confidence.
- If answers conflict, ask a subtle verifier at the same or lower difficulty level.
- Avoid repeating one input type more than twice in a row.
- The full question catalog can contain 20-25 questions, but each run can use an adaptive path of about 14-18 answered items.

Avoid early technical terms such as:

- API
- SQL
- backend
- frontend
- cloud pipeline
- CI/CD
- SIEM
- database schema
- infrastructure metrics
- browser rendering

Those terms can appear later in results or tooltips after the user has enough context.

## 6. Indirect Skill Assessment

The app should infer early skill evidence without asking users to self-rate technical skills.

Examples:

- organizing notes -> information structure, data thinking
- explaining to friends -> communication, support, product thinking
- spotting mistakes -> QA, security, detail orientation
- making visuals -> UX/UI, frontend sense
- planning steps -> project/product thinking
- solving puzzles -> analytical and systems thinking
- helping under pressure -> IT support, security operations, collaboration
- comparing options -> product, data, and decision-making evidence
- learning by building -> engineering readiness

Result wording should translate this gently:

"Your choices suggest early evidence for structured thinking, which can grow into data, QA, or backend work."

## 7. Privacy And Social Context

The app may collect context that helps make the roadmap realistic, but it must not invade personal space.

Allowed context:

- age range, not exact age
- daily study time range
- weekly schedule flexibility
- internet/device access
- local, remote, or flexible work preference
- comfort with English-heavy learning resources
- broad financial pressure range
- preferred learning pace
- whether the user wants a fast entry path or a longer specialized path

Sensitive context rules:

- All sensitive questions must be skippable.
- Include "prefer not to say" where appropriate.
- Do not collect exact age.
- Do not collect exact income.
- Do not collect address.
- Do not collect school name.
- Do not collect identity details that are unnecessary for career guidance.

Store this information separately from personality scoring:

- `learning_context`
- `constraints`
- `indirect_skills`

Use context only to improve roadmap realism, not to make judgments about the user.

## 8. Interaction Design

Avoid one repeated input pattern. The current app relies too much on cards, multiple choice, and reorder statements. Future iterations should add richer interaction types.

Required interaction variety:

- drag-and-drop sorting
- drop-zone grouping
- card stack choices
- sliders
- budget allocation
- timeline builder
- visual preference cards
- semantic text reflection

Example interactions:

- Drag everyday tasks into "energizes me", "neutral", and "drains me".
- Allocate 10 points across "stability", "creativity", "income growth", "remote work", and "helping people".
- Sort learning methods: watching, practicing, reading, explaining, experimenting.
- Pick from a card stack: "clean up a messy plan", "make something easier to use", "find why something failed", "guide a confused friend".
- Build a timeline: "learn basics", "make small project", "get feedback", "apply", "specialize".

All interaction types must work on mobile. Drag-and-drop needs a tap-to-move fallback.

## 9. Adaptive Routing

Replace the straight-line `current_step + 1` journey with an adaptive question router.

Future backend function:

- `select_next_question(run_state, profile)`

Run state should track:

- answered question IDs
- skipped question IDs
- last input types
- discovered intent anchors
- contradiction flags
- confidence per career family
- semantic reflection match scores
- verification count

Routing behavior:

- Ask warm beginner questions first.
- Avoid repeating the same interaction type more than twice.
- If one career family becomes too dominant too early, ask broadening questions.
- If signals conflict, ask one subtle verifier.
- Cap verifier count to avoid annoying loops.
- If confidence is high after enough evidence, allow early completion.
- If confidence is low, ask broader everyday preference questions.
- Require at least one semantic text reflection before final result in the richer version.

## 10. AI And Embeddings

The app should showcase AI in a practical, student-project-friendly way.

Gemini:

- Gemini remains optional.
- Gemini API key must stay backend-only.
- Gemini can generate final recommendation language.
- Gemini can power a future floating AI chat assistant.
- If Gemini is missing or fails, deterministic fallback must still work.

Semantic embeddings:

- Add optional local semantic embeddings using `sentence-transformers/all-MiniLM-L6-v2`.
- Embeddings are optional because the model/dependency adds weight.
- Default demo should still work without embeddings.

At least one text reflection should be included:

"Tell us about a time you enjoyed solving, organizing, creating, or helping. A few sentences is enough."

The backend should compare the answer to intent anchors:

- helping people
- organizing information
- creative expression
- investigating causes
- building systems
- leading decisions
- improving experiences
- learning by experimenting

If embeddings are unavailable, fall back to deterministic scoring and lightweight keyword matching.

Text reflection should include an AI-assisted writing helper:

- Users may type rough thoughts, short phrases, or bullet points.
- A "Polish my words" action should rewrite the text into clear simple English.
- Gemini should be used when configured.
- A local cleanup fallback must work when Gemini is unavailable.
- The helper must preserve user meaning and must not invent details.
- Users can edit the polished text before submitting.

Suggested config:

- `EMBEDDINGS_ENABLED=false`
- `EMBEDDING_PROVIDER=local`
- `EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2`

## 11. Market Reality

Market data must be factual and framed carefully.

Rules:

- Use "as-of-today" or timestamped market snapshots.
- Do not show fake "chance to get hired" percentages.
- Use readiness score, demand labels, competition context, skill gaps, and entry-barrier explanations.
- Use public/free APIs first.
- Add registered APIs later if keys are provided.
- Always show source and fetch timestamp for live market data.

Default market source direction:

- Use public/free remote job APIs first where possible.
- Optional later integrations:
  - O*NET
  - Adzuna
  - USAJOBS
  - CareerOneStop

Future API:

- `GET /market/reality-check?role_id=...`

Reality check output should include:

- live posting count snapshot
- common beginner-facing titles
- seniority mix
- remote/global availability
- beginner accessibility warning
- source URL
- fetch timestamp

Use factual wording:

- "Current remote postings found"
- "Entry-level signal appears limited/moderate/strong"
- "This is a market snapshot, not a hiring guarantee."

## 12. UI Direction

The UI should move toward an eye-soothing newspaper/editorial style.

Visual direction:

- warm off-white paper background
- deep ink text
- serif headings
- clean sans-serif body text
- thin editorial dividers
- muted accent colors
- fewer shadows
- calmer cards or article panels
- masthead-style header
- results as a career "feature story"

Remove developer-facing UI text from the main app:

- hide `GEMINI_API_KEY`
- hide "deterministic fallback"
- hide `X-Demo-User`
- hide Supabase/backend setup copy
- remove "hidden evidence" phrasing

Keep technical setup details only in README or a developer-only settings view.

## 13. Technical Term Tooltips

If a technical term appears anywhere in the user-facing app, it must have tooltip help.

Tooltip rules:

- Work on cursor hover.
- Work on keyboard focus.
- Work on mobile tap.
- Use simple beginner-friendly descriptions.
- Avoid circular definitions.

Create a shared `TERM_GLOSSARY`.

Example glossary entries:

- API: "A way for one app or website to ask another system for information or actions."
- SQL: "A language used to ask questions from data stored in tables."
- Frontend: "The part of an app that people see and interact with."
- Backend: "The behind-the-scenes part of an app that handles data, accounts, and logic."
- Cloud: "Computers on the internet that run apps and store data."
- Cybersecurity: "Work focused on protecting accounts, systems, and data from harm."
- Portfolio: "A small collection of projects that shows what you can do."
- Roadmap: "A step-by-step learning path."
- Data Analyst: "A person who studies information and turns it into useful answers."
- DevOps: "Work that helps software get deployed, monitored, and kept reliable."
- Machine Learning: "A way of teaching computers to find patterns from examples."

Tooltip metadata should be available in questions, results, market map, roadmap, and job-position views.

Potential endpoint:

- `GET /glossary`

## 14. Future Floating AI Chatbot

Prepare for a later floating AI chatbot powered by Gemini.

UI direction:

- Add a small floating circular button in the newspaper style.
- In the first iteration, it can show "Career guide coming soon."
- It must not block the discovery journey.

Future backend route:

- `POST /chat`

Chatbot responsibilities:

- explain recommendations
- clarify roadmap steps
- explain technical terms
- answer career questions
- help interpret market reality
- suggest next study steps

The chatbot must not replace recommendation scoring. It is a guide after or during discovery, not the source of truth.

## 15. Backend Data Shape To Evolve Toward

Extend profile/run state with:

- `learning_context`
- `constraints`
- `indirect_skills`
- `tooltip_terms_seen`
- `answered_question_ids`
- `skipped_question_ids`
- `last_input_types`
- `intent_anchors`
- `contradiction_flags`
- `verification_count`
- `semantic_reflection`
- `semantic_anchor_scores`

Extend question metadata with:

- `difficulty_level`
- `privacy_level`
- `can_skip`
- `technical_terms`
- `prerequisites`
- `intent_targets`
- `verification_targets`
- `input_type`
- `embedding_text`

Extend answer handling to support:

- strings for text reflection
- ordered arrays for drag sort
- object maps for drop zones
- numeric maps for budget allocation
- card event arrays for card stacks
- skipped answers

## 16. Testing Expectations

Future tests should cover:

- question sequencing
- no Level 4/5 questions in the first 6 answered questions
- no highly technical terms in early beginner questions
- tooltip metadata for technical terms
- simple tooltip text readability
- adaptive routing is not fixed `current_step + 1`
- contradiction detection triggers a verifier
- verifier count is capped
- input type repetition is limited
- all new interaction types serialize correctly
- semantic text reflection works when embeddings are enabled
- embedding fallback works when disabled or unavailable
- final result always returns exactly one best career and two runner-ups
- market API success, timeout, empty result, and cached fallback
- no fake hiring probability wording
- age/social questions use ranges and can be skipped
- mobile and keyboard accessibility

Current tests live in:

- `backend/tests/test_discovery.py`

## 17. Documentation And Session Continuity

This file exists so future sessions can continue without reconstructing decisions from chat history.

Before editing code, future agents should:

1. Read this `projectSpec.md`.
2. Inspect the current implementation.
3. Preserve the beginner-first, privacy-safe, adaptive discovery direction.
4. Keep the app runnable without paid services.
5. Keep developer setup details out of the main user UI.

## 18. Non-Negotiable Product Principles

- Beginner users should not feel tested or judged.
- Specific tech jargon should not appear before enough context is built.
- Any technical term that does appear needs a tooltip.
- Personal context must be optional and non-invasive.
- Recommendations must be explainable.
- Market data must be factual and sourced.
- The app must never promise a user's chance of being hired.
- The main UI should feel calm, editorial, and trustworthy.
- The app should still work without Gemini, embeddings, Supabase, or paid APIs.
