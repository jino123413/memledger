from __future__ import annotations

import math
import re
from datetime import datetime, timezone

from memledger.core.models import (
    MemoryCandidate,
    RecallScoreResult,
    RejectedMemory,
    ScoreBreakdown,
    ScoredMemory,
)

TOKEN_RE = re.compile(r"[a-z0-9]+")


class RecallScorer:
    def __init__(self, now: datetime | None = None) -> None:
        self.now = now or datetime.now(timezone.utc)

    def score(self, query: str, candidates: list[MemoryCandidate]) -> RecallScoreResult:
        query_tokens = self._tokens(query)
        selected: list[ScoredMemory] = []
        rejected: list[RejectedMemory] = []

        for candidate in candidates:
            rejection = self._rejection_reason(candidate)
            if rejection is not None:
                rejected.append(RejectedMemory(memory_id=candidate.memory_id, reason=rejection))
                continue

            relevance = self._relevance(query_tokens, candidate.content)
            if relevance == 0.0:
                rejected.append(
                    RejectedMemory(
                        memory_id=candidate.memory_id,
                        reason="insufficient_relevance",
                    )
                )
                continue

            breakdown = ScoreBreakdown(
                relevance=relevance,
                recency=self._recency(candidate.created_at),
                importance=self._clamp(candidate.importance),
                validity=1.0,
                contradiction_penalty=min(1.0, 0.5 * candidate.contradiction_count),
            )
            total_score = round(
                (0.45 * breakdown.relevance)
                + (0.2 * breakdown.recency)
                + (0.2 * breakdown.importance)
                + (0.15 * breakdown.validity)
                - (0.4 * breakdown.contradiction_penalty),
                4,
            )
            selected.append(
                ScoredMemory(
                    memory_id=candidate.memory_id,
                    kind=candidate.kind,
                    content=candidate.content,
                    total_score=total_score,
                    breakdown=breakdown,
                    explanation=self._explanation(candidate, query_tokens, breakdown),
                )
            )

        selected.sort(key=lambda item: item.total_score, reverse=True)
        return RecallScoreResult(selected=selected, rejected=rejected)

    def _rejection_reason(self, candidate: MemoryCandidate) -> str | None:
        if candidate.status != "active":
            return f"status={candidate.status}"
        if candidate.valid_from is not None and candidate.valid_from > self.now:
            return "not_yet_valid"
        if candidate.valid_to is not None and candidate.valid_to < self.now:
            return "expired"
        return None

    def _relevance(self, query_tokens: set[str], content: str) -> float:
        if not query_tokens:
            return 0.0
        content_tokens = self._tokens(content)
        if not content_tokens:
            return 0.0
        overlap = len(query_tokens & content_tokens)
        return round(overlap / math.sqrt(len(query_tokens) * len(content_tokens)), 4)

    def _recency(self, created_at: datetime) -> float:
        age_days = max((self.now - created_at).total_seconds(), 0) / 86400
        return round(max(0.0, 1.0 - (age_days / 30.0)), 4)

    def _explanation(
        self, candidate: MemoryCandidate, query_tokens: set[str], breakdown: ScoreBreakdown
    ) -> str:
        matched_tokens = sorted(query_tokens & self._tokens(candidate.content))
        token_text = ", ".join(matched_tokens) if matched_tokens else "none"
        contradiction_text = ""
        if candidate.contradiction_count:
            contradiction_text = (
                f"; contradiction penalty {breakdown.contradiction_penalty:.2f}"
            )
        return (
            f"matched query tokens: {token_text}; "
            f"importance {breakdown.importance:.2f}; "
            f"recency {breakdown.recency:.2f}"
            f"{contradiction_text}"
        )

    def _tokens(self, text: str) -> set[str]:
        return set(TOKEN_RE.findall(text.lower()))

    def _clamp(self, value: float) -> float:
        return round(max(0.0, min(1.0, value)), 4)
