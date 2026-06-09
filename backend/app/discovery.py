from __future__ import annotations

import math
import re
from copy import deepcopy
from typing import Any

from .data import CAREER_ROLES, EMPTY_PROFILE, INTENT_ANCHORS, JOB_POSITIONS, MARKET_SOURCES, QUESTIONS, TERM_GLOSSARY, VERIFICATION_QUESTIONS


MAX_QUESTIONS_PER_RUN = 22
MIN_QUESTIONS_BEFORE_COMPLETE = 18


def _ensure_profile(profile: dict[str, Any]) -> dict[str, Any]:
    for key, value in deepcopy(EMPTY_PROFILE).items():
        profile.setdefault(key, value)
    profile.setdefault(
        "_run_state",
        {
            "answered_question_ids": [],
            "skipped_question_ids": [],
            "last_input_types": [],
            "verification_count": 0,
            "semantic_anchor_scores": {},
        },
    )
    return profile


def _merge_numeric(target: dict[str, float], updates: dict[str, float], multiplier: float = 1.0) -> None:
    for key, value in updates.items():
        target[key] = round(float(target.get(key, 0.0)) + (float(value) * multiplier), 3)


def _merge_key_values(target: dict[str, Any], updates: dict[str, Any]) -> None:
    for key, value in updates.items():
        target[key] = value


def _merge_effect(profile: dict[str, Any], effect: dict[str, Any], multiplier: float = 1.0) -> dict[str, Any]:
    _ensure_profile(profile)
    for bucket in ("signals", "riasec", "big5", "skills", "indirect_skills"):
        if bucket in effect:
            _merge_numeric(profile[bucket], effect[bucket], multiplier)
    for bucket in ("learning_context", "constraints", "semantic_reflection"):
        if bucket in effect:
            _merge_key_values(profile[bucket], effect[bucket])
    return profile


def _merge_effect_into(effect: dict[str, Any], updates: dict[str, Any], multiplier: float = 1.0) -> dict[str, Any]:
    for bucket in ("signals", "riasec", "big5", "skills", "indirect_skills"):
        if bucket in updates:
            effect.setdefault(bucket, {})
            _merge_numeric(effect[bucket], updates[bucket], multiplier)
    for bucket in ("learning_context", "constraints", "semantic_reflection"):
        if bucket in updates:
            effect.setdefault(bucket, {})
            _merge_key_values(effect[bucket], updates[bucket])
    return effect


def _empty_effect() -> dict[str, Any]:
    return {"signals": {}, "riasec": {}, "big5": {}, "skills": {}, "indirect_skills": {}, "learning_context": {}, "constraints": {}, "semantic_reflection": {}}


def public_question(index: int, profile: dict[str, Any]) -> dict[str, Any] | None:
    _ensure_profile(profile)
    question = select_next_question(profile)
    if question is None:
        return None

    answered_count = len(profile["_run_state"]["answered_question_ids"])
    public = deepcopy(question)
    public["progress"] = answered_count + 1
    public["total"] = MAX_QUESTIONS_PER_RUN
    public["confidence"] = confidence_score(profile)
    public["technicalTerms"] = glossary_terms_for_question(public)
    public["canComplete"] = can_complete(profile)

    for choice in public.get("choices", []):
        choice.pop("effects", None)
    public.pop("low_effects", None)
    public.pop("high_effects", None)
    return public


def select_next_question(profile: dict[str, Any]) -> dict[str, Any] | None:
    _ensure_profile(profile)
    run_state = profile["_run_state"]
    answered = set(run_state["answered_question_ids"])
    answered_count = len(answered)

    if can_complete(profile):
        return None

    verifier = _verification_question(profile)
    if verifier and verifier["id"] not in answered:
        return verifier

    candidates = [question for question in QUESTIONS if question["id"] not in answered]
    if not candidates:
        return None

    max_level = _max_difficulty(answered_count, profile)
    candidates = [question for question in candidates if question.get("difficulty_level", 1) <= max_level]
    candidates = _avoid_repeated_input_types(candidates, run_state.get("last_input_types", [])) or candidates
    candidates = sorted(candidates, key=lambda q: (q.get("difficulty_level", 1), _question_priority(q, profile)))
    return candidates[0] if candidates else None


