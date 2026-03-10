from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker


class Base(DeclarativeBase):
    pass


class MemoryEventModel(Base):
    __tablename__ = "memory_events"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(120))
    source: Mapped[str] = mapped_column(String(120))
    subject: Mapped[str] = mapped_column(String(255))
    payload: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    memory: Mapped["MemoryModel"] = relationship(back_populates="source_event", uselist=False)


class MemoryModel(Base):
    __tablename__ = "memories"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    kind: Mapped[str] = mapped_column(String(40))
    content: Mapped[str] = mapped_column(Text)
    importance: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(40), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    valid_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    valid_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    subject: Mapped[str] = mapped_column(String(255))
    payload_metadata: Mapped[dict[str, object]] = mapped_column("metadata", JSON, default=dict)
    source_event_id: Mapped[str] = mapped_column(ForeignKey("memory_events.id"))

    source_event: Mapped[MemoryEventModel] = relationship(back_populates="memory")
    outgoing_edges: Mapped[list["MemoryEdgeModel"]] = relationship(
        back_populates="source_memory", foreign_keys="MemoryEdgeModel.source_memory_id"
    )
    incoming_edges: Mapped[list["MemoryEdgeModel"]] = relationship(
        back_populates="target_memory", foreign_keys="MemoryEdgeModel.target_memory_id"
    )


class MemoryEdgeModel(Base):
    __tablename__ = "memory_edges"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    source_memory_id: Mapped[str] = mapped_column(ForeignKey("memories.id"))
    target_memory_id: Mapped[str] = mapped_column(ForeignKey("memories.id"))
    edge_type: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    source_memory: Mapped[MemoryModel] = relationship(
        back_populates="outgoing_edges", foreign_keys=[source_memory_id]
    )
    target_memory: Mapped[MemoryModel] = relationship(
        back_populates="incoming_edges", foreign_keys=[target_memory_id]
    )


class RecallRunModel(Base):
    __tablename__ = "recall_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    query: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    items: Mapped[list["RecallRunItemModel"]] = relationship(back_populates="recall_run")


class RecallRunItemModel(Base):
    __tablename__ = "recall_run_items"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    recall_run_id: Mapped[str] = mapped_column(ForeignKey("recall_runs.id"))
    memory_id: Mapped[str] = mapped_column(ForeignKey("memories.id"))
    selected: Mapped[bool] = mapped_column(Boolean)
    reason: Mapped[str | None] = mapped_column(String(120), nullable=True)
    total_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    breakdown: Mapped[dict[str, object] | None] = mapped_column(JSON, nullable=True)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)

    recall_run: Mapped[RecallRunModel] = relationship(back_populates="items")
    memory: Mapped[MemoryModel] = relationship()


class RetentionPolicyModel(Base):
    __tablename__ = "retention_policies"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    memory_kind: Mapped[str | None] = mapped_column(String(40), nullable=True)
    max_age_days: Mapped[int] = mapped_column()
    target_status: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


def create_session_factory(database_url: str):
    connect_args: dict[str, object] = {}
    if database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False

    engine = create_engine(database_url, future=True, connect_args=connect_args)
    return engine, sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
