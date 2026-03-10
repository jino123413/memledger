from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import delete, func, select

from memledger.core.models import MemoryCandidate, RecallScoreResult, RejectedMemory, ScoreBreakdown
from memledger.core.scoring import RecallScorer
from memledger.schemas import (
    MemoryIngestRequest,
    MemoryIngestResult,
    MemorySnapshot,
    PolicyRunResult,
    RecallResponse,
    RecallRunSnapshot,
    RetentionPolicyCreate,
)
from memledger.storage import (
    Base,
    MemoryEdgeModel,
    MemoryEventModel,
    MemoryModel,
    RecallRunItemModel,
    RecallRunModel,
    RetentionPolicyModel,
    create_session_factory,
)


class MemLedgerService:
    def __init__(
        self,
        database_url: str,
        now_provider: Callable[[], datetime] | None = None,
    ) -> None:
        self.database_url = database_url
        self.engine, self.session_factory = create_session_factory(database_url)
        self.now_provider = now_provider or (lambda: datetime.now(timezone.utc))

    def initialize(self) -> None:
        config = Config(str(self._project_root() / "alembic.ini"))
        config.set_main_option("script_location", str(self._project_root() / "alembic"))
        config.set_main_option("sqlalchemy.url", self.database_url)
        command.upgrade(config, "head")

    def ingest(self, request: MemoryIngestRequest) -> MemoryIngestResult:
        now = self._normalize_dt(request.created_at or self.now_provider())
        event = MemoryEventModel(
            id=self._id("evt"),
            event_type=request.event_type,
            source=request.source,
            subject=request.subject,
            payload={
                "kind": request.kind,
                "content": request.content,
                "importance": request.importance,
                "metadata": request.metadata,
            },
            created_at=now,
        )
        memory = MemoryModel(
            id=self._id("mem"),
            kind=request.kind,
            content=request.content,
            importance=request.importance,
            status=request.status,
            created_at=now,
            valid_from=self._normalize_dt(request.valid_from) if request.valid_from else None,
            valid_to=self._normalize_dt(request.valid_to) if request.valid_to else None,
            subject=request.subject,
            payload_metadata=request.metadata,
            source_event_id=event.id,
            source_event=event,
        )

        with self.session_factory.begin() as session:
            session.add(event)
            session.add(memory)
            for memory_id in request.contradicts_memory_ids:
                session.add(
                    MemoryEdgeModel(
                        id=self._id("edge"),
                        source_memory_id=memory.id,
                        target_memory_id=memory_id,
                        edge_type="contradicts",
                        created_at=now,
                    )
                )
            for memory_id in request.supports_memory_ids:
                session.add(
                    MemoryEdgeModel(
                        id=self._id("edge"),
                        source_memory_id=memory.id,
                        target_memory_id=memory_id,
                        edge_type="supports",
                        created_at=now,
                    )
                )

        return MemoryIngestResult(memory_id=memory.id, event_id=event.id)

    def inspect_memory(self, memory_id: str) -> MemorySnapshot:
        with self.session_factory() as session:
            memory = session.get(MemoryModel, memory_id)
            if memory is None:
                raise KeyError(memory_id)
            return MemorySnapshot(
                memory_id=memory.id,
                kind=memory.kind,
                content=memory.content,
                status=memory.status,
                source_event_id=memory.source_event_id,
            )

    def demo_dataset_present(self) -> bool:
        with self.session_factory() as session:
            demo_memory = session.scalar(
                select(MemoryModel.id)
                .join(MemoryEventModel, MemoryModel.source_event_id == MemoryEventModel.id)
                .where(MemoryEventModel.source == "memledger-demo")
                .limit(1)
            )
            return demo_memory is not None

    def demo_memory_exists(self, subject: str, content: str) -> bool:
        with self.session_factory() as session:
            memory_id = session.scalar(
                select(MemoryModel.id)
                .join(MemoryEventModel, MemoryModel.source_event_id == MemoryEventModel.id)
                .where(MemoryEventModel.source == "memledger-demo")
                .where(MemoryModel.subject == subject)
                .where(MemoryModel.content == content)
                .limit(1)
            )
            return memory_id is not None

    def recall(self, query: str) -> RecallResponse:
        with self.session_factory.begin() as session:
            memories = session.scalars(select(MemoryModel)).all()
            contradiction_counts = self._contradiction_counts(session)
            candidates = [
                MemoryCandidate(
                    memory_id=memory.id,
                    kind=memory.kind,
                    content=memory.content,
                    importance=memory.importance,
                    created_at=self._normalize_dt(memory.created_at),
                    status=memory.status,
                    valid_from=self._normalize_dt(memory.valid_from) if memory.valid_from else None,
                    valid_to=self._normalize_dt(memory.valid_to) if memory.valid_to else None,
                    contradiction_count=contradiction_counts.get(memory.id, 0),
                    event_ids=[memory.source_event_id],
                )
                for memory in memories
            ]

            score_result = RecallScorer(now=self.now_provider()).score(query, candidates)
            recall_run = RecallRunModel(
                id=self._id("recall"),
                query=query,
                created_at=self._normalize_dt(self.now_provider()),
            )
            session.add(recall_run)
            session.flush()

            selected_by_id = {item.memory_id: item for item in score_result.selected}
            for item in score_result.selected:
                session.add(
                    RecallRunItemModel(
                        id=self._id("item"),
                        recall_run_id=recall_run.id,
                        memory_id=item.memory_id,
                        selected=True,
                        reason=None,
                        total_score=item.total_score,
                        breakdown={
                            "relevance": item.breakdown.relevance,
                            "recency": item.breakdown.recency,
                            "importance": item.breakdown.importance,
                            "validity": item.breakdown.validity,
                            "contradiction_penalty": item.breakdown.contradiction_penalty,
                        },
                        explanation=item.explanation,
                    )
                )
            for rejected in score_result.rejected:
                session.add(
                    RecallRunItemModel(
                        id=self._id("item"),
                        recall_run_id=recall_run.id,
                        memory_id=rejected.memory_id,
                        selected=False,
                        reason=rejected.reason,
                        total_score=None,
                        breakdown=None,
                        explanation=None,
                    )
                )

            return RecallResponse(
                recall_run_id=recall_run.id,
                selected=score_result.selected,
                rejected=score_result.rejected,
            )

    def inspect_recall_run(self, recall_run_id: str) -> RecallRunSnapshot:
        with self.session_factory() as session:
            items = session.scalars(
                select(RecallRunItemModel)
                .where(RecallRunItemModel.recall_run_id == recall_run_id)
                .order_by(RecallRunItemModel.selected.desc(), RecallRunItemModel.total_score.desc())
            ).all()

            selected = []
            rejected = []
            for item in items:
                if item.selected:
                    breakdown_data = item.breakdown or {}
                    selected.append(
                        {
                            "memory_id": item.memory_id,
                            "kind": item.memory.kind,
                            "content": item.memory.content,
                            "total_score": item.total_score,
                            "breakdown": ScoreBreakdown(
                                relevance=float(breakdown_data.get("relevance", 0.0)),
                                recency=float(breakdown_data.get("recency", 0.0)),
                                importance=float(breakdown_data.get("importance", 0.0)),
                                validity=float(breakdown_data.get("validity", 0.0)),
                                contradiction_penalty=float(
                                    breakdown_data.get("contradiction_penalty", 0.0)
                                ),
                            ),
                            "explanation": item.explanation or "",
                        }
                    )
                else:
                    rejected.append(RejectedMemory(memory_id=item.memory_id, reason=item.reason or ""))

            return RecallRunSnapshot(
                recall_run_id=recall_run_id,
                selected=selected,
                rejected=rejected,
            )

    def explain(self, recall_run_id: str) -> str:
        with self.session_factory() as session:
            recall_run = session.get(RecallRunModel, recall_run_id)
            if recall_run is None:
                raise KeyError(recall_run_id)
            items = session.scalars(
                select(RecallRunItemModel)
                .where(RecallRunItemModel.recall_run_id == recall_run_id)
                .order_by(RecallRunItemModel.selected.desc(), RecallRunItemModel.total_score.desc())
            ).all()

            lines = [f"Recall run {recall_run.id}", f"Query: {recall_run.query}", "", "Selected memories:"]
            for item in items:
                if not item.selected:
                    continue
                lines.append(
                    f"- {item.memory_id}: {item.memory.content} "
                    f"(event={item.memory.source_event_id}, score={item.total_score:.4f})"
                )
                lines.append(f"  {item.explanation}")
            lines.append("")
            lines.append("Filtered memories:")
            for item in items:
                if item.selected:
                    continue
                lines.append(f"- {item.memory_id}: {item.reason}")
            return "\n".join(lines)

    def create_policy(self, policy: RetentionPolicyCreate) -> str:
        policy_id = self._id("policy")
        with self.session_factory.begin() as session:
            session.add(
                RetentionPolicyModel(
                    id=policy_id,
                    name=policy.name,
                    memory_kind=policy.memory_kind,
                    max_age_days=policy.max_age_days,
                    target_status=policy.target_status,
                    created_at=self._normalize_dt(self.now_provider()),
                )
            )
        return policy_id

    def policy_exists(self, name: str) -> bool:
        with self.session_factory() as session:
            existing = session.scalar(
                select(RetentionPolicyModel.id).where(RetentionPolicyModel.name == name).limit(1)
            )
            return existing is not None

    def count_memories(self, source: str | None = None) -> int:
        with self.session_factory() as session:
            stmt = select(func.count()).select_from(MemoryModel)
            if source is not None:
                stmt = (
                    select(func.count())
                    .select_from(MemoryModel)
                    .join(MemoryEventModel, MemoryModel.source_event_id == MemoryEventModel.id)
                    .where(MemoryEventModel.source == source)
                )
            return int(session.scalar(stmt) or 0)

    def count_policies(self) -> int:
        with self.session_factory() as session:
            return int(session.scalar(select(func.count()).select_from(RetentionPolicyModel)) or 0)

    def reset_all_data(self) -> None:
        with self.session_factory.begin() as session:
            session.execute(delete(RecallRunItemModel))
            session.execute(delete(RecallRunModel))
            session.execute(delete(MemoryEdgeModel))
            session.execute(delete(MemoryModel))
            session.execute(delete(MemoryEventModel))
            session.execute(delete(RetentionPolicyModel))

    def run_policies(self) -> PolicyRunResult:
        now = self._normalize_dt(self.now_provider())
        updated_memory_ids: list[str] = []
        with self.session_factory.begin() as session:
            policies = session.scalars(select(RetentionPolicyModel)).all()
            memories = session.scalars(select(MemoryModel).where(MemoryModel.status == "active")).all()
            for policy in policies:
                cutoff = now - timedelta(days=policy.max_age_days)
                for memory in memories:
                    if policy.memory_kind and memory.kind != policy.memory_kind:
                        continue
                    if self._normalize_dt(memory.created_at) >= cutoff:
                        continue
                    if memory.id in updated_memory_ids:
                        continue
                    memory.status = policy.target_status
                    updated_memory_ids.append(memory.id)
        return PolicyRunResult(updated_memory_ids=updated_memory_ids)

    def _contradiction_counts(self, session) -> dict[str, int]:
        counts: dict[str, int] = {}
        edges = session.scalars(select(MemoryEdgeModel).where(MemoryEdgeModel.edge_type == "contradicts")).all()
        for edge in edges:
            counts[edge.target_memory_id] = counts.get(edge.target_memory_id, 0) + 1
        return counts

    def _normalize_dt(self, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def _id(self, prefix: str) -> str:
        return f"{prefix}_{uuid4().hex[:12]}"

    def _project_root(self) -> Path:
        return Path(__file__).resolve().parents[2]
