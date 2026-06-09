from copy import deepcopy
from types import SimpleNamespace

import jwt
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import auth
from app.data import EMPTY_PROFILE, QUESTIONS, TERM_GLOSSARY
from app.discovery import apply_answer, deterministic_result, public_question, score_roles
from app.main import app, get_repository
from app.repository import Repository


def fresh_profile():
    return deepcopy(EMPTY_PROFILE)


def test_answer_updates_hidden_profile_signals():
    profile = fresh_profile()

    effect = apply_answer(profile, "warm_start_pattern", "clear_mess")

    assert effect["signals"]["detail_orientation"] == 1
    assert profile["indirect_skills"]["organizing_information"] == 2
    assert profile["_run_state"]["answered_question_ids"] == ["warm_start_pattern"]


def test_beginner_questions_are_not_technical_early():
    blocked_terms = {"API", "SQL", "backend", "frontend", "CI/CD", "SIEM", "database schema"}
    early_questions = [question for question in QUESTIONS if question["difficulty_level"] == 1]
    combined = " ".join(
        [question["prompt"] for question in early_questions]
        + [choice["label"] for question in early_questions for choice in question.get("choices", [])]
    )

    assert not any(term.lower() in combined.lower() for term in blocked_terms)


def test_question_styles_are_mixed():
    input_types = [question["input_type"] for question in QUESTIONS]

    assert len(set(input_types)) >= 8


def test_text_reflection_updates_semantic_anchor_scores():
    profile = fresh_profile()

    apply_answer(profile, "reflection_story", "I liked helping my friend organize confusing notes into a clear study plan.")

    reflection = profile["semantic_reflection"]
    assert reflection["text"]
    assert reflection["anchor_scores"]
    assert profile["signals"]["communication"] > 0 or profile["signals"]["detail_orientation"] > 0


def test_glossary_contains_beginner_definitions():
    assert "API" in TERM_GLOSSARY
    assert "app" in TERM_GLOSSARY["API"].lower()


def test_result_has_one_best_and_two_runner_ups():
    profile = fresh_profile()
    apply_answer(profile, "warm_start_pattern", "clear_mess")
    apply_answer(profile, "reflection_story", "I enjoy organizing messy information into clear answers.")
    ranked = score_roles(profile)

    result = deterministic_result(profile, ranked)

    assert result["bestCareer"]["title"]
    assert len(result["runnerUps"]) == 2
    assert "hiringReadiness" in result["bestCareer"]


def test_api_adaptive_run_flow(tmp_path):
    repo = Repository(str(tmp_path / "test.db"))
    app.dependency_overrides[get_repository] = lambda: repo
    client = TestClient(app)
    headers = {"X-Demo-User": "student-test"}

    created = client.post("/runs", json={}, headers=headers)
    assert created.status_code == 200
    run = created.json()
    assert run["question"]["id"] == public_question(0, repo.ensure_profile("student-test"))["id"]

    current_question = run["question"]
    answered = []
    for _ in range(18):
        answered.append(current_question["id"])
        response = client.post(
            f"/runs/{run['id']}/answer",
            json={"value": _answer_for(current_question)},
            headers=headers,
        )
        assert response.status_code == 200, response.text
        payload = response.json()
        if payload["question"] is None:
            break
        current_question = payload["question"]

    assert len(answered) >= 12
    assert len(answered) == len(set(answered))
    assert all(_difficulty_for(question_id) <= 3 for question_id in answered[:8])

    completed = client.post(f"/runs/{run['id']}/complete", headers=headers)
    assert completed.status_code == 200
    result = completed.json()
    assert result["bestCareer"]["title"]
    assert len(result["runnerUps"]) == 2

    glossary = client.get("/glossary")
    assert glossary.status_code == 200
    assert "API" in glossary.json()["terms"]

    app.dependency_overrides.clear()


def test_polish_endpoint_helps_rough_notes(tmp_path):
    repo = Repository(str(tmp_path / "test.db"))
    app.dependency_overrides[get_repository] = lambda: repo
    client = TestClient(app)

    response = client.post(
        "/assist/polish",
        json={"text": "- help friend understand notes\n- organize confusing plan"},
        headers={"X-Demo-User": "student-test"},
    )

    assert response.status_code == 200
    body = response.json()
    assert "polishedText" in body
    assert "help" in body["polishedText"].lower()
    assert "clear" in body["polishedText"].lower() or "organized" in body["polishedText"].lower()
    assert body["generatedBy"]

    app.dependency_overrides.clear()


def test_api_back_rewinds_last_answer(tmp_path):
    repo = Repository(str(tmp_path / "test.db"))
    app.dependency_overrides[get_repository] = lambda: repo
    client = TestClient(app)
    headers = {"X-Demo-User": "student-test"}

    created = client.post("/runs", json={}, headers=headers)
    run = created.json()
    first_question = run["question"]

    answered = client.post(
        f"/runs/{run['id']}/answer",
        json={"value": _answer_for(first_question)},
        headers=headers,
    )
    assert answered.status_code == 200
    assert answered.json()["question"]["id"] != first_question["id"]

    rewound = client.post(f"/runs/{run['id']}/back", json={}, headers=headers)
    assert rewound.status_code == 200
    assert rewound.json()["question"]["id"] == first_question["id"]

    app.dependency_overrides.clear()


def test_production_auth_rejects_demo_and_unverified_tokens(monkeypatch):
    settings = SimpleNamespace(environment="production", allow_demo_auth=False, supabase_jwt_secret=None)
    monkeypatch.setattr(auth, "get_settings", lambda: settings)

    with pytest.raises(HTTPException) as demo_error:
        auth.get_user_id(x_demo_user="impersonated-user")
    assert demo_error.value.status_code == 401

    token = jwt.encode({"sub": "impersonated-user"}, "untrusted", algorithm="HS256")
    with pytest.raises(HTTPException) as token_error:
        auth.get_user_id(authorization=f"Bearer {token}")
    assert token_error.value.status_code == 503


def test_production_auth_accepts_verified_token(monkeypatch):
    secret = "test-secret"
    settings = SimpleNamespace(environment="production", allow_demo_auth=False, supabase_jwt_secret=secret)
    monkeypatch.setattr(auth, "get_settings", lambda: settings)
    token = jwt.encode({"sub": "verified-user"}, secret, algorithm="HS256")

    assert auth.get_user_id(authorization=f"Bearer {token}") == "verified-user"


def test_frontend_is_served_by_backend():
    client = TestClient(app)

    response = client.get("/")

    assert response.status_code == 200
    assert "The Discovery Gazette" in response.text


def _difficulty_for(question_id):
    question = next(question for question in QUESTIONS if question["id"] == question_id)
    return question["difficulty_level"]


def _answer_for(question):
    input_type = question["input_type"]
    if input_type == "slider":
        return 65
    if input_type in {"ranking", "drag_sort", "timeline_builder"}:
        return [choice["id"] for choice in question["choices"]]
    if input_type == "chips":
        return [choice["id"] for choice in question["choices"][: min(3, question.get("max", 3))]]
    if input_type == "drop_zone":
        zones = question["zones"]
        return {zone["id"]: [] for zone in zones} | {zones[0]["id"]: [choice["id"] for choice in question["choices"]]}
    if input_type == "budget_allocation":
        budget = question.get("budget", 10)
        choices = question["choices"]
        return {choice["id"]: budget // len(choices) for choice in choices}
    if input_type == "text_reflection":
        return "I enjoyed helping someone organize a confusing task into a clear plan."
    return question["choices"][0]["id"]
