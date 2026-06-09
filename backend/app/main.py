from __future__ import annotations

from copy import deepcopy
from functools import lru_cache
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .ai import generate_result, polish_reflection_text
from .auth import get_user_id
from .config import get_settings
from .discovery import all_glossary, apply_answer, market_reality_check, positions_for_role, public_question, roles_market
from .repository import Repository
from .schemas import AnswerIn, AnswerOut, PolishTextIn, PolishTextOut, ProfileOut, RunCreate, RunOut, RunsOut


@lru_cache
def get_repository() -> Repository:
    return Repository(get_settings().database_path)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name)
    origins = [origin.strip() for origin in settings.frontend_origin.split(",") if origin.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins or ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": settings.app_name}

    @app.post("/assist/polish", response_model=PolishTextOut)
    async def polish_text(
        payload: PolishTextIn,
        _: str = Depends(get_user_id),
    ) -> dict:
        return await polish_reflection_text(payload.text)

    @app.post("/runs", response_model=RunOut)
    def create_run(
        _: RunCreate,
        user_id: str = Depends(get_user_id),
        repo: Repository = Depends(get_repository),
    ) -> dict:
        run = repo.create_run(user_id)
        return {
            "id": run["id"],
            "status": run["status"],
            "current_step": run["current_step"],
            "question": public_question(run["current_step"], run["profile"]),
        }

    @app.post("/runs/{run_id}/answer", response_model=AnswerOut)
    def answer_question(
        run_id: str,
        answer: AnswerIn,
        user_id: str = Depends(get_user_id),
        repo: Repository = Depends(get_repository),
    ) -> dict:
        run = repo.get_run(run_id, user_id)
        if not run:
            raise HTTPException(status_code=404, detail="Run not found")
        if run["status"] != "in_progress":
            raise HTTPException(status_code=409, detail="Run is not in progress")

        question = public_question(run["current_step"], run["profile"])
        if not question:
            raise HTTPException(status_code=409, detail="Run is ready to complete")

        previous_profile = deepcopy(run["profile"])
        try:
            effect = apply_answer(run["profile"], question["id"], answer.value)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        next_step = run["current_step"] + 1
        next_question = public_question(next_step, run["profile"])
        repo.save_answer(
            run,
            question["id"],
            answer.value,
            effect,
            next_step,
            "ready_to_complete" if next_question is None else "in_progress",
            previous_profile,
        )
        return {
            "run_id": run["id"],
            "status": "ready_to_complete" if next_question is None else "in_progress",
            "profile_delta": effect,
            "question": next_question,
        }

    @app.post("/runs/{run_id}/back", response_model=RunOut)
    def previous_question(
        run_id: str,
        user_id: str = Depends(get_user_id),
        repo: Repository = Depends(get_repository),
    ) -> dict:
        run = repo.get_run(run_id, user_id)
        if not run:
            raise HTTPException(status_code=404, detail="Run not found")
        if run["status"] not in {"in_progress", "ready_to_complete"}:
            raise HTTPException(status_code=409, detail="Run cannot be rewound")
        rewound = repo.rewind_last_answer(run)
        if not rewound:
            raise HTTPException(status_code=409, detail="No previous question to return to")
        return {
            "id": rewound["id"],
            "status": rewound["status"],
            "current_step": rewound["current_step"],
            "question": public_question(rewound["current_step"], rewound["profile"]),
        }

    @app.post("/runs/{run_id}/complete")
    async def complete_run(
        run_id: str,
        user_id: str = Depends(get_user_id),
        repo: Repository = Depends(get_repository),
    ) -> dict:
        run = repo.get_run(run_id, user_id)
        if not run:
            raise HTTPException(status_code=404, detail="Run not found")
        if run["status"] == "completed":
            latest = repo.latest_result(user_id)
            if latest:
                return latest
        if run["current_step"] < 1:
            raise HTTPException(status_code=409, detail="Answer at least one discovery question first")

        result, score_snapshot = await generate_result(run["profile"])
        repo.complete_run(run, result, score_snapshot)
        return result

    @app.get("/profile", response_model=ProfileOut)
    def get_profile(
        user_id: str = Depends(get_user_id),
        repo: Repository = Depends(get_repository),
    ) -> dict:
        return {"user_id": user_id, "profile": repo.ensure_profile(user_id), "latest_result": repo.latest_result(user_id)}

    @app.get("/runs", response_model=RunsOut)
    def get_runs(
        user_id: str = Depends(get_user_id),
        repo: Repository = Depends(get_repository),
    ) -> dict:
        return {"runs": repo.list_runs(user_id)}

    @app.get("/market/roles")
    def get_market_roles() -> dict:
        return {"roles": roles_market()}

    @app.get("/market/reality-check")
    async def get_market_reality_check(role_id: str) -> dict:
        reality = await market_reality_check(role_id)
        if not reality:
            raise HTTPException(status_code=404, detail="Role not found")
        return reality

    @app.get("/glossary")
    def get_glossary() -> dict:
        return {"terms": all_glossary()}

    @app.get("/roles/{role_id}/positions")
    def get_positions(role_id: str) -> dict:
        positions = positions_for_role(role_id)
        if not positions:
            raise HTTPException(status_code=404, detail="Role not found")
        return {"roleId": role_id, "positions": positions}

    frontend_dir = Path(__file__).resolve().parents[2] / "frontend"
    if frontend_dir.is_dir():
        app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")

    return app


app = create_app()
