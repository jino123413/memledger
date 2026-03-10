from __future__ import annotations

import asyncio
from pathlib import Path

from memledger.mcp.server import create_mcp_server


def sqlite_url(tmp_path: Path) -> str:
    return f"sqlite:///{tmp_path / 'memledger.db'}"


def test_mcp_tools_ingest_recall_and_explain(tmp_path: Path) -> None:
    server = create_mcp_server(sqlite_url(tmp_path))

    _, ingest_result = asyncio.run(
        server.call_tool(
            "memory_ingest",
            {
                "kind": "fact",
                "content": "Alice prefers PostgreSQL for explainable memory recall.",
                "importance": 0.9,
                "source": "mcp",
                "event_type": "fact.recorded",
                "subject": "alice.preferences.database",
            },
        )
    )
    assert ingest_result["memory_id"]
    assert ingest_result["event_id"]

    _, recall_result = asyncio.run(
        server.call_tool(
            "memory_recall",
            {"query": "Which database does Alice prefer for memory recall?"},
        )
    )
    assert recall_result["recall_run_id"]
    assert recall_result["selected"][0]["memory_id"] == ingest_result["memory_id"]

    _, explain_result = asyncio.run(
        server.call_tool(
            "memory_explain",
            {"recall_run_id": recall_result["recall_run_id"]},
        )
    )
    assert "Selected memories" in explain_result["explanation"]
    assert ingest_result["event_id"] in explain_result["explanation"]
