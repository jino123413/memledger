from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from memledger.demo import seed_demo_dataset
from memledger.schemas import MemoryIngestRequest
from memledger.service import MemLedgerService


def fixed_now() -> datetime:
    return datetime(2026, 3, 10, 12, 0, tzinfo=timezone.utc)


def sqlite_url(tmp_path: Path) -> str:
    return f"sqlite:///{tmp_path / 'memledger.db'}"


def test_demo_seed_repairs_partial_state(tmp_path: Path) -> None:
    service = MemLedgerService(database_url=sqlite_url(tmp_path), now_provider=fixed_now)
    service.initialize()
    service.ingest(
        MemoryIngestRequest(
            kind="fact",
            content="Partial demo row.",
            importance=0.9,
            source="memledger-demo",
            event_type="fact.recorded",
            subject="partial.demo",
        )
    )

    seeded = seed_demo_dataset(service)

    assert seeded is True
    assert service.count_memories(source="memledger-demo") == 5
    assert service.count_policies() == 1