def _max_difficulty(answered_count: int, profile: dict[str, Any]) -> int:
    confidence = confidence_score(profile)
    if answered_count < 4:
        return 1
    if answered_count < 8:
        return 2
    if answered_count < 11:
        return 3
    if confidence >= 62 or answered_count >= 12:
        return 5
    return 4


def _avoid_repeated_input_types(candidates: list[dict[str, Any]], last_input_types: list[str]) -> list[dict[str, Any]]:
    if len(last_input_types) < 2 or last_input_types[-1] != last_input_types[-2]:
        return candidates
    repeated = last_input_types[-1]
    return [question for question in candidates if question["input_type"] != repeated]


def _question_priority(question: dict[str, Any], profile: dict[str, Any]) -> float:
    if question["input_type"] == "text_reflection" and not profile.get("semantic_reflection", {}).get("text"):
        return -4
    if question.get("privacy_level") and len(profile["_run_state"]["answered_question_ids"]) < 4:
        return 5
    return 0


def _verification_question(profile: dict[str, Any]) -> dict[str, Any] | None:
    run_state = profile["_run_state"]
    if run_state.get("verification_count", 0) >= 2 or len(run_state["answered_question_ids"]) < 7:
        return None

    signals = profile.get("signals", {})
    answered = set(run_state["answered_question_ids"])

    if signals.get("communication", 0) >= 3 and signals.get("analytical", 0) >= 3 and "verify_people_solo" not in answered:
        return deepcopy(VERIFICATION_QUESTIONS[0])
    if signals.get("creativity", 0) >= 3 and signals.get("detail_orientation", 0) >= 3 and "verify_creative_structured" not in answered:
        return deepcopy(VERIFICATION_QUESTIONS[1])
    return None


def can_complete(profile: dict[str, Any]) -> bool:
    _ensure_profile(profile)
    answered_count = len(profile["_run_state"]["answered_question_ids"])
    has_reflection = bool(profile.get("semantic_reflection", {}).get("text"))
    return answered_count >= MIN_QUESTIONS_BEFORE_COMPLETE and has_reflection and confidence_score(profile) >= 58


def confidence_score(profile: dict[str, Any]) -> int:
    _ensure_profile(profile)
    profile_strength = sum(
        abs(float(value))
        for bucket in ("signals", "riasec", "big5", "indirect_skills")
        for value in profile.get(bucket, {}).values()
        if isinstance(value, (int, float))
    )
    answered = len(profile["_run_state"]["answered_question_ids"])
    evidence = min(42, profile_strength * 1.25)
    progress = min(42, (answered / MAX_QUESTIONS_PER_RUN) * 42)
    reflection_bonus = 8 if profile.get("semantic_reflection", {}).get("text") else 0
    return max(8, min(95, round(evidence + progress + reflection_bonus)))


