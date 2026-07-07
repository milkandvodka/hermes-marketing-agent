"""Apply project configuration to one Hermes profile."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml


def main() -> None:
    if len(sys.argv) != 4:
        raise SystemExit("usage: configure_hermes_yaml.py CONFIG PROJECT PROJECT_CONFIG")

    config_path = Path(sys.argv[1])
    project_root = Path(sys.argv[2]).resolve()
    project_config_path = Path(sys.argv[3]).resolve()
    project = json.loads(project_config_path.read_text(encoding="utf-8"))
    llm = project["llm"]
    hermes = project["hermes"]
    skills_dir = (project_root / hermes["skills_directory"]).resolve()
    profile_name = config_path.parent.name
    profile_config = next(
        (item for item in hermes["profiles"] if item["name"] == profile_name),
        {},
    )

    config = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    config["model"] = {
        **config.get("model", {}),
        "provider": hermes["provider"],
        "default": llm["model"],
        "base_url": llm["base_url"],
        "api_mode": llm["api_mode"],
        "context_length": llm["context_length"],
        "max_tokens": llm["max_output_tokens"],
    }
    config["terminal"] = {
        **config.get("terminal", {}),
        "backend": "local",
        "cwd": str(project_root),
        "env_passthrough": hermes["env_passthrough"],
    }
    config["skills"] = {
        **config.get("skills", {}),
        "external_dirs": [str(skills_dir)],
    }
    profile_toolsets = profile_config.get("toolsets")
    if profile_toolsets is not None:
        config["toolsets"] = list(profile_toolsets)
    config_path.write_text(
        yaml.safe_dump(config, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
