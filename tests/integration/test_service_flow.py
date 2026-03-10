from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import text

from memledger.schemas import MemoryIngestRequest, RetentionPolicyCreate
from memledger.service import MemLedgerService


def fixed_now() -> datetime:
    return datetime(2026, 3, 10, 12, 0, tzinfo=timezone.utc)


def sqlite_url(tmp_path: Path) -> str:
    return f"sqlite:///{tmp_path / 'memledger.db'}"


def test_ingest_creates_event_and_memory_record(tmp_path: Path) -> None:
    service = MemLedgerService(database_url=sqlite_url(tmp_path), now_provider=fixed_now)
    service.initialize()

    result = service.ingest(
        MemoryIngestRequest(
            kind="fact",
            content="Alice prefers PostgreSQL for explainable memory recall.",
            importance=0.9,
            source="demo",
            event_type="fact.recorded",
            subject="alice.preferences.database",
        )
    )

    assert result.memory_id
    assert result.event_id

    snapshot = service.inspect_memory(result.memory_id)
    assert snapshot.content == "Alice prefers PostgreSQL for explainable memory recall."
    assert snapshot.source_event_id == result.event_id
    assert snapshot.status == "active"


def test_recall_persists_selected_and_rejected_items(tmp_path: Path) -> None:
    service = MemLedgerService(database_url=sqlite_url(tmp_path), now_provider=fixed_now)
    service.initialize()

    active = service.ingest(
        MemoryIngestRequest(
            kind="fact",
            content="The team uses PostgreSQL for agent memory.",
            importance=0.85,
            source="demo",
            event_type="fact.recorded",
            subject="stack.database",
        )
    )
    service.ingest(
        MemoryIngestRequest(
            kind="fact",
            content="The team used SQLite during an early prototype.",
            importance=0.5,
            source="demo",
            event_type="fact.recorded",
            subject="stack.database",
            valid_to=fixed_now() - timedelta(days=1),
        )
    )

    recall = service.recall("What database does the team use for agent memory?")

    assert recall.recall_run_id
    assert recall.selected[0].memory_id == active.memory_id
    assert recall.selected[0].total_score > 0
    assert {item.memory_id for item in recall.rejected} == {recall.rejected[0].memory_id}
    stored_items = service.inspect_recall_run(recall.recall_run_id)
    assert len(stored_items.selected) == 1
    assert len(stored_items.rejected) == 1


def test_explain_includes_lineage_and_filtered_items(tmp_path: Path) -> None:
    service = MemLedgerService(database_url=sqlite_url(tmp_path), now_provider=fixed_now)
    service.initialize()

    kept = service.ingest(
        MemoryIngestRequest(
            kind="episode",
            content="Alice approved a retention policy for stale summaries.",
            importance=0.8,
            source="meeting-notes",
            event_type="episode.recorded",
            subject="retention.policy",
        )
    )
    filtered = service.ingest(
        MemoryIngestRequest(
            kind="summary",
            content="A draft retention idea from last quarter.",
            importance=0.4,
            source="archive",
            event_type="summary.recorded",
            subject="retention.policy",
            status="archived",
        )
    )

    recall = service.recall("Why was the retention policy memory selected?")
    explanation = service.explain(recall.recall_run_id)

    assert kept.memory_id in explanation
    assert filtered.memory_id in explanation
    assert kept.event_id in explanation
    assert "Selected memories" in explanation
    assert "Filtered memories" in explanation


def test_policy_run_archives_memories_older_than_policy_window(tmp_path: Path) -> None:
    service = MemLedgerService(database_url=sqlite_url(tmp_path), now_provider=fixed_now)
    service.initialize()
    service.create_policy(
        RetentionPolicyCreate(
            name="archive-old-facts",
            max_age_days=7,
            target_status="archived",
            memory_kind="fact",
        )
    )
    old_memory = service.ingest(
        MemoryIngestRequest(
            kind="fact",
            content="Outdated database preference.",
            importance=0.6,
            source="demo",
            event_type="fact.recorded",
            subject="stack.database",
            created_at=fixed_now() - timedelta(days=20),
        )
    )

    result = service.run_policies()

    assert result.updated_memory_ids == [old_memory.memory_id]
    snapshot = service.inspect_memory(old_memory.memory_id)
    assert snapshot.status == "archived"


def test_initialize_applies_alembic_revision(tmp_path: Path) -> None:
    service = MemLedgerService(database_url=sqlite_url(tmp_path), now_provider=fixed_now)

    service.initialize()

    with service.engine.connect() as connection:
        revision = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()

    assert revision == "20260310_0001"


def test_reset_all_data_clears_existing_rows(tmp_path: Path) -> None:
    service = MemLedgerService(database_url=sqlite_url(tmp_path), now_provider=fixed_now)
    service.initialize()
    service.ingest(
        MemoryIngestRequest(
            kind="fact",
            content="First run memory.",
            importance=0.9,
            source="benchmark",
            event_type="fact.recorded",
            subject="reset.test",
        )
    )

    service.reset_all_data()

    assert service.count_memories() == 0