def apply_answer(profile: dict[str, Any], question_id: str, value: Any) -> dict[str, Any]:
    _ensure_profile(profile)
    question = _question_by_id(question_id)
    if not question:
        raise ValueError("Unknown question")

    effect = _empty_effect()
    input_type = question["input_type"]

    if value == "__skip__":
        if not question.get("can_skip"):
            raise ValueError("This question cannot be skipped")
        profile["_run_state"]["skipped_question_ids"].append(question_id)
        _record_answer_state(profile, question)
        return effect

    if input_type in {"scenario_cards", "pairwise", "card_stack"}:
        choice = _choice_by_id(question, str(value))
        if not choice:
            raise ValueError("Answer must match one of the choices")
        effect = deepcopy(choice.get("effects", _empty_effect()))
        _merge_effect(profile, effect)

    elif input_type in {"chips"}:
        selected = value if isinstance(value, list) else []
        max_selected = question.get("max", len(question.get("choices", [])))
        for choice_id in selected[:max_selected]:
            _apply_choice_effect(question, str(choice_id), profile, effect)

    elif input_type in {"ranking", "drag_sort", "timeline_builder"}:
        ranked = value if isinstance(value, list) else []
        multipliers = [1.0, 0.8, 0.6, 0.4, 0.25]
        for index, choice_id in enumerate(ranked[: len(multipliers)]):
            _apply_choice_effect(question, str(choice_id), profile, effect, multipliers[index])

    elif input_type == "drop_zone":
        if not isinstance(value, dict):
            raise ValueError("Drop-zone answer must be a map of zone IDs to choice IDs")
        zone_weights = {"natural": 1.0, "energizes": 1.0, "true": 1.0, "maybe": 0.45, "neutral": 0.35, "sometimes": 0.45, "draining": -0.15, "drains": -0.15, "rare": -0.15}
        for zone_id, choice_ids in value.items():
            multiplier = zone_weights.get(zone_id, 0.4)
            for choice_id in choice_ids if isinstance(choice_ids, list) else []:
                _apply_choice_effect(question, str(choice_id), profile, effect, multiplier)

    elif input_type == "budget_allocation":
        if not isinstance(value, dict):
            raise ValueError("Budget answer must be a map of choice IDs to points")
        budget = max(1, int(question.get("budget", 10)))
        for choice_id, points in value.items():
            try:
                multiplier = max(0.0, float(points)) / budget
            except (TypeError, ValueError):
                multiplier = 0.0
            _apply_choice_effect(question, str(choice_id), profile, effect, multiplier)

    elif input_type == "slider":
        try:
            numeric = max(0.0, min(100.0, float(value)))
        except (TypeError, ValueError) as exc:
            raise ValueError("Slider answer must be numeric") from exc
        high = numeric / 100
        low = 1 - high
        low_effect = deepcopy(question.get("low_effects", _empty_effect()))
        high_effect = deepcopy(question.get("high_effects", _empty_effect()))
        _merge_effect_into(effect, low_effect, low)
        _merge_effect_into(effect, high_effect, high)
        _merge_effect(profile, low_effect, low)
        _merge_effect(profile, high_effect, high)

    elif input_type == "text_reflection":
        text = str(value or "").strip()
        if len(text) < int(question.get("min_length", 1)):
            raise ValueError("Please write a little more so the reflection can be useful")
        semantic_effect = analyze_reflection(text)
        _merge_effect_into(effect, semantic_effect)
        _merge_effect(profile, semantic_effect)

    else:
        raise ValueError("Unsupported question type")

    _record_answer_state(profile, question)
    return effect


def _apply_choice_effect(question: dict[str, Any], choice_id: str, profile: dict[str, Any], effect: dict[str, Any], multiplier: float = 1.0) -> None:
    choice = _choice_by_id(question, choice_id)
    if choice:
        choice_effect = deepcopy(choice.get("effects", _empty_effect()))
        _merge_effect_into(effect, choice_effect, multiplier)
        _merge_effect(profile, choice_effect, multiplier)


def _record_answer_state(profile: dict[str, Any], question: dict[str, Any]) -> None:
    run_state = profile["_run_state"]
    if question["id"] not in run_state["answered_question_ids"]:
        run_state["answered_question_ids"].append(question["id"])
    run_state["last_input_types"] = (run_state.get("last_input_types", []) + [question["input_type"]])[-4:]
    if question["id"].startswith("verify_"):
        run_state["verification_count"] = run_state.get("verification_count", 0) + 1


def _question_by_id(question_id: str) -> dict[str, Any] | None:
    all_questions = QUESTIONS + VERIFICATION_QUESTIONS
    return next((item for item in all_questions if item["id"] == question_id), None)


