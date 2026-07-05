from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

import httpx
import typer
from rich.console import Console
from rich.table import Table

from .config import get_settings
from .models import RunManifest
from .storage import timestamp_id, write_json
from .workflows import (
    analyze_ads,
    create_ad_script,
    create_growth_experiments,
    create_strategy,
    discover_product_files,
    draft_outreach,
    find_influencers,
    scrape_ads,
)

app = typer.Typer(
    name="cwt-marketing",
    help="Deterministic tool layer for the configured Hermes marketing team.",
    no_args_is_help=True,
)
console = Console()


def _csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def _print_path(path: Path) -> None:
    console.print(f"[green]Created[/green] {path}")


@app.command()
def doctor() -> None:
    """Check configuration without displaying secret values."""
    settings = get_settings()
    table = Table(title=f"{settings.project.project_name} - Doctor")
    table.add_column("Check")
    table.add_column("Status")
    table.add_row("OPENAI_API_KEY", "configured" if settings.openai_api_key else "missing")
    table.add_row("APIFY_TOKEN", "configured" if settings.apify_token else "missing")
    table.add_row("TELEGRAM_BOT_TOKEN", "configured" if settings.telegram_bot_token else "missing")
    table.add_row("LLM provider", settings.project.llm.provider)
    table.add_row("LLM model", settings.llm_model)
    table.add_row("Meta Ads actor", settings.project.apify.meta_ads.actor_id)
    table.add_row("Project config", str(settings.config_path))
    table.add_row("Product JSON", str(len(discover_product_files(settings))))
    table.add_row("Obsidian vault", str(settings.vault_dir))
    console.print(table)
    if not settings.openai_api_key or not settings.apify_token:
        raise typer.Exit(code=1)


@app.command("telegram-check")
def telegram_check() -> None:
    """Authenticate the configured Telegram bot without exposing its token."""
    settings = get_settings()
    token = settings.require_telegram_token()
    try:
        response = httpx.post(
            f"https://api.telegram.org/bot{token}/getMe",
            timeout=settings.project.llm.timeout_seconds,
        )
        payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        console.print(f"[red]Telegram authentication failed:[/red] {type(exc).__name__}")
        raise typer.Exit(code=1) from None
    if response.status_code != 200 or not payload.get("ok"):
        description = str(payload.get("description", "Telegram rejected the bot token"))
        console.print(f"[red]Telegram authentication failed:[/red] {description}")
        raise typer.Exit(code=1)
    result = payload.get("result", {})
    console.print(
        f"[green]Telegram bot authenticated[/green] "
        f"(id={result.get('id')}, username=@{result.get('username', 'unknown')})"
    )
    if not settings.telegram_allowed_users:
        console.print(
            "[yellow]TELEGRAM_ALLOWED_USERS is empty; complete pairing before "
            "production use.[/yellow]"
        )


@app.command("scrape-ads")
def scrape_ads_command(
    keywords: Annotated[
        str | None,
        typer.Option(help="Comma-separated Meta Ad Library search terms."),
    ] = None,
    max_results: Annotated[
        int | None,
        typer.Option(min=1, max=500, help="Maximum ads per keyword."),
    ] = None,
) -> None:
    _print_path(
        scrape_ads(
            get_settings(),
            keywords=_csv(keywords) if keywords else None,
            max_results=max_results,
        )
    )


@app.command("analyze-ads")
def analyze_ads_command(
    ads_file: Annotated[Path, typer.Argument(exists=True, dir_okay=False)],
) -> None:
    _print_path(analyze_ads(get_settings(), ads_file))


@app.command("create-ad")
def create_ad_command(
    analysis_file: Annotated[
        Path | None,
        typer.Option(exists=True, dir_okay=False, help="Optional ad-concept analysis JSON."),
    ] = None,
    product_file: Annotated[
        list[Path] | None,
        typer.Option(exists=True, dir_okay=False, help="Repeat for specific product JSON files."),
    ] = None,
) -> None:
    _print_path(
        create_ad_script(
            get_settings(),
            product_files=product_file,
            analysis_file=analysis_file,
        )
    )


@app.command("strategy")
def strategy_command(
    competitor_file: Annotated[
        Path | None,
        typer.Option(
            exists=True, dir_okay=False, help="Optional verified competitor research JSON."
        ),
    ] = None,
) -> None:
    research = json.loads(competitor_file.read_text(encoding="utf-8")) if competitor_file else None
    _print_path(create_strategy(get_settings(), competitor_research=research))


@app.command("find-influencers")
def find_influencers_command(
    queries: Annotated[
        str | None,
        typer.Option(help="Comma-separated influencer discovery queries."),
    ] = None,
    max_results: Annotated[
        int | None,
        typer.Option(min=1, max=250, help="Maximum results per query and platform."),
    ] = None,
) -> None:
    _print_path(
        find_influencers(
            get_settings(),
            queries=_csv(queries) if queries else None,
            max_results=max_results,
        )
    )


@app.command("draft-outreach")
def draft_outreach_command(
    influencer_file: Annotated[Path, typer.Argument(exists=True, dir_okay=False)],
) -> None:
    _print_path(draft_outreach(get_settings(), influencer_file))


@app.command("growth-loop")
def growth_loop_command(
    strategy_file: Annotated[Path | None, typer.Option(exists=True, dir_okay=False)] = None,
    ad_script_file: Annotated[Path | None, typer.Option(exists=True, dir_okay=False)] = None,
) -> None:
    _print_path(
        create_growth_experiments(
            get_settings(),
            strategy_file=strategy_file,
            ad_script_file=ad_script_file,
        )
    )


@app.command("run-all")
def run_all() -> None:
    """Run the complete live pipeline. Requires OpenAI and Apify credentials."""
    settings = get_settings()
    run_id = timestamp_id("full")
    manifest_path = settings.artifacts_dir / "runs" / run_id / "manifest.json"
    manifest = RunManifest(run_id=run_id)
    write_json(manifest_path, manifest.model_dump(mode="json"))
    console.print(f"[bold]Run[/bold] {run_id}")
    try:
        strategy = create_strategy(settings, run_id=run_id)
        manifest.outputs["strategy"] = str(strategy)
        _print_path(strategy)
        ads = scrape_ads(settings, run_id=run_id)
        manifest.outputs["ads"] = str(ads)
        _print_path(ads)
        analysis = analyze_ads(settings, ads, run_id=run_id)
        manifest.outputs["analysis"] = str(analysis)
        _print_path(analysis)
        creative = create_ad_script(settings, analysis_file=analysis, run_id=run_id)
        manifest.outputs["creative"] = str(creative)
        _print_path(creative)
        influencers = find_influencers(settings, run_id=run_id)
        manifest.outputs["influencers"] = str(influencers)
        _print_path(influencers)
        outreach = draft_outreach(settings, influencers, run_id=run_id)
        manifest.outputs["outreach"] = str(outreach)
        _print_path(outreach)
        growth = create_growth_experiments(
            settings,
            strategy_file=strategy,
            ad_script_file=creative,
            run_id=run_id,
        )
        manifest.outputs["growth"] = str(growth)
        manifest.status = "completed"
        manifest.completed_at = datetime.now(UTC)
        _print_path(growth)
    except Exception as exc:
        manifest.status = "failed"
        manifest.completed_at = datetime.now(UTC)
        manifest.errors.append(f"{type(exc).__name__}: {exc}")
        raise
    finally:
        write_json(manifest_path, manifest.model_dump(mode="json"))


if __name__ == "__main__":
    app()
