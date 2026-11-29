"""Model provider configuration and connectivity check for Role B."""
from dataclasses import dataclass
import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from dotenv import load_dotenv

from project.discovery.skills import Interpretation, Tag, Task, interpret, verify_skill_entailment

load_dotenv()

DEFAULT_GEMINI_MODEL = "gemini-flash-lite-latest"


@dataclass(frozen=True)
class ModelAccessStatus:
    provider: str
    configured_model: str
    api_key_present: bool
    live_reachable: bool
    available_models: list[str]
    detail: str


def check_model_access(probe_live: bool = False) -> ModelAccessStatus:
    """Verify configured discovery model provider and optional Gemini API reachability."""
    provider = os.getenv("MODEL_PROVIDER", "fixture").strip() or "fixture"
    model_id = os.getenv("MODEL_ID", "").strip()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()

    if provider == "fixture" and not probe_live:
        return ModelAccessStatus(
            provider="fixture",
            configured_model=model_id or "offline-fixture",
            api_key_present=bool(gemini_key),
            live_reachable=False,
            available_models=[],
            detail="Offline deterministic fixture rules active.",
        )

    if not gemini_key:
        return ModelAccessStatus(
            provider=provider,
            configured_model=model_id,
            api_key_present=False,
            live_reachable=False,
            available_models=[],
            detail="GEMINI_API_KEY is not set.",
        )

    if provider == "gemini" and model_id and not re.fullmatch(r"[\w.-]+", model_id):
        return ModelAccessStatus(
            provider=provider,
            configured_model=model_id,
            api_key_present=True,
            live_reachable=False,
            available_models=[],
            detail="Invalid MODEL_ID format.",
        )

    req = Request(
        "https://generativelanguage.googleapis.com/v1beta/models",
        headers={"x-goog-api-key": gemini_key},
    )
    try:
        with urlopen(req, timeout=15) as res:
            payload = json.load(res)
        models = [
            m["name"].removeprefix("models/")
            for m in payload.get("models", [])
            if "generateContent" in m.get("supportedGenerationMethods", [])
        ]
        target = model_id or DEFAULT_GEMINI_MODEL
        return ModelAccessStatus(
            provider=provider,
            configured_model=target,
            api_key_present=True,
            live_reachable=target in models or bool(models),
            available_models=models[:10],
            detail=f"Gemini API reachable ({len(models)} generateContent models listed).",
        )
    except (URLError, HTTPError, TimeoutError, ValueError) as exc:
        return ModelAccessStatus(
            provider=provider,
            configured_model=model_id,
            api_key_present=True,
            live_reachable=False,
            available_models=[],
            detail=f"Gemini connectivity check failed: {type(exc).__name__}",
        )


def validate_interpretation(raw: Interpretation, sources: list[str]) -> Interpretation:
    """Validate interpreted tasks and keep only grounded source indices and exact quotes."""
    clean_tasks = [
        Task(skill=t.skill.strip(), task=t.task.strip())
        for t in raw.tasks
        if t.skill.strip() and t.task.strip()
    ]
    valid_skills = {t.skill.casefold() for t in clean_tasks}
    clean_tags: list[Tag] = []
    for tag in raw.tags:
        if not 0 <= tag.source < len(sources):
            continue
        quote = tag.quote.strip()
        if not quote:
            continue
        source_text = sources[tag.source]
        if quote not in source_text and quote.casefold() not in source_text.casefold():
            continue
        skill_name = tag.skill.strip()
        if valid_skills and skill_name.casefold() not in valid_skills:
            continue
        if not verify_skill_entailment(skill_name, quote, context_text=source_text):
            continue
        clean_tags.append(Tag(source=tag.source, skill=skill_name, quote=quote))
    return Interpretation(
        tasks=clean_tasks,
        tags=clean_tags,
        question=(raw.question or "").strip(),
    )


def interpret_brief(idea: str, sources: list[str]) -> tuple[Interpretation, str]:
    """Run the configured provider behind the adapter and validate grounded output."""
    provider = os.getenv("MODEL_PROVIDER", "fixture").strip() or "fixture"
    prev_model = os.environ.get("MODEL_ID")
    try:
        if provider == "gemini" and not (prev_model or "").strip():
            os.environ["MODEL_ID"] = DEFAULT_GEMINI_MODEL
        raw = interpret(idea, sources)
    finally:
        if provider == "gemini" and not (prev_model or "").strip():
            if prev_model is None:
                os.environ.pop("MODEL_ID", None)
            else:
                os.environ["MODEL_ID"] = prev_model
    return validate_interpretation(raw, sources), provider
