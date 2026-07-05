import json
from pathlib import Path

from cwt_marketing import workflows
from cwt_marketing.config import Settings
from cwt_marketing.models import (
    AdAnalysis,
    AdRecord,
    AdScript,
    GrowthExperimentPlan,
    InfluencerRecord,
    OutreachDraft,
    StrategyBrief,
)
from cwt_marketing.storage import read_json


class FakeApifyService:
    def __init__(self, settings: Settings):
        self.settings = settings

    def search_meta_ads(self, keywords: list[str], max_results: int | None = None):
        assert keywords
        return [
            AdRecord(
                ad_id="ad-id",
                advertiser="Advertiser",
                body="Market analysis for stock traders",
                is_active=True,
                niche_terms=["market analysis"],
                success_score=50,
                score_evidence=["configured evidence"],
            )
        ]

    def discover_influencers(self, queries: list[str], max_results: int | None = None):
        assert queries
        return [
            InfluencerRecord(
                platform="youtube",
                handle="creator",
                profile_url="https://example.com/creator",
                followers=self.settings.project.marketing.influencer_min_followers,
                evidence=["public subscriber count"],
            )
        ]


class FakeLLMService:
    def __init__(self, settings: Settings):
        self.settings = settings

    def json_completion(self, *, system: str, prompt: str, schema):
        assert system
        assert prompt
        values = {
            AdAnalysis: {
                "ad_id": "ad-id",
                "advertiser": "Advertiser",
                "core_pain": "uncertainty",
                "desired_outcome": "clarity",
                "awareness_stage": "problem-aware",
                "hook": "hook",
                "promise": "decision support",
                "mechanism": "research",
                "proof": "observable copy",
                "offer": "learn more",
                "call_to_action": "review",
                "emotional_triggers": ["clarity"],
                "creative_concept": "structured research",
                "reusable_patterns": ["problem to mechanism"],
                "compliance_risks": ["performance implication"],
            },
            AdScript: {
                "concept_name": "Configured concept",
                "target_audience": "configured audience",
                "source_ad_patterns": ["pattern"],
                "product_evidence_used": ["product report"],
                "hook": "hook",
                "scenes": [{"timing": "0-5", "visual": "chart"}],
                "primary_text": "text",
                "headline": "headline",
                "call_to_action": "review",
                "disclaimer": self.settings.project.brand.risk_disclaimer,
                "variants": [{"hook": "variant"}],
                "compliance_check": [{"rule": "risk", "status": "pass"}],
            },
            StrategyBrief: {
                "executive_summary": "summary",
                "ideal_customer_profiles": [{"name": "segment"}],
                "positioning": "position",
                "value_propositions": ["value"],
                "competitor_landscape": [],
                "strategic_priorities": [{"priority": "one"}],
                "channel_plan": [{"channel": "content"}],
                "ninety_day_plan": [{"week": "one"}],
                "risks_and_mitigations": [{"risk": "claim"}],
                "success_metrics": [{"metric": "qualified visits"}],
                "assumptions_requiring_validation": ["assumption"],
            },
            OutreachDraft: {
                "platform": "youtube",
                "influencer_handle": "creator",
                "subject": "Opinion request",
                "message": "Would you share your honest opinion?",
                "personalization_evidence": ["public subscriber count"],
                "ask": "honest opinion",
                "follow_up_1": "follow up",
                "follow_up_2": "final follow up",
                "status": "draft_only",
            },
            GrowthExperimentPlan: {
                "insight": "test positioning",
                "experiments": [{"hypothesis": "test"}],
                "measurement_loop": ["measure"],
                "stop_conditions": ["guardrail breach"],
                "learning_capture": ["record verified result"],
            },
        }
        return schema.model_validate(values[schema])


def test_all_workflows_write_json_and_obsidian_reports(tmp_path, monkeypatch) -> None:
    project_root = Path(__file__).resolve().parents[1]
    config = json.loads((project_root / "config/project.json").read_text(encoding="utf-8"))
    config["paths"]["prompt_directory"] = str(project_root / "config/prompts")
    config_path = tmp_path / "project.json"
    config_path.write_text(json.dumps(config), encoding="utf-8")
    (tmp_path / "product.json").write_text('{"example": "evidence"}', encoding="utf-8")
    settings = Settings(
        _env_file=None,
        project_root=tmp_path,
        cwt_config_path=config_path,
        openai_api_key="test-key",
        apify_token="test-token",
    )
    monkeypatch.setattr(workflows, "ApifyService", FakeApifyService)
    monkeypatch.setattr(workflows, "LLMService", FakeLLMService)

    strategy = workflows.create_strategy(settings, run_id="integration")
    ads = workflows.scrape_ads(settings, run_id="integration")
    analysis = workflows.analyze_ads(settings, ads, run_id="integration")
    creative = workflows.create_ad_script(
        settings, analysis_file=analysis, run_id="integration"
    )
    influencers = workflows.find_influencers(settings, run_id="integration")
    outreach = workflows.draft_outreach(settings, influencers, run_id="integration")
    growth = workflows.create_growth_experiments(
        settings,
        strategy_file=strategy,
        ad_script_file=creative,
        run_id="integration",
    )

    for output in (strategy, ads, analysis, creative, influencers, outreach, growth):
        assert output.is_file()
        assert read_json(output)["run_id"] == "integration"
    assert len(list((tmp_path / config["paths"]["vault"] / "Reports").rglob("*.md"))) == 7
