from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import text

from memledger.storage import create_session_factory


@dataclass(slots=True)
class DatabaseCapabilities:
    backend: str
    pgvector_status: str


def detect_database_capabilities(database_url: str) -> DatabaseCapabilities:
    engine, _ = create_session_factory(database_url)
    backend = engine.dialect.name
    if backend != "postgresql":
        return DatabaseCapabilities(backend=backend, pgvector_status="not-applicable")

    try:
        with engine.connect() as connection:
            result = connection.execute(
                text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
            ).scalar()
    except Exception:
        return DatabaseCapabilities(backend=backend, pgvector_status="unknown")

    status = "available" if result == 1 else "missing"
    return DatabaseCapabilities(backend=backend, pgvector_status=status)
