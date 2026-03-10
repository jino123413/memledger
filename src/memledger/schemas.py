from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from memledger.core.models import RejectedMemory, ScoredMemory


class MemoryIngestRequest(BaseModel):
    kind: str
    content: str
    importance: float
    source: str
    event_type: str
    subject: str
    created_at: datetime | None = None
    valid_from: datetime | None = None
    valid_to: datetime | None = None
    status: str = "active"
    metadata: dict[str, str] = Field(default_factory=dict)
    contradicts_memory_ids: list[str] = Field(default_factory=list)
    supports_memory_ids: list[str] = Field(default_factory=list)


class MemoryIngestResult(BaseModel):
    memory_id: str
    event_id: str


class MemorySnapshot(BaseModel):
    memory_id: str
    kind: str
    content: str
    status: str
    source_event_id: str


class RecallResponse(BaseModel):
    recall_run_id: str
    selected: list[ScoredMemory]
    rejected: list[RejectedMemory]


class RecallRunSnapshot(BaseModel):
    recall_run_id: str
    selected: list[ScoredMemory]
    rejected: list[RejectedMemory]


class RetentionPolicyCreate(BaseModel):
    name: str
    max_age_days: int
    target_status: str
    memory_kind: str | None = None


class PolicyRunResult(BaseModel):
    updated_memory_ids: list[str]

