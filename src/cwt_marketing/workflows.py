from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .apify_service import ApifyService
from .config import Settings
from .llm import LLMService
from .models import (
    AdAnalysis,
    AdScript,
    GrowthExperimentPlan,
    InfluencerRecord,
    OutreachDraft,
    StrategyBrief,
)
from .storage import read_json, slugify, timestamp_id, write_json, write_markdown


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def _brand_context(settings: Settings) -> str:
    return _json(settings.project.brand.model_dump(mode="json"))


def _system_prompt(settings: Settings, role: str) -> str:
    return f"{settings.prompt('guardrails')}\n\n{settings.role(role)}"


def _render(settings: Settings, prompt_name: str, **values: Any) -> str:
    return settings.prompt(prompt_name).format(**values)


def discover_product_files(settings: Settings) -> list[Path]:
    ignored = set(settings.project.paths.ignored_product_files)
    discovered: dict[Path, None] = {}
    for pattern in settings.project.paths.product_data_globs:
        for path in settings.project_root.glob(pattern):
            if path.is_file() and path.name not in ignored and not path.name.startswith("."):
                discovered[path.resolve()] = None
    return sorted(discovered)


def load_product_data(settings: Settings, files: list[Path] | None = None) -> list[dict[str, Any]]:
    selected = files if files is not None else discover_product_files(settings)
    return [read_json(path) for path in selected]


def _artifact_path(settings: Settings, run_id: str, name: str) -> Path:
    return settings.artifacts_dir / "runs" / run_id / name


def _vault_report(settings: Settings, category: str, title: str, payload: Any, run_id: str) -> Path:
    body = "```json\n" + json.dumps(payload, indent=2, ensure_ascii=False, default=str) + "\n```"
    return write_markdown(
        settings.vault_dir / "Reports" / category / f"{slugify(title)}-{run_id}.md",
        title,
        body,
        {
            "type": category.lower().replace(" ", "-"),
            "run_id": run_id,
            "created": datetime.now(UTC).isoformat(),
            "status": "complete",
            "tags": [settings.project.project_slug, category.lower().replace(" ", "-")],
        },
    )


def scrape_ads(
    settings: Settings,
    *,
    keywords: list[str] | None = None,
    max_results: int | None = None,
    run_id: str | None = None,
) -> Path:
    run_id = run_id or timestamp_id("ads")
    selected_keywords = keywords or settings.project.marketing.ad_keywords
    ads = ApifyService(settings).search_meta_ads(selected_keywords, max_results=max_results)
    payload = {
        "run_id": run_id,
        "lookback_days": settings.project.marketing.ad_lookback_days,
        "selection_method": settings.project.marketing.ad_selection_method,
        "keywords": selected_keywords,
        "count": len(ads),
        "ads": [ad.model_dump(mode="json") for ad in ads],
    }
    output = write_json(_artifact_path(settings, run_id, "selected_ads.json"), payload)
    _vault_report(settings, "Ads", "Selected Ads - Configured Lookback", payload, run_id)
    return output


def analyze_ads(settings: Settings, ads_file: Path, *, run_id: str | None = None) -> Path:
    run_id = run_id or timestamp_id("analysis")
    source = read_json(ads_file)
    ads = source.get("ads", source) if isinstance(source, dict) else source
    llm = LLMService(settings)
    analyses = []
    for ad in ads:
        result = llm.json_completion(
            system=_system_prompt(settings, "ad_analysis"),
            prompt=_render(settings, "ad_analysis", advertisement=_json(ad)),
            schema=AdAnalysis,
        )
        analyses.append(result.model_dump(mode="json"))
    payload = {
        "run_id": run_id,
        "source": str(ads_file),
        "count": len(analyses),
        "analyses": analyses,
    }
    output = write_json(_artifact_path(settings, run_id, "ad_concepts.json"), payload)
    _vault_report(settings, "Ads", "Ad Pain and Concept Analysis", payload, run_id)
    return output


