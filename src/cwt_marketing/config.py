from __future__ import annotations

import json
from functools import cached_property, lru_cache
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class BrandConfig(BaseModel):
    name: str = Field(min_length=1)
    website: str = Field(min_length=1)
    facts: list[str] = Field(min_length=1)
    risk_disclaimer: str = Field(min_length=1)


class LLMConfig(BaseModel):
    provider: str = Field(min_length=1)
    base_url: str = Field(min_length=1)
    model: str = Field(min_length=1)
    api_mode: Literal["chat_completions"] = "chat_completions"
    context_length: int = Field(ge=1)
    max_output_tokens: int = Field(ge=1)
    temperature: float = Field(ge=0, le=2)
    timeout_seconds: float = Field(gt=0)
    max_retries: int = Field(ge=1, le=10)


class ActorConfig(BaseModel):
    actor_id: str = Field(min_length=3)
    adapter: str = Field(min_length=1)
    options: dict[str, Any] = Field(default_factory=dict)

    @field_validator("actor_id")
    @classmethod
    def actor_id_has_owner(cls, value: str) -> str:
        if "/" not in value:
            raise ValueError("actor_id must use the owner/name format")
        return value


class ApifyConfig(BaseModel):
    meta_ads: ActorConfig
    youtube: ActorConfig
    instagram: ActorConfig
    tiktok: ActorConfig
    x: ActorConfig
    website: ActorConfig
    run_timeout_seconds: int = Field(ge=30, le=3600)
    poll_interval_seconds: float = Field(gt=0, le=60)


class AdScoringConfig(BaseModel):
    active_points: float = Field(ge=0)
    niche_term_points: float = Field(ge=0)
    niche_points_cap: float = Field(ge=0)
    longevity_points_cap: float = Field(ge=0)
    longevity_days_cap: int = Field(ge=1)
    impressions_multiplier: float = Field(ge=0)
    impressions_points_cap: float = Field(ge=0)
    spend_multiplier: float = Field(ge=0)
    spend_points_cap: float = Field(ge=0)
    variant_points: float = Field(ge=0)
    variant_points_cap: float = Field(ge=0)
    completeness_points: float = Field(ge=0)
    total_points_cap: float = Field(gt=0)


class InfluencerScoringConfig(BaseModel):
    audience_multiplier: float = Field(ge=0)
    audience_points_cap: float = Field(ge=0)
    relevance_points: float = Field(ge=0)
    relevance_match_target: int = Field(ge=1)
    contactability_points: float = Field(ge=0)
    verification_points: float = Field(ge=0)


class MarketingConfig(BaseModel):
    ad_keywords: list[str] = Field(min_length=1)
    influencer_queries: list[str] = Field(min_length=1)
    trading_niche_terms: list[str] = Field(min_length=1)
    influencer_min_followers: int = Field(ge=1)
    ad_lookback_days: int = Field(ge=1, le=365)
    max_results_per_query: int = Field(ge=1, le=500)
    default_country: str = Field(min_length=2, max_length=2)
    ad_selection_method: str = Field(min_length=1)
    outreach_send_policy: str = Field(min_length=1)
    ad_scoring: AdScoringConfig
    influencer_scoring: InfluencerScoringConfig


class PathsConfig(BaseModel):
    artifacts: str = Field(min_length=1)
    vault: str = Field(min_length=1)
    product_data_globs: list[str] = Field(min_length=1)
    ignored_product_files: list[str] = Field(default_factory=list)
    prompt_directory: str = Field(min_length=1)
    python_executables: dict[str, str]


class PromptConfig(BaseModel):
    files: dict[str, str]
    roles: dict[str, str]


class HermesProfileConfig(BaseModel):
    name: str = Field(min_length=1)
    description: str = Field(min_length=1)
    soul_file: str = Field(min_length=1)
    messaging_enabled: bool
    enabled_plugins: list[str] = Field(default_factory=list)


class HermesConfig(BaseModel):
    provider: str = Field(min_length=1)
    messaging_extra: str = Field(min_length=1)
    profiles: list[HermesProfileConfig] = Field(min_length=1)
    env_passthrough: list[str] = Field(min_length=1)
    messaging_env_variables: list[str] = Field(min_length=1)
    skills_directory: str = Field(min_length=1)
    kanban_file: str = Field(min_length=1)


class ProjectConfig(BaseModel):
    project_name: str = Field(min_length=1)
    project_slug: str = Field(min_length=1)
    brand: BrandConfig
    llm: LLMConfig
    apify: ApifyConfig
    marketing: MarketingConfig
    paths: PathsConfig
    prompts: PromptConfig
    hermes: HermesConfig


class Settings(BaseSettings):
    """Secrets and deployment overrides loaded from the environment."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    openai_api_key: SecretStr | None = None
    openai_base_url: str | None = None
    openai_model: str | None = None
    apify_token: SecretStr | None = None
    telegram_bot_token: SecretStr | None = None
    telegram_allowed_users: str = ""
    cwt_config_path: Path | None = None
    project_root: Path = PROJECT_ROOT

    @cached_property
    def config_path(self) -> Path:
        path = self.cwt_config_path or Path("config/project.json")
        return path if path.is_absolute() else self.project_root / path

    @cached_property
    def project(self) -> ProjectConfig:
        try:
            payload = json.loads(self.config_path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise RuntimeError(f"Project configuration not found: {self.config_path}") from exc
        except json.JSONDecodeError as exc:
            raise RuntimeError(
                f"Invalid project configuration JSON: {self.config_path}: {exc}"
            ) from exc
        return ProjectConfig.model_validate(payload)

    @property
    def llm_base_url(self) -> str:
        return self.openai_base_url or self.project.llm.base_url

    @property
    def llm_model(self) -> str:
        return self.openai_model or self.project.llm.model

    @property
    def artifacts_dir(self) -> Path:
        return self.project_root / self.project.paths.artifacts

    @property
    def vault_dir(self) -> Path:
        return self.project_root / self.project.paths.vault

    @property
    def prompt_dir(self) -> Path:
        return self.project_root / self.project.paths.prompt_directory

    def prompt(self, name: str) -> str:
        try:
            filename = self.project.prompts.files[name]
        except KeyError as exc:
            raise RuntimeError(f"Prompt is not configured: {name}") from exc
        path = self.prompt_dir / filename
        try:
            return path.read_text(encoding="utf-8").strip()
        except FileNotFoundError as exc:
            raise RuntimeError(f"Prompt file not found: {path}") from exc

    def role(self, name: str) -> str:
        try:
            return self.project.prompts.roles[name]
        except KeyError as exc:
            raise RuntimeError(f"LLM role is not configured: {name}") from exc

    def require_openai_key(self) -> str:
        if not self.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY is required for this command")
        return self.openai_api_key.get_secret_value()

    def require_apify_token(self) -> str:
        if not self.apify_token:
            raise RuntimeError("APIFY_TOKEN is required for live scraping")
        return self.apify_token.get_secret_value()

    def require_telegram_token(self) -> str:
        if not self.telegram_bot_token:
            raise RuntimeError("TELEGRAM_BOT_TOKEN is required for Telegram")
        return self.telegram_bot_token.get_secret_value()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
