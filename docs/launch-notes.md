# Launch Notes

## Headline

AI agents have memory, but almost none of it is DBA-grade or explainable.

## Core Message

- MemLedger is the SQL-native memory ledger for AI agents.
- It is Postgres-first, local-first, and includes an MCP surface.
- The hook is not “we store memories.” The hook is “you can explain every recall decision.”

## Honest Limitations

- Recall scoring is currently done in-process for transparency.
- The reference implementation prioritizes auditability over ANN-style acceleration.
- The first release is intentionally CLI-first rather than dashboard-first.

## Suggested Launch Posts

### Hacker News

Built an open-source memory ledger for AI agents that feels more like a DBA tool than another vector wrapper. You can run it locally, seed a demo, ask a recall question, and inspect why each memory was selected or filtered out.

### X / Twitter

MemLedger: the SQL-native memory ledger for AI agents.

- Postgres-first
- explainable recall
- retention policies
- MCP tools
- zero hosted dependency

### GitHub

The repo should lead with the terminal recall GIF, then the 3-command quickstart, then one clear claim: agent memory should be auditable.

