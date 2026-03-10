from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(slots=True)
class MemoryCandidate:
    memory_id: str
    kind: str
    content: str
    importance: float
    created_at: datetime
    status: str = "active"
    valid_from: datetime | None = None
    valid_to: datetime | None = None
    contradiction_count: int = 0
    event_ids: list[str] = field(default_factory=list)


@dataclass(slots=True)
class ScoreBreakdown:
    relevance: float
    recency: float
    importance: float
    validity: float
    contradiction_penalty: float


@dataclass(slots=True)
class ScoredMemory:
    memory_id: str
    kind: str
    content: str
    total_score: float
    breakdown: ScoreBreakdown
    explanation: str


@dataclass(slots=True)
class RejectedMemory:
    memory_id: str
    reason: str


@dataclass(slots=True)
class RecallScoreResult:
    selected: list[ScoredMemory]
    rejected: list[RejectedMemory]