def create_ad_script(
    settings: Settings,
    *,
    product_files: list[Path] | None = None,
    analysis_file: Path | None = None,
    run_id: str | None = None,
) -> Path:
    run_id = run_id or timestamp_id("creative")
    product_data = load_product_data(settings, product_files)
    analyses = read_json(analysis_file) if analysis_file else {"analyses": []}
    brand = settings.project.brand
    prompt = _render(
        settings,
        "ad_script",
        brand_name=brand.name,
        brand_context=_brand_context(settings),
        product_data=_json(product_data),
        analyses=_json(analyses),
        risk_disclaimer=brand.risk_disclaimer,
    )
    script = LLMService(settings).json_completion(
        system=_system_prompt(settings, "ad_script"),
        prompt=prompt,
        schema=AdScript,
    )
    payload = {"run_id": run_id, "script": script.model_dump(mode="json")}
    output = write_json(_artifact_path(settings, run_id, "ad_script.json"), payload)
    _vault_report(settings, "Ads", script.concept_name, payload, run_id)
    return output


def create_strategy(
    settings: Settings,
    *,
    competitor_research: dict[str, Any] | None = None,
    run_id: str | None = None,
) -> Path:
    run_id = run_id or timestamp_id("strategy")
    prompt = _render(
        settings,
        "strategy",
        brand_name=settings.project.brand.name,
        brand_context=_brand_context(settings),
        competitor_research=_json(competitor_research or {}),
    )
    strategy = LLMService(settings).json_completion(
        system=_system_prompt(settings, "strategy"),
        prompt=prompt,
        schema=StrategyBrief,
    )
    payload = {"run_id": run_id, "strategy": strategy.model_dump(mode="json")}
    output = write_json(_artifact_path(settings, run_id, "marketing_strategy.json"), payload)
    _vault_report(settings, "Strategy", "90-Day Marketing Strategy", payload, run_id)
    return output


def find_influencers(
    settings: Settings,
    *,
    queries: list[str] | None = None,
    max_results: int | None = None,
    run_id: str | None = None,
) -> Path:
    run_id = run_id or timestamp_id("influencers")
    selected_queries = queries or settings.project.marketing.influencer_queries
    records = ApifyService(settings).discover_influencers(
        selected_queries, max_results=max_results
    )
    payload = {
        "run_id": run_id,
        "minimum_followers": settings.project.marketing.influencer_min_followers,
        "queries": selected_queries,
        "count": len(records),
        "influencers": [record.model_dump(mode="json") for record in records],
    }
    output = write_json(_artifact_path(settings, run_id, "influencers.json"), payload)
    _vault_report(settings, "Influencers", "Qualified Trading Influencers", payload, run_id)
    return output


def draft_outreach(settings: Settings, influencer_file: Path, *, run_id: str | None = None) -> Path:
    run_id = run_id or timestamp_id("outreach")
    source = read_json(influencer_file)
    raw_records = source.get("influencers", source) if isinstance(source, dict) else source
    llm = LLMService(settings)
    drafts = []
    for raw in raw_records:
        influencer = InfluencerRecord.model_validate(raw)
        result = llm.json_completion(
            system=_system_prompt(settings, "outreach"),
            prompt=_render(
                settings,
                "outreach",
                brand_name=settings.project.brand.name,
                brand_context=_brand_context(settings),
                influencer=influencer.model_dump_json(),
            ),
            schema=OutreachDraft,
        )
        drafts.append(result.model_dump(mode="json"))
    payload = {
        "run_id": run_id,
        "send_policy": settings.project.marketing.outreach_send_policy,
        "count": len(drafts),
        "drafts": drafts,
    }
    output = write_json(_artifact_path(settings, run_id, "outreach_drafts.json"), payload)
    _vault_report(settings, "Influencers", "Personalized Outreach Drafts", payload, run_id)
    return output


def create_growth_experiments(
    settings: Settings,
    *,
    strategy_file: Path | None = None,
    ad_script_file: Path | None = None,
    run_id: str | None = None,
) -> Path:
    """Convert strategy and creative outputs into a measurable learning loop."""
    run_id = run_id or timestamp_id("growth")
    strategy = read_json(strategy_file) if strategy_file else {}
    ad_script = read_json(ad_script_file) if ad_script_file else {}
    prompt = _render(
        settings,
        "growth",
        brand_name=settings.project.brand.name,
        strategy=_json(strategy),
        creative=_json(ad_script),
    )
    plan = LLMService(settings).json_completion(
        system=_system_prompt(settings, "growth"),
        prompt=prompt,
        schema=GrowthExperimentPlan,
    )
    payload = {
        "run_id": run_id,
        "scope": "Growth Experiment and Learning Loop",
        "plan": plan.model_dump(mode="json"),
    }
    output = write_json(_artifact_path(settings, run_id, "growth_experiments.json"), payload)
    _vault_report(settings, "Experiments", "Growth Experiment Backlog", payload, run_id)
    return output
