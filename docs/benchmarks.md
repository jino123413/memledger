# Benchmarks

These benchmarks are baseline numbers for the current SQL-first reference implementation.
Use them as a transparency artifact, not as a vector database apples-to-apples comparison.

## Environment

- Python 3.11
- MemLedger reference implementation
- Postgres recommended for launch numbers
- SQLite acceptable for smoke and local iteration

## Dataset Rules

- `fact`: 50%
- `episode`: 30%
- `summary`: 20%
- `active`: 80%
- `archived`: 10%
- `expired`: 10%
- subjects repeat across a small fixed set so recall is not fully random

## Command

```bash
python scripts/benchmark.py \
  --database-url postgresql+psycopg://memledger:memledger@localhost:5432/memledger \
  --rows 1000 10000 100000 \
  --queries 5 \
  --warmup 1
```

## What To Measure

- schema/init time
- ingest total seconds and rows/second
- recall latency p50, p95, and max
- explain average latency and p95
- policy run total seconds
- selected and rejected count sanity checks

## Interpretation

- `1k` shows quickstart responsiveness.
- `10k` shows whether the reference design still feels usable on a laptop.
- `100k` shows the current scaling breakpoint for in-process recall scoring.

## Caveats

- Current recall scoring is Python-side for explainability and auditability.
- SQLite numbers should be treated as smoke-test numbers, not launch headlines.
- Cold and warm cache runs should be reported separately if published.
- If `100k` is not flattering, do not hide it. Explain the tradeoff and next optimization targets.

## Next Optimization Targets

- DB-native candidate filtering before Python scoring
- optional vector acceleration for Postgres
- edge-aware recall pruning
- policy execution batching

