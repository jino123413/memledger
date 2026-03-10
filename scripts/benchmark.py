from __future__ import annotations

import argparse
import json
import random
import statistics
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from memledger.schemas import MemoryIngestRequest, RetentionPolicyCreate
from memledger.service import MemLedgerService

SUBJECTS = [
    "agent.memory",
    "stack.database",
    "retention.policy",
    "customer.preference",
    "incident.timeline",
    "deployment.history",
]

TOKENS = [
    "postgresql",
    "sqlite",
    "retention",
    "policy",
    "memory",
    "agent",
    "audit",
    "explainable",
    "vector",
    "docker",
    "production",
    "incident",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Benchmark MemLedger ingest/recall flow.")
    parser.add_argument("--database-url", default="sqlite:///demo-output/benchmark.db")
    parser.add_argument("--rows", type=int, nargs="+", default=[1000, 10000, 100000])
    parser.add_argument("--queries", type=int, default=5)
    parser.add_argument("--warmup", type=int, default=1)
    parser.add_argument("--seed", type=int, default=7)
    return parser.parse_args()


def ensure_sqlite_parent(database_url: str) -> None:
    if not database_url.startswith("sqlite:///"):
        return
    db_path = Path(database_url.removeprefix("sqlite:///"))
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()


def build_request(index: int, rng: random.Random, now: datetime) -> MemoryIngestRequest:
    kind_roll = index % 10
    if kind_roll < 5:
        kind = "fact"
    elif kind_roll < 8:
        kind = "episode"
    else:
        kind = "summary"

    created_at = now - timedelta(hours=index % 72, days=index % 40)
    status = "active"
    valid_to = None
    if index % 10 == 8:
        status = "archived"
    elif index % 10 == 9:
        valid_to = now - timedelta(days=1)

    subject = SUBJECTS[index % len(SUBJECTS)]
    words = rng.sample(TOKENS, k=4)
    content = (
        f"Record {index} about {subject}. "
        f"Primary signals: {' '.join(words)}. "
        f"Designed for explainable recall."
    )
    return MemoryIngestRequest(
        kind=kind,
        content=content,
        importance=round(0.2 + (rng.random() * 0.8), 2),
        source="benchmark",
        event_type=f"{kind}.recorded",
        subject=subject,
        created_at=created_at,
        status=status,
        valid_to=valid_to,
    )


def percentile(values: list[float], ratio: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, int(round((len(ordered) - 1) * ratio))))
    return ordered[index]


def benchmark_size(database_url: str, rows: int, queries: int, warmup: int, seed: int) -> dict[str, float]:
    ensure_sqlite_parent(database_url)
    rng = random.Random(seed + rows)
    now = datetime.now(timezone.utc)
    service = MemLedgerService(database_url=database_url, now_provider=lambda: now)

    started = time.perf_counter()
    service.initialize()
    service.reset_all_data()
    init_seconds = time.perf_counter() - started

    if not service.policy_exists("benchmark-archive-summaries"):
        service.create_policy(
            RetentionPolicyCreate(
                name="benchmark-archive-summaries",
                max_age_days=14,
                target_status="archived",
                memory_kind="summary",
            )
        )

    started = time.perf_counter()
    for index in range(rows):
        service.ingest(build_request(index, rng, now))
    ingest_seconds = time.perf_counter() - started

    recall_latencies: list[float] = []
    explain_latencies: list[float] = []
    selected_counts: list[int] = []
    rejected_counts: list[int] = []
    query_text = "Why was the retention policy memory selected?"

    for _ in range(warmup):
        service.recall(query_text)

    for _ in range(queries):
        recall_started = time.perf_counter()
        recall = service.recall(query_text)
        recall_latencies.append(time.perf_counter() - recall_started)
        selected_counts.append(len(recall.selected))
        rejected_counts.append(len(recall.rejected))

        explain_started = time.perf_counter()
        service.explain(recall.recall_run_id)
        explain_latencies.append(time.perf_counter() - explain_started)

    policy_started = time.perf_counter()
    policy_result = service.run_policies()
    policy_seconds = time.perf_counter() - policy_started

    return {
        "rows": rows,
        "init_seconds": round(init_seconds, 4),
        "ingest_seconds": round(ingest_seconds, 4),
        "ingest_rows_per_second": round(rows / ingest_seconds, 2) if ingest_seconds else 0.0,
        "recall_p50_ms": round(statistics.median(recall_latencies) * 1000, 2),
        "recall_p95_ms": round(percentile(recall_latencies, 0.95) * 1000, 2),
        "recall_max_ms": round(max(recall_latencies) * 1000, 2),
        "explain_avg_ms": round(statistics.mean(explain_latencies) * 1000, 2),
        "explain_p95_ms": round(percentile(explain_latencies, 0.95) * 1000, 2),
        "policy_seconds": round(policy_seconds, 4),
        "updated_memory_count": len(policy_result.updated_memory_ids),
        "selected_avg": round(statistics.mean(selected_counts), 2),
        "rejected_avg": round(statistics.mean(rejected_counts), 2),
    }


def print_markdown(results: list[dict[str, float]]) -> None:
    print("\n| Rows | Init (s) | Ingest rows/s | Recall p50 (ms) | Recall p95 (ms) | Explain avg (ms) | Policy (s) |")
    print("|---:|---:|---:|---:|---:|---:|---:|")
    for row in results:
        print(
            f"| {int(row['rows'])} | {row['init_seconds']:.4f} | {row['ingest_rows_per_second']:.2f} "
            f"| {row['recall_p50_ms']:.2f} | {row['recall_p95_ms']:.2f} "
            f"| {row['explain_avg_ms']:.2f} | {row['policy_seconds']:.4f} |"
        )


def main() -> None:
    args = parse_args()
    all_results = [
        benchmark_size(args.database_url, rows, args.queries, args.warmup, args.seed)
        for rows in args.rows
    ]
    print(json.dumps(all_results, indent=2))
    print_markdown(all_results)


if __name__ == "__main__":
    main()
