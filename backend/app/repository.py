from __future__ import annotations

import json
import sqlite3
import uuid
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .data import EMPTY_PROFILE


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


class Repository:
    def __init__(self, database_path: str) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def init_db(self) -> None:
        with self.connect() as db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS profiles (
                    user_id TEXT PRIMARY KEY,
                    profile_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS discovery_runs (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    current_step INTEGER NOT NULL,
                    profile_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS answers (
                    id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    question_id TEXT NOT NULL,
                    value_json TEXT NOT NULL,
                    effect_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(run_id) REFERENCES discovery_runs(id)
                );

                CREATE TABLE IF NOT EXISTS career_results (
                    id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    score_snapshot_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(run_id) REFERENCES discovery_runs(id)
                );
                """
            )

    def ensure_profile(self, user_id: str) -> dict[str, Any]:
        with self.connect() as db:
            row = db.execute("SELECT profile_json FROM profiles WHERE user_id = ?", (user_id,)).fetchone()
            if row:
                return json.loads(row["profile_json"])

            profile = deepcopy(EMPTY_PROFILE)
            db.execute(
                "INSERT INTO profiles (user_id, profile_json, updated_at) VALUES (?, ?, ?)",
                (user_id, json.dumps(profile), utc_now()),
            )
            return profile

    def update_profile(self, user_id: str, profile: dict[str, Any]) -> None:
        with self.connect() as db:
            db.execute(
                """
                INSERT INTO profiles (user_id, profile_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET profile_json = excluded.profile_json, updated_at = excluded.updated_at
                """,
                (user_id, json.dumps(profile), utc_now()),
            )

    def create_run(self, user_id: str) -> dict[str, Any]:
        profile = self.ensure_profile(user_id)
        profile["_run_state"] = {
            "answered_question_ids": [],
            "skipped_question_ids": [],
            "last_input_types": [],
            "verification_count": 0,
            "semantic_anchor_scores": {},
        }
        profile["semantic_reflection"] = {}
        run = {
            "id": str(uuid.uuid4()),
            "user_id": user_id,
            "status": "in_progress",
            "current_step": 0,
            "profile": profile,
            "created_at": utc_now(),
            "updated_at": utc_now(),
        }
        with self.connect() as db:
            db.execute(
                """
                INSERT INTO discovery_runs
                (id, user_id, status, current_step, profile_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run["id"],
                    user_id,
                    run["status"],
                    run["current_step"],
                    json.dumps(run["profile"]),
                    run["created_at"],
                    run["updated_at"],
                ),
            )
        return run

    def get_run(self, run_id: str, user_id: str) -> dict[str, Any] | None:
        with self.connect() as db:
            row = db.execute(
                "SELECT * FROM discovery_runs WHERE id = ? AND user_id = ?",
                (run_id, user_id),
            ).fetchone()
        if not row:
            return None
        return {
            "id": row["id"],
            "user_id": row["user_id"],
            "status": row["status"],
            "current_step": row["current_step"],
            "profile": json.loads(row["profile_json"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def save_answer(
        self,
        run: dict[str, Any],
        question_id: str,
        value: Any,
        effect: dict[str, Any],
        next_step: int,
        status: str = "in_progress",
        previous_profile: dict[str, Any] | None = None,
    ) -> None:
        now = utc_now()
        stored_effect = deepcopy(effect)
        if previous_profile is not None:
            stored_effect["_previous_profile"] = previous_profile
        with self.connect() as db:
            db.execute(
                """
                INSERT INTO answers (id, run_id, question_id, value_json, effect_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (str(uuid.uuid4()), run["id"], question_id, json.dumps(value), json.dumps(stored_effect), now),
            )
            db.execute(
                """
                UPDATE discovery_runs
                SET current_step = ?, status = ?, profile_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (next_step, status, json.dumps(run["profile"]), now, run["id"]),
            )

    def rewind_last_answer(self, run: dict[str, Any]) -> dict[str, Any] | None:
        with self.connect() as db:
            row = db.execute(
                """
                SELECT id, effect_json FROM answers
                WHERE run_id = ?
                ORDER BY created_at DESC, id DESC
                LIMIT 1
                """,
                (run["id"],),
            ).fetchone()
            if not row:
                return None

            effect = json.loads(row["effect_json"])
            previous_profile = effect.get("_previous_profile")
            if previous_profile is None:
                return None

            now = utc_now()
            next_step = max(0, int(run["current_step"]) - 1)
            db.execute("DELETE FROM answers WHERE id = ?", (row["id"],))
            db.execute(
                """
                UPDATE discovery_runs
                SET current_step = ?, status = 'in_progress', profile_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (next_step, json.dumps(previous_profile), now, run["id"]),
            )

        run["current_step"] = next_step
        run["status"] = "in_progress"
        run["profile"] = previous_profile
        return run

    def complete_run(
        self,
        run: dict[str, Any],
        result: dict[str, Any],
        score_snapshot: dict[str, Any],
    ) -> None:
        now = utc_now()
        with self.connect() as db:
            db.execute(
                """
                INSERT INTO career_results (id, run_id, user_id, result_json, score_snapshot_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (str(uuid.uuid4()), run["id"], run["user_id"], json.dumps(result), json.dumps(score_snapshot), now),
            )
            db.execute(
                """
                UPDATE discovery_runs
                SET status = 'completed', profile_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (json.dumps(run["profile"]), now, run["id"]),
            )
        self.update_profile(run["user_id"], run["profile"])

    def latest_result(self, user_id: str) -> dict[str, Any] | None:
        with self.connect() as db:
            row = db.execute(
                """
                SELECT result_json, created_at FROM career_results
                WHERE user_id = ?
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (user_id,),
            ).fetchone()
        if not row:
            return None
        result = json.loads(row["result_json"])
        result["createdAt"] = row["created_at"]
        return result

    def list_runs(self, user_id: str) -> list[dict[str, Any]]:
        with self.connect() as db:
            rows = db.execute(
                """
                SELECT r.id, r.status, r.current_step, r.created_at, r.updated_at, cr.result_json
                FROM discovery_runs r
                LEFT JOIN career_results cr ON cr.run_id = r.id
                WHERE r.user_id = ?
                ORDER BY r.created_at DESC
                """,
                (user_id,),
            ).fetchall()
        runs = []
        for row in rows:
            result = json.loads(row["result_json"]) if row["result_json"] else None
            runs.append(
                {
                    "id": row["id"],
                    "status": row["status"],
                    "currentStep": row["current_step"],
                    "createdAt": row["created_at"],
                    "updatedAt": row["updated_at"],
                    "result": result,
                }
            )
        return runs