def _choice_by_id(question: dict[str, Any], choice_id: str) -> dict[str, Any] | None:
    return next((choice for choice in question.get("choices", []) if choice["id"] == choice_id), None)


def analyze_reflection(text: str) -> dict[str, Any]:
    scores = semantic_anchor_scores(text)
    best = sorted(scores.items(), key=lambda item: item[1], reverse=True)[:3]
    effect = _empty_effect()
    effect["semantic_reflection"] = {
        "text": text,
        "anchor_scores": {key: round(score, 3) for key, score in best},
        "method": "local-lexical-fallback",
    }
    for anchor_id, score in best:
        if score <= 0:
            continue
        anchor_effect = INTENT_ANCHORS[anchor_id]["effects"]
        _merge_effect_into(effect, anchor_effect, min(1.0, score * 1.4))
    return effect


def semantic_anchor_scores(text: str) -> dict[str, float]:
    user_tokens = _tokens(text)
    scores: dict[str, float] = {}
    for anchor_id, anchor in INTENT_ANCHORS.items():
        anchor_tokens = _tokens(anchor["text"])
        overlap = len(user_tokens.intersection(anchor_tokens))
        union = len(user_tokens.union(anchor_tokens)) or 1
        scores[anchor_id] = overlap / union
    return scores


def _tokens(text: str) -> set[str]:
    stop_words = {"the", "a", "an", "and", "or", "to", "of", "in", "for", "with", "i", "it", "is", "was", "when", "that"}
    return {token for token in re.findall(r"[a-zA-Z]{3,}", text.lower()) if token not in stop_words}


def score_roles(profile: dict[str, Any]) -> list[dict[str, Any]]:
    _ensure_profile(profile)
    scored = []
    for role in CAREER_ROLES:
        score = 0.0
        for bucket, weights in role["weights"].items():
            for key, weight in weights.items():
                score += float(profile.get(bucket, {}).get(key, 0.0)) * weight

        matched_skills = sorted(set(profile.get("skills", {})).intersection(role["skills"]))
        score += len(matched_skills) * 0.65
        context_adjustment = _context_adjustment(profile, role)
        score += context_adjustment
        scored.append(
            {
                "id": role["id"],
                "title": role["title"],
                "plainTitle": role["plain_title"],
                "family": role["family"],
                "score": round(score, 3),
                "matchedSkills": matched_skills,
                "market": role["market"],
            }
        )

    return sorted(scored, key=lambda item: item["score"], reverse=True)


def _context_adjustment(profile: dict[str, Any], role: dict[str, Any]) -> float:
    constraints = profile.get("constraints", {})
    learning = profile.get("learning_context", {})
    adjustment = 0.0
    if learning.get("daily_study_time") in {"under_30_minutes", "30_60_minutes"} and role["market"]["entry_barrier"] == "High":
        adjustment -= 1.2
    if constraints.get("device_access") == "phone_only" and role["id"] in {"cloud_devops_engineer", "ai_ml_engineer"}:
        adjustment -= 1.0
    if constraints.get("entry_strategy") == "accessible_first" and role["market"]["entry_barrier"] in {"Low", "Low-Medium"}:
        adjustment += 0.8
    if constraints.get("entry_strategy") == "specialty_slow" and role["market"]["entry_barrier"] == "High":
        adjustment += 0.5
    return adjustment


def deterministic_result(profile: dict[str, Any], ranked_roles: list[dict[str, Any]]) -> dict[str, Any]:
    top_three = ranked_roles[:3]
    return {
        "bestCareer": _career_result(top_three[0], profile, rank="best"),
        "runnerUps": [_career_result(role, profile, rank="runner_up") for role in top_three[1:3]],
        "profileSummary": summarize_profile(profile),
        "marketFrame": {
            "region": "Global/remote",
            "confidence": "Medium",
            "note": "Market signals are educational snapshots, not a promise of being hired.",
            "sources": MARKET_SOURCES,
        },
        "generatedBy": "guided-discovery",
    }


