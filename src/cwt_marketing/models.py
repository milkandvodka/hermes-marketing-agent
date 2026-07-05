from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

Platform = Literal["youtube", "instagram", "tiktok", "x"]


class AdRecord(BaseModel):
    ad_id: str
    advertiser: str = "Unknown"
    body: str = ""
    headline: str = ""
    cta: str = ""
    landing_url: str = ""
    creative_urls: list[str] = Field(default_factory=list)
    platforms: list[str] = Field(default_factory=list)
    started_at: datetime | None = None
    ended_at: datetime | None = None
    is_active: bool = False
    impressions: float | None = None
    spend: float | None = None
    reach: float | None = None
    variant_count: int = 1
    source_url: str = ""
    niche_terms: list[str] = Field(default_factory=list)
    raw: dict[str, Any] = Field(default_factory=dict, exclude=True)
    success_score: float = 0
    score_evidence: list[str] = Field(default_factory=list)


class AdAnalysis(BaseModel):
    ad_id: str
    advertiser: str
    core_pain: str
    desired_outcome: str
    awareness_stage: str
    hook: str
    promise: str
    mechanism: str
    proof: str
    offer: str
    call_to_action: str
    emotional_triggers: list[str]
    creative_concept: str
    reusable_patterns: list[str]
    compliance_risks: list[str]


class InfluencerRecord(BaseModel):
    platform: Platform
    handle: str
    display_name: str = ""
    profile_url: str
    followers: int
    bio: str = ""
    location: str = ""
    website: str = ""
    email: str = ""
    verified: bool = False
    recent_posts: int | None = None
    average_views: float | None = None
    engagement_rate: float | None = None
    niche_relevance: float = 0
    outreach_score: float = 0
    evidence: list[str] = Field(default_factory=list)
    raw: dict[str, Any] = Field(default_factory=dict, exclude=True)


class OutreachDraft(BaseModel):
    platform: Platform
    influencer_handle: str
    subject: str
    message: str
    personalization_evidence: list[str]
    ask: str
    follow_up_1: str
    follow_up_2: str
    status: Literal["draft_only"] = "draft_only"


class StrategyBrief(BaseModel):
    executive_summary: str
    ideal_customer_profiles: list[dict[str, Any]]
    positioning: str
    value_propositions: list[str]
    competitor_landscape: list[dict[str, Any]]
    strategic_priorities: list[dict[str, Any]]
    channel_plan: list[dict[str, Any]]
    ninety_day_plan: list[dict[str, Any]]
    risks_and_mitigations: list[dict[str, Any]]
    success_metrics: list[dict[str, Any]]
    assumptions_requiring_validation: list[str]


class AdScript(BaseModel):
    concept_name: str
    target_audience: str
    source_ad_patterns: list[str]
    product_evidence_used: list[str]
    hook: str
    scenes: list[dict[str, Any]]
    primary_text: str
    headline: str
    call_to_action: str
    disclaimer: str
    variants: list[dict[str, Any]]
    compliance_check: list[dict[str, Any]]


class GrowthExperimentPlan(BaseModel):
    insight: str
    experiments: list[dict[str, Any]]
    measurement_loop: list[str]
    stop_conditions: list[str]
    learning_capture: list[str]


class RunManifest(BaseModel):
    run_id: str
    started_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    completed_at: datetime | None = None
    status: Literal["running", "completed", "failed"] = "running"
    outputs: dict[str, str] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)
