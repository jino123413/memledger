from __future__ import annotations

from memledger.demo import seed_demo_dataset
from memledger.service import MemLedgerService


def main() -> None:
    service = MemLedgerService("sqlite:///examples/demo.db")
    service.initialize()
    seed_demo_dataset(service)

    recall = service.recall("Why was the retention policy memory selected?")
    print(f"recall_run_id={recall.recall_run_id}")
    print(service.explain(recall.recall_run_id))


if __name__ == "__main__":
    main()