def _career_result(scored_role: dict[str, Any], profile: dict[str, Any], rank: str) -> dict[str, Any]:
    role = next(item for item in CAREER_ROLES if item["id"] == scored_role["id"])
    missing_skills = [skill for skill in role["skills"] if skill not in scored_role["matchedSkills"]][:5]
    readiness = readiness_score(role, scored_role, missing_skills, profile)
    return {
        "id": role["id"],
        "title": role["title"],
        "plainTitle": role["plain_title"],
        "family": role["family"],
        "summary": role["summary"],
        "fitExplanation": _fit_explanation(role, profile, scored_role, rank),
        "personalityMatch": _personality_match(profile),
        "jobDemandOutlook": {
            **role["market"],
            "region": "Global/remote",
            "confidence": role["market"]["remote_confidence"],
            "sourceNote": "Demand label is a dated educational signal, not live job-board probability.",
        },
        "hiringReadiness": readiness,
        "skillGaps": missing_skills,
        "roadmap": role["roadmap"],
        "portfolioProjects": role["projects"],
        "matchedSkills": scored_role["matchedSkills"],
        "tooltipTerms": glossary_terms_for_text(" ".join([role["title"], role["summary"], " ".join(role["skills"]), " ".join(role["roadmap"])])),
    }


def readiness_score(role: dict[str, Any], scored_role: dict[str, Any], missing_skills: list[str], profile: dict[str, Any]) -> dict[str, Any]:
    demand_points = {"High": 24, "Medium-High": 20, "Medium": 16, "Low-Medium": 12}.get(role["market"]["demand"], 14)
    barrier_points = {"Low": 24, "Low-Medium": 20, "Medium": 16, "High": 10}.get(role["market"]["entry_barrier"], 14)
    competition_points = {"Low": 18, "Medium": 14, "High": 9}.get(role["market"]["competition"], 12)
    skill_points = min(24, len(scored_role["matchedSkills"]) * 5)
    gap_penalty = min(10, len(missing_skills) * 2)
    context_penalty = 5 if profile.get("learning_context", {}).get("daily_study_time") == "under_30_minutes" and role["market"]["entry_barrier"] == "High" else 0
    score = max(20, min(96, demand_points + barrier_points + competition_points + skill_points - gap_penalty - context_penalty))
    return {
        "score": score,
        "label": "Strong starter path" if score >= 72 else "Promising with focused preparation" if score >= 55 else "Longer ramp-up needed",
        "factors": {
            "marketDemand": role["market"]["demand"],
            "entryBarrier": role["market"]["entry_barrier"],
            "competition": role["market"]["competition"],
            "matchedSkillCount": len(scored_role["matchedSkills"]),
            "gapCount": len(missing_skills),
        },
    }


def summarize_profile(profile: dict[str, Any]) -> dict[str, Any]:
    _ensure_profile(profile)
    return {
        "topSignals": _top_items(profile.get("signals", {}), 4),
        "riasecPattern": _top_items(profile.get("riasec", {}), 3),
        "workStyle": _top_items(profile.get("big5", {}), 3),
        "evidenceSkills": _top_items(profile.get("skills", {}), 6),
        "indirectSkills": _top_items(profile.get("indirect_skills", {}), 6),
        "learningContext": profile.get("learning_context", {}),
        "constraints": profile.get("constraints", {}),
        "semanticReflection": profile.get("semantic_reflection", {}),
    }


def _top_items(values: dict[str, Any], count: int) -> list[dict[str, Any]]:
    numeric = [(key, value) for key, value in values.items() if isinstance(value, (int, float)) and value > 0]
    return [
        {"name": key.replace("_", " "), "score": round(value, 2)}
        for key, value in sorted(numeric, key=lambda item: item[1], reverse=True)[:count]
    ]


