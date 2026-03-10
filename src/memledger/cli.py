from __future__ import annotations

from datetime import datetime
from typing import Annotated

import typer

from memledger.adapters.postgres import detect_database_capabilities
from memledger.demo import seed_demo_dataset
from memledger.schemas import MemoryIngestRequest
from memledger.service import MemLedgerService

app = typer.Typer(help="MemLedger CLI")
demo_app = typer.Typer(help="Seed and inspect demo data.")
policy_app = typer.Typer(help="Run lifecycle policies.")
app.add_typer(demo_app, name="demo")
app.add_typer(policy_app, name="policy")


def service_from_ctx(ctx: typer.Context) -> MemLedgerService:
    database_url = ctx.obj["database_url"]
    return MemLedgerService(database_url=database_url)


@app.callback()
def main(
    ctx: typer.Context,
    database_url: Annotated[
        str,
        typer.Option(
            "--database-url",
            envvar="MEMLEDGER_DATABASE_URL",
            help="SQLAlchemy database URL.",
        ),
    ] = "sqlite:///memledger.db",
) -> None:
    ctx.obj = {"database_url": database_url}


@app.command()
def init(ctx: typer.Context) -> None:
    service = service_from_ctx(ctx)
    service.initialize()
    capabilities = detect_database_capabilities(ctx.obj["database_url"])
    typer.echo(
        f"Schema ready backend={capabilities.backend} pgvector={capabilities.pgvector_status}"
    )


@demo_app.command("seed")
def demo_seed(ctx: typer.Context) -> None:
    service = service_from_ctx(ctx)
    service.initialize()
    seeded = seed_demo_dataset(service)
    if seeded:
        typer.echo("Seeded demo dataset")
        return
    typer.echo("Demo dataset already present")


@app.command()
def ingest(
    ctx: typer.Context,
    kind: Annotated[str, typer.Option("--kind")],
    content: Annotated[str, typer.Option("--content")],
    importance: Annotated[float, typer.Option("--importance")],
    source: Annotated[str, typer.Option("--source")],
    event_type: Annotated[str, typer.Option("--event-type")],
    subject: Annotated[str, typer.Option("--subject")],
    status: Annotated[str, typer.Option("--status")] = "active",
    valid_to: Annotated[str | None, typer.Option("--valid-to")] = None,
) -> None:
    service = service_from_ctx(ctx)
    service.initialize()
    parsed_valid_to = datetime.fromisoformat(valid_to) if valid_to else None
    result = service.ingest(
        MemoryIngestRequest(
            kind=kind,
            content=content,
            importance=importance,
            source=source,
            event_type=event_type,
            subject=subject,
            status=status,
            valid_to=parsed_valid_to,
        )
    )
    typer.echo(f"memory_id={result.memory_id}")
    typer.echo(f"event_id={result.event_id}")


@app.command()
def recall(ctx: typer.Context, query: str) -> None:
    service = service_from_ctx(ctx)
    service.initialize()
    result = service.recall(query)
    typer.echo(f"recall_run_id={result.recall_run_id}")
    for item in result.selected:
        typer.echo(f"selected={item.memory_id} score={item.total_score:.4f}")
    for item in result.rejected:
        typer.echo(f"rejected={item.memory_id} reason={item.reason}")


@app.command()
def explain(ctx: typer.Context, recall_run_id: str) -> None:
    service = service_from_ctx(ctx)
    service.initialize()
    try:
        typer.echo(service.explain(recall_run_id))
    except KeyError:
        typer.echo(f"Unknown recall run: {recall_run_id}")
        raise typer.Exit(code=1)


@policy_app.command("run")
def policy_run(ctx: typer.Context) -> None:
    service = service_from_ctx(ctx)
    service.initialize()
    result = service.run_policies()
    joined = ",".join(result.updated_memory_ids)
    typer.echo(f"updated_memory_ids={joined}")
