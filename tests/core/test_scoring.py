from __future__ import annotations

from datetime import datetime, timedelta, timezone

from memledger.core.models import MemoryCandidate
from memledger.core.scoring import RecallScorer


def utc_now() -> datetime:
    return datetime(2026, 3, 10, 12, 0, tzinfo=timezone.utc)


def test_scores_more_relevant_recent_memory_higher() -> None:
    scorer = RecallScorer(now=utc_now())

    candidates = [
        MemoryCandidate(
            memory_id="recent-fact",
            kind="fact",
            content="Alice prefers PostgreSQL for long-term agent memory storage.",
            importance=0.9,
            created_at=utc_now() - timedelta(hours=1),
        ),
        MemoryCandidate(
            memory_id="older-summary",
            kind="summary",
            content="Alice discussed Docker networking last week.",
            importance=0.7,
            created_at=utc_now() - timedelta(days=5),
        ),
    ]

    result = scorer.score("What database does Alice prefer for agent memory?", candidates)

    assert result.selected[0].memory_id == "recent-fact"
    assert result.selected[0].total_score > result.selected[1].total_score
    assert result.selected[0].breakdown.relevance > result.selected[1].breakdown.relevance


def test_rejects_expired_and_archived_memories() -> None:
    scorer = RecallScorer(now=utc_now())

    candidates = [
        MemoryCandidate(
            memory_id="expired",
            kind="fact",
            content="Old preference that is no longer valid.",
            importance=0.8,
            created_at=utc_now() - timedelta(days=20),
            valid_to=utc_now() - timedelta(days=1),
        ),
        MemoryCandidate(
            memory_id="archived",
            kind="summary",
            content="Archived operational note.",
            importance=0.6,
            created_at=utc_now() - timedelta(days=2),
            status="archived",
        ),
    ]

    result = scorer.score("show active knowledge", candidates)

    assert result.selected == []
    assert {item.memory_id for item in result.rejected} == {"expired", "archived"}
    assert {item.reason for item in result.rejected} == {"expired", "status=archived"}


def test_contradiction_penalty_pushes_conflicting_memory_down() -> None:
    scorer = RecallScorer(now=utc_now())

    candidates = [
        MemoryCandidate(
            memory_id="current-db",
            kind="fact",
            content="The team currently uses PostgreSQL with pgvector for memory retrieval.",
            importance=0.8,
            created_at=utc_now() - timedelta(hours=2),
        ),
        MemoryCandidate(
            memory_id="contradicted-db",
            kind="fact",
            content="The team uses MySQL for memory retrieval.",
            importance=0.8,
            created_at=utc_now() - timedelta(hours=1),
            contradiction_count=1,
        ),
    ]

    result = scorer.score("What database does the team use for memory retrieval?", candidates)

    assert result.selected[0].memory_id == "current-db"
    contradicted = next(item for item in result.selected if item.memory_id == "contradicted-db")
    assert contradicted.breakdown.contradiction_penalty > 0
    assert contradicted.total_score < result.selected[0].total_score


def test_explanation_breakdown_contains_plain_language_reasons() -> None:
    scorer = RecallScorer(now=utc_now())

    candidates = [
        MemoryCandidate(
            memory_id="seed-memory",
            kind="episode",
            content="On Monday, Alice approved a retention policy for stale summaries.",
            importance=0.75,
            created_at=utc_now() - timedelta(days=1),
        )
    ]

    result = scorer.score("Why was the retention policy memory selected?", candidates)

    selected = result.selected[0]
    assert selected.total_score > 0
    assert "matched query tokens" in selected.explanation
    assert "importance" in selected.explanation
    assert "recency" in selected.explanation


def test_zero_overlap_query_returns_no_selected_memories() -> None:
    scorer = RecallScorer(now=utc_now())

    candidates = [
        MemoryCandidate(
            memory_id="memory-1",
            kind="fact",
            content="Alice prefers PostgreSQL for explainable memory recall.",
            importance=0.9,
            created_at=utc_now() - timedelta(hours=1),
        )
    ]

    result = scorer.score("completely unrelated query", candidates)

    assert result.selected == []
    assert result.rejected[0].memory_id == "memory-1"
    assert result.rejected[0].reason == "insufficient_relevance"
