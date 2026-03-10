from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from memledger.cli import app

runner = CliRunner()


def sqlite_url(tmp_path: Path) -> str:
    return f"sqlite:///{tmp_path / 'memledger.db'}"


def test_init_and_seed_are_successful_and_seed_is_idempotent(tmp_path: Path) -> None:
    database_url = sqlite_url(tmp_path)

    init_result = runner.invoke(app, ["--database-url", database_url, "init"])
    seed_result = runner.invoke(app, ["--database-url", database_url, "demo", "seed"])
    repeat_seed_result = runner.invoke(app, ["--database-url", database_url, "demo", "seed"])

    assert init_result.exit_code == 0
    assert "Schema ready" in init_result.stdout
    assert seed_result.exit_code == 0
    assert "Seeded demo dataset" in seed_result.stdout
    assert repeat_seed_result.exit_code == 0
    assert "already present" in repeat_seed_result.stdout


def test_ingest_recall_and_explain_commands_work_together(tmp_path: Path) -> None:
    database_url = sqlite_url(tmp_path)

    runner.invoke(app, ["--database-url", database_url, "init"])
    ingest_result = runner.invoke(
        app,
        [
            "--database-url",
            database_url,
            "ingest",
            "--kind",
            "fact",
            "--content",
            "Alice prefers PostgreSQL for explainable memory recall.",
            "--importance",
            "0.9",
            "--source",
            "cli",
            "--event-type",
            "fact.recorded",
            "--subject",
            "alice.preferences.database",
        ],
    )
    recall_result = runner.invoke(
        app,
        [
            "--database-url",
            database_url,
            "recall",
            "What database does Alice prefer for memory recall?",
        ],
    )

    assert ingest_result.exit_code == 0
    assert "memory_id=" in ingest_result.stdout
    assert recall_result.exit_code == 0
    assert "recall_run_id=" in recall_result.stdout

    recall_run_id = recall_result.stdout.split("recall_run_id=")[1].splitlines()[0].strip()
    explain_result = runner.invoke(
        app,
        ["--database-url", database_url, "explain", recall_run_id],
    )

    assert explain_result.exit_code == 0
    assert "Selected memories" in explain_result.stdout
    assert "PostgreSQL" in explain_result.stdout


def test_policy_run_reports_updated_ids(tmp_path: Path) -> None:
    database_url = sqlite_url(tmp_path)

    runner.invoke(app, ["--database-url", database_url, "init"])
    runner.invoke(app, ["--database-url", database_url, "demo", "seed"])

    policy_result = runner.invoke(app, ["--database-url", database_url, "policy", "run"])

    assert policy_result.exit_code == 0
    assert "updated_memory_ids=" in policy_result.stdout


def test_explain_returns_friendly_error_for_missing_recall_run(tmp_path: Path) -> None:
    database_url = sqlite_url(tmp_path)

    runner.invoke(app, ["--database-url", database_url, "init"])
    explain_result = runner.invoke(
        app,
        ["--database-url", database_url, "explain", "recall_missing"],
    )

    assert explain_result.exit_code == 1
    assert "Unknown recall run" in explain_result.stdout
