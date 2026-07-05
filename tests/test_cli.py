from types import SimpleNamespace

from typer.testing import CliRunner

from cwt_marketing import cli
from cwt_marketing.config import Settings


def test_doctor_reports_configuration_without_secret_values(monkeypatch) -> None:
    settings = Settings(
        _env_file=None,
        openai_api_key="secret-openai",
        apify_token="secret-apify",
        telegram_bot_token="secret-telegram",
    )
    monkeypatch.setattr(cli, "get_settings", lambda: settings)

    result = CliRunner().invoke(cli.app, ["doctor"])

    assert result.exit_code == 0
    assert "configured" in result.stdout
    assert "secret-openai" not in result.stdout
    assert "secret-apify" not in result.stdout
    assert "secret-telegram" not in result.stdout


def test_telegram_check_authenticates_without_printing_token(monkeypatch) -> None:
    token = "telegram-secret"
    settings = Settings(
        _env_file=None,
        telegram_bot_token=token,
        telegram_allowed_users="1",
    )
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    monkeypatch.setattr(
        cli.httpx,
        "post",
        lambda *args, **kwargs: SimpleNamespace(
            status_code=200,
            json=lambda: {
                "ok": True,
                "result": {"id": 1, "username": "configured_bot"},
            },
        ),
    )

    result = CliRunner().invoke(cli.app, ["telegram-check"])

    assert result.exit_code == 0
    assert "authenticated" in result.stdout
    assert token not in result.stdout


def test_doctor_fails_when_required_live_credentials_are_missing(monkeypatch) -> None:
    monkeypatch.setattr(cli, "get_settings", lambda: Settings(_env_file=None))

    result = CliRunner().invoke(cli.app, ["doctor"])

    assert result.exit_code == 1
    assert "missing" in result.stdout


def test_telegram_check_handles_rejected_token_without_printing_it(monkeypatch) -> None:
    token = "rejected-secret"
    settings = Settings(_env_file=None, telegram_bot_token=token)
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    monkeypatch.setattr(
        cli.httpx,
        "post",
        lambda *args, **kwargs: SimpleNamespace(
            status_code=401,
            json=lambda: {"ok": False, "description": "Unauthorized"},
        ),
    )

    result = CliRunner().invoke(cli.app, ["telegram-check"])

    assert result.exit_code == 1
    assert "Unauthorized" in result.stdout
    assert token not in result.stdout
