from __future__ import annotations

import json
import re
from typing import Any

import httpx

from .config import get_settings
from .discovery import deterministic_result, score_roles, summarize_profile


def _extract_json(text: str) -> dict[str, Any] | None:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?", "", text).strip()
        text = re.sub(r"```$", "", text).strip()
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None


def _valid_result(payload: dict[str, Any]) -> bool:
    return (
        isinstance(payload.get("bestCareer"), dict)
        and isinstance(payload.get("runnerUps"), list)
        and len(payload["runnerUps"]) == 2
        and all(isinstance(item, dict) for item in payload["runnerUps"])
    )


def _normalize_fragment(text: str) -> str:
    normalized = re.sub(r"[\r\n]+", " ", text.strip())
    normalized = re.sub(r"\s+", " ", normalized)
    normalized = re.sub(r"(^|\s)[-*0-9.)]+(?=\s)", " ", normalized)
    return normalized.strip(" .")


def _has_any(text: str, terms: set[str]) -> bool:
    return any(term in text for term in terms)


def _fallback_polish(text: str) -> dict[str, Any]:
    fragment = _normalize_fragment(text)
    lowered = fragment.lower()

    help_terms = {"help", "friend", "teach", "explain", "support", "people", "team", "classmate"}
    organize_terms = {"organize", "notes", "messy", "clear", "plan", "sort", "structure", "arrange", "clean"}
    solve_terms = {"solve", "fix", "problem", "stuck", "find", "answer", "debug", "why", "work"}
    create_terms = {"create", "design", "make", "build", "draw", "idea", "story", "content"}
    learn_terms = {"learn", "study", "research", "search", "read", "practice", "try"}
    pressure_terms = {"deadline", "fast", "pressure", "urgent", "quick", "stress", "busy"}

    if not fragment:
        polished = "I am still exploring what I enjoy, but I want to notice the kinds of tasks that make me curious and motivated."
    elif _has_any(lowered, help_terms) and _has_any(lowered, organize_terms):
        polished = (
            "I enjoyed helping someone make sense of confusing information. "
            "I organized the main points into a clearer plan so the next step felt easier to understand."
        )
    elif _has_any(lowered, solve_terms) and _has_any(lowered, organize_terms):
        polished = (
            "I enjoyed taking a messy problem and breaking it into smaller, clearer parts. "
            "I felt motivated when I could find a practical way to move it forward."
        )
    elif _has_any(lowered, help_terms):
        polished = (
            "I enjoyed supporting someone and explaining things in a way that felt easier to follow. "
            "It felt meaningful to help another person feel less stuck."
        )
    elif _has_any(lowered, organize_terms):
        polished = (
            "I enjoyed turning scattered information into something more organized and useful. "
            "I liked making the situation feel clearer and easier to act on."
        )
    elif _has_any(lowered, solve_terms):
        polished = (
            "I enjoyed working through a problem step by step until I could understand what was happening. "
            "I liked the feeling of making progress after being unsure at first."
        )
    elif _has_any(lowered, create_terms):
        polished = (
            "I enjoyed shaping an idea into something real that other people could see or use. "
            "I liked making choices about how the result should look, feel, or work."
        )
    elif _has_any(lowered, learn_terms):
        polished = (
            "I enjoyed learning something new by exploring, practicing, and connecting ideas. "
            "I felt interested when each small discovery helped me understand the topic better."
        )
    elif _has_any(lowered, pressure_terms):
        polished = (
            "I noticed that time pressure affects how I work, so I prefer a clear plan and realistic priorities. "
            "I can do better when the next step is simple and visible."
        )
    else:
        polished = (
            f"I enjoyed this experience because it gave me a chance to think carefully and make progress: {fragment}. "
            "I want to understand which parts of that work match my strengths."
        )

    return {
        "polishedText": polished,
        "tips": ["I turned rough notes into a simple reflection while keeping the original meaning."],
        "generatedBy": "local-optimizer",
    }


async def polish_reflection_text(text: str) -> dict[str, Any]:
    text = text.strip()
    if not text:
        return _fallback_polish(text)

    settings = get_settings()
    if not settings.gemini_api_key:
        return _fallback_polish(text)

    prompt = {
        "instruction": (
            "Polish the user's rough career-discovery reflection into clear, simple English. "
            "The user may write fragments, mixed words, or bullet points and may be a non-native English speaker. "
            "Convert the idea into one short, natural first-person paragraph. Preserve the user's meaning, "
            "do not add specific events that are not implied, and return JSON only."
        ),
        "userText": text,
        "requiredShape": {
            "polishedText": "string, one short paragraph of simple polished English preserving the user's ideas",
            "tips": "array of 1-3 short writing tips",
        },
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent"

    try:
        async with httpx.AsyncClient(timeout=14) as client:
            response = await client.post(
                url,
                headers={"x-goog-api-key": settings.gemini_api_key, "Content-Type": "application/json"},
                json={
                    "contents": [{"parts": [{"text": json.dumps(prompt)}]}],
                    "generationConfig": {
                        "responseMimeType": "application/json",
                        "temperature": 0.2,
                        "thinkingConfig": {"thinkingBudget": 0},
                    },
                },
            )
            response.raise_for_status()
            data = response.json()
            model_text = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = _extract_json(model_text)
            if parsed and isinstance(parsed.get("polishedText"), str):
                return {
                    "polishedText": parsed["polishedText"].strip(),
                    "tips": parsed.get("tips") if isinstance(parsed.get("tips"), list) else [],
                    "generatedBy": "gemini",
                }
    except Exception:
        pass

    fallback = _fallback_polish(text)
    fallback["generatedBy"] = "local-optimizer-after-ai-error"
    return fallback


async def generate_result(profile: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    ranked_roles = score_roles(profile)
    fallback = deterministic_result(profile, ranked_roles)
    score_snapshot = {"rankedRoles": ranked_roles, "profileSummary": summarize_profile(profile)}

    settings = get_settings()
    if not settings.gemini_api_key:
        return fallback, score_snapshot

    prompt = {
        "instruction": (
            "You are a careful career discovery assistant. Return strict JSON only. "
            "Do not claim a guaranteed hiring probability. Use readiness scoring and dated market confidence."
        ),
        "profileSummary": summarize_profile(profile),
        "rankedRoles": ranked_roles[:6],
        "requiredShape": {
            "bestCareer": "object with title, fitExplanation, personalityMatch, jobDemandOutlook, hiringReadiness, skillGaps, roadmap, portfolioProjects",
            "runnerUps": "array of exactly two career objects with the same fields",
            "marketFrame": "object explaining global/remote confidence",
        },
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent"

    try:
        async with httpx.AsyncClient(timeout=18) as client:
            response = await client.post(
                url,
                headers={"x-goog-api-key": settings.gemini_api_key, "Content-Type": "application/json"},
                json={
                    "contents": [{"parts": [{"text": json.dumps(prompt)}]}],
                    "generationConfig": {
                        "responseMimeType": "application/json",
                        "temperature": 0.35,
                        "thinkingConfig": {"thinkingBudget": 0},
                    },
                },
            )
            response.raise_for_status()
            data = response.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = _extract_json(text)
            if parsed and _valid_result(parsed):
                parsed["generatedBy"] = "gemini"
                return parsed, score_snapshot
    except Exception:
        pass

    fallback["generatedBy"] = "deterministic-fallback-after-ai-error"
    return fallback, score_snapshot
