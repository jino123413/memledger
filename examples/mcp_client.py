from __future__ import annotations

import asyncio

from memledger.demo import seed_demo_dataset
from memledger.mcp.server import create_mcp_server
from memledger.service import MemLedgerService


async def main() -> None:
    database_url = "sqlite:///examples/mcp-demo.db"
    service = MemLedgerService(database_url)
    service.initialize()
    seed_demo_dataset(service)

    server = create_mcp_server(database_url)
    _, recall = await server.call_tool(
        "memory_recall",
        {"query": "Why was the retention policy memory selected?"},
    )
    _, explanation = await server.call_tool(
        "memory_explain",
        {"recall_run_id": recall["recall_run_id"]},
    )
    print(explanation["explanation"])


if __name__ == "__main__":
    asyncio.run(main())

