import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from cwt_marketing.config import ProjectConfig, Settings
from cwt_marketing.workflows import discover_product_files


def test_project_configuration_and_prompts_are_valid() -> None:
    settings = Settings()

    assert settings.project.project_name
    assert settings.prompt("guardrails")
    assert settings.role("strategy")
    assert len(discover_product_files(settings)) == 2


def test_actor_ids_thresholds_and_model_are_not_embedded_in_python_or_skills() -> None:
    settings = Settings()
    configured_values = {
        actor.actor_id
        for actor in (
            settings.project.apify.meta_ads,
            settings.project.apify.youtube,
            settings.project.apify.instagram,
            settings.project.apify.tiktok,
            settings.project.apify.x,
            settings.project.apify.website,
        )
    }
    configured_values.add(str(settings.project.marketing.influencer_min_followers))
    configured_values.add(settings.project.llm.model)

    files = [
        *settings.project_root.glob("src/**/*.py"),
        *settings.project_root.glob("hermes/**/*.md"),
        *settings.project_root.glob("scripts/*"),
    ]
    combined = "\n".join(
        path.read_text(encoding="utf-8", errors="replace")
        for path in files
        if path.is_file()
    )

    for value in configured_values:
        assert value not in combined


def test_environment_can_override_deployment_model_without_changing_project_config() -> None:
    settings = Settings(_env_file=None, openai_model="deployment-model")

    assert settings.llm_model == "deployment-model"
    assert settings.project.llm.model != settings.llm_model


def test_invalid_actor_id_is_rejected() -> None:
    payload = json.loads(Path("config/project.json").read_text(encoding="utf-8"))
    payload["apify"]["meta_ads"]["actor_id"] = "missing-owner"

    with pytest.raises(ValidationError):
        ProjectConfig.model_validate(payload)


def test_missing_project_configuration_has_an_actionable_error(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        project_root=tmp_path,
        cwt_config_path=Path("config/missing.json"),
    )

    with pytest.raises(RuntimeError, match="Project configuration not found"):
        _ = settings.project
