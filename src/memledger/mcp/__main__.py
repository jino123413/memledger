from __future__ import annotations

import os

from memledger.mcp.server import create_mcp_server


def main() -> None:
    database_url = os.getenv("MEMLEDGER_DATABASE_URL", "sqlite:///memledger.db")
    create_mcp_server(database_url).run(transport="stdio")


if __name__ == "__main__":
    main()