def _fit_explanation(role: dict[str, Any], profile: dict[str, Any], scored_role: dict[str, Any], rank: str) -> str:
    summary = summarize_profile(profile)
    top_signals = ", ".join(item["name"] for item in summary["topSignals"][:3]) or "your current evidence"
    indirect = ", ".join(item["name"] for item in summary["indirectSkills"][:2]) or "beginner-friendly strengths"
    prefix = "Best match" if rank == "best" else "Runner-up"
    return f"{prefix}: {role['plain_title']} fits your pattern of {top_signals}, with early evidence around {indirect}."


def _personality_match(profile: dict[str, Any]) -> str:
    riasec = _top_items(profile.get("riasec", {}), 2)
    big5 = _top_items(profile.get("big5", {}), 2)
    riasec_text = " and ".join(item["name"] for item in riasec) or "balanced interests"
    big5_text = " and ".join(item["name"] for item in big5) or "adaptable work style"
    return f"Career-exploration pattern: {riasec_text}; work-style evidence: {big5_text}. This is guidance, not a diagnosis."


def roles_market() -> list[dict[str, Any]]:
    return [
        {
            "id": role["id"],
            "title": role["title"],
            "plainTitle": role["plain_title"],
            "family": role["family"],
            "summary": role["summary"],
            "skills": role["skills"],
            "market": {**role["market"], "region": "Global/remote", "sourceConfidence": "Medium"},
            "tooltipTerms": glossary_terms_for_text(" ".join([role["title"], role["summary"], " ".join(role["skills"])])),
        }
        for role in CAREER_ROLES
    ]


def positions_for_role(role_id: str) -> list[dict[str, Any]]:
    if role_id in JOB_POSITIONS:
        return JOB_POSITIONS[role_id]
    role = next((item for item in CAREER_ROLES if item["id"] == role_id), None)
    if not role:
        return []
    return [
        {
            "title": role["title"],
            "level": "Entry/Junior",
            "skills": role["skills"][:4],
            "portfolio": role["projects"][:2],
        }
    ]


def glossary_terms_for_question(question: dict[str, Any]) -> dict[str, str]:
    text_parts = [question.get("prompt", ""), question.get("context", "")]
    text_parts.extend(choice.get("label", "") for choice in question.get("choices", []))
    return glossary_terms_for_text(" ".join(text_parts + question.get("technical_terms", [])))


def glossary_terms_for_text(text: str) -> dict[str, str]:
    found = {}
    for term, definition in TERM_GLOSSARY.items():
        if re.search(rf"\b{re.escape(term)}\b", text, re.IGNORECASE):
            found[term] = definition
    return found


def all_glossary() -> dict[str, str]:
    return TERM_GLOSSARY


async def market_reality_check(role_id: str) -> dict[str, Any]:
    role = next((item for item in CAREER_ROLES if item["id"] == role_id), None)
    if not role:
        return {}
    # Network-free fallback by default; runtime deployments can replace this with a live provider.
    entry_signal = "moderate"
    if role["market"]["entry_barrier"] in {"Low", "Low-Medium"}:
        entry_signal = "stronger"
    elif role["market"]["entry_barrier"] == "High":
        entry_signal = "limited"
    return {
        "roleId": role_id,
        "title": role["title"],
        "snapshot": {
            "postingCount": None,
            "entryLevelSignal": entry_signal,
            "remoteAvailability": role["market"]["remote_confidence"],
            "demandLabel": role["market"]["demand"],
            "competition": role["market"]["competition"],
            "source": "Local market baseline",
            "sourceUrl": MARKET_SOURCES[0]["url"],
            "fetchedAt": "runtime",
        },
        "warning": "This is a market snapshot, not a hiring guarantee.",
        "beginnerAdvice": f"Start with visible proof: {', '.join(role['projects'][:2])}.",
    }
