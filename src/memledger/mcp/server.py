from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from memledger.schemas import MemoryIngestRequest
from memledger.service import MemLedgerService


def create_mcp_server(database_url: str) -> FastMCP:
    server = FastMCP(
        "MemLedger",
        instructions="SQL-native, explainable memory ledger for AI agents.",
    )

    def service() -> MemLedgerService:
        ledger = MemLedgerService(database_url=database_url)
        ledger.initialize()
        return ledger

    @server.tool(name="memory_ingest", structured_output=True)
    def memory_ingest(
        kind: str,
        content: str,
        importance: float,
        source: str,
        event_type: str,
        subject: str,
        status: str = "active",
    ) -> dict[str, str]:
        result = service().ingest(
            MemoryIngestRequest(
                kind=kind,
                content=content,
                importance=importance,
                source=source,
                event_type=event_type,
                subject=subject,
                status=status,
            )
        )
        return {"memory_id": result.memory_id, "event_id": result.event_id}

    @server.tool(name="memory_recall", structured_output=True)
    def memory_recall(query: str) -> dict[str, object]:
        result = service().recall(query)
        return {
            "recall_run_id": result.recall_run_id,
            "selected": [
                {
                    "memory_id": item.memory_id,
                    "kind": item.kind,
                    "total_score": item.total_score,
                    "explanation": item.explanation,
                }
                for item in result.selected
            ],
            "rejected": [
                {"memory_id": item.memory_id, "reason": item.reason} for item in result.rejected
            ],
        }

    @server.tool(name="memory_explain", structured_output=True)
    def memory_explain(recall_run_id: str) -> dict[str, str]:
        return {"explanation": service().explain(recall_run_id)}

    return server
