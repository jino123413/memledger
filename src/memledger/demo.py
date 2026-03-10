from __future__ import annotations

from datetime import timedelta

from memledger.schemas import MemoryIngestRequest, RetentionPolicyCreate
from memledger.service import MemLedgerService


def seed_demo_dataset(service: MemLedgerService) -> bool:
    now = service.now_provider()
    source = "memledger-demo"
    seeded = False

    demo_rows = [
        MemoryIngestRequest(
            kind="fact",
            content="Alice prefers PostgreSQL for explainable memory recall.",
            importance=0.95,
            source=source,
            event_type="fact.recorded",
            subject="alice.preferences.database",
            created_at=now - timedelta(hours=2),
        ),
        MemoryIngestRequest(
            kind="episode",
            content="Alice approved a retention policy for stale summaries.",
            importance=0.8,
            source=source,
            event_type="episode.recorded",
            subject="retention.policy.approved",
            created_at=now - timedelta(days=1),
        ),
        MemoryIngestRequest(
            kind="summary",
            content="A stale summary from last month that should be archived by policy.",
            importance=0.4,
            source=source,
            event_type="summary.recorded",
            subject="retention.policy.stale",
            created_at=now - timedelta(days=30),
        ),
        MemoryIngestRequest(
            kind="summary",
            content="A draft retention idea from last quarter.",
            importance=0.3,
            source=source,
            event_type="summary.recorded",
            subject="retention.policy.archived",
            status="archived",
            created_at=now - timedelta(days=90),
        ),
    ]

    for row in demo_rows:
        if service.demo_memory_exists(row.subject, row.content):
            continue
        service.ingest(row)
        seeded = True

    if not service.policy_exists("archive-demo-summaries"):
        service.create_policy(
            RetentionPolicyCreate(
                name="archive-demo-summaries",
                max_age_days=7,
                target_status="archived",
                memory_kind="summary",
            )
        )
        seeded = True
    return seeded
