# MemLedger

**The SQL-native memory ledger for AI agents.**

MemLedger gives agents durable memory that you can inspect, explain, and manage like a DBA.
Run it locally, ask a recall question, and see exactly **why** each memory was selected or filtered out.

`Postgres-first` · `Explainable recall` · `Policy-driven retention` · `Zero hosted dependency`

![Terminal recall demo](docs/assets/terminal-recall.gif)

## Quickstart

```bash
git clone https://github.com/jino123413/memledger.git
cd memledger && docker-compose up -d postgres
docker-compose run --rm memledger demo seed
```

```bash
docker-compose run --rm memledger recall "Why was the retention policy memory selected?"
docker-compose run --rm memledger explain <recall_run_id>
```

Expected shape:

```text
recall_run_id=recall_...
selected=mem_... score=0.8415
rejected=mem_... reason=status=archived
```

![Explain output](docs/assets/explain-output.png)

## Why This Exists

- Most agent memory tools optimize for storage and retrieval, not explainability.
- DBAs and platform teams need retention policy, audit trail, and SQL inspectability.
- MemLedger treats memory as an append-only ledger plus a recall audit log, not just vector search.

## Capability Matrix

| Capability | MemLedger | Generic memory layer | Vector DB only |
|---|---|---|---|
| Explainable recall lineage | Yes | Sometimes | No |
| Retention policies | Yes | Rarely | No |
| Recall audit trail | Yes | Rarely | No |
| SQL inspectability | Yes | Limited | No |
| Local-first / self-hosted | Yes | Usually | Usually |
| MCP tools included | Yes | Sometimes | No |
| Framework-agnostic core | Yes | Sometimes | No |
| Hosted dependency required | No | Sometimes | Sometimes |

Full matrix: [docs/capabilities-matrix.md](docs/capabilities-matrix.md)

## Architecture

![MemLedger architecture](docs/assets/architecture.svg)

- `memory_events` stores the append-only source log.
- `memories` stores normalized fact, episode, and summary records.
- `memory_edges` stores support and contradiction relationships.
- `recall_runs` and `recall_run_items` store the audit trail of every recall decision.

## CLI

After `pip install -e .[dev]`:

```bash
python -m memledger --database-url sqlite:///memledger.db init
python -m memledger --database-url sqlite:///memledger.db ingest \
  --kind fact \
  --content "Alice prefers PostgreSQL for explainable memory recall." \
  --importance 0.9 \
  --source cli \
  --event-type fact.recorded \
  --subject alice.preferences.database
python -m memledger --database-url sqlite:///memledger.db recall "Which database does Alice prefer for memory recall?"
```

Commands:

- `init` creates the schema and reports backend capabilities.
- `demo seed` loads a deterministic demo dataset.
- `ingest` appends an event and normalizes it into a memory record.
- `recall` scores candidate memories and writes a recall audit run.
- `explain` prints the lineage and score breakdown for a recall run.
- `policy run` applies retention policies to matching memories.

## MCP Tools

MemLedger ships an MCP server with three tools:

- `memory_ingest`
- `memory_recall`
- `memory_explain`

Run it over stdio:

```bash
set MEMLEDGER_DATABASE_URL=sqlite:///memledger.db
python -m memledger.mcp
```

See [examples/mcp_client.py](examples/mcp_client.py) for an in-process example.

## Data Model

Core tables:

- `memory_events`
- `memories`
- `memory_edges`
- `recall_runs`
- `recall_run_items`
- `retention_policies`

Migrations are tracked with Alembic under [alembic](alembic).

## Benchmarks

These are baseline numbers for the current SQL-first reference implementation.
Recall is currently scored in-process for explainability and auditability.

| Rows | Init (s) | Ingest rows/s | Recall p50 (ms) | Recall p95 (ms) | Explain avg (ms) |
|---:|---:|---:|---:|---:|---:|
| 1k | Run `python scripts/benchmark.py --rows 1000` | | | | |
| 10k | Run `python scripts/benchmark.py --rows 10000` | | | | |
| 100k | Run `python scripts/benchmark.py --rows 100000` | | | | |

Methodology and caveats: [docs/benchmarks.md](docs/benchmarks.md)

## Who This Is For

- Solo AI builders who need inspectable long-term memory.
- Agent framework authors who want a portable memory core.
- Platform and DBA-minded teams who need policy and audit controls.

If you need to ask, `"why did the agent remember this?"`, MemLedger is for you.

## Development

```bash
python -m venv .venv
.venv\Scripts\python -m pip install -e .[dev]
.venv\Scripts\python -m pytest -q
```

Useful files:

- [scripts/benchmark.py](scripts/benchmark.py)
- [examples/agent_recall_demo.py](examples/agent_recall_demo.py)
- [docs/launch-notes.md](docs/launch-notes.md)
