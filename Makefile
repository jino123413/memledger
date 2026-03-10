PYTHON ?= python
DATABASE_URL ?= postgresql+psycopg://memledger:memledger@localhost:5432/memledger
COMPOSE ?= docker-compose

.PHONY: demo test benchmark

demo:
	$(COMPOSE) up -d postgres
	$(COMPOSE) run --rm memledger init
	$(COMPOSE) run --rm memledger demo seed
	$(COMPOSE) run --rm memledger recall "Why was the retention policy memory selected?"

test:
	$(PYTHON) -m pytest -q

benchmark:
	$(PYTHON) scripts/benchmark.py --database-url $(DATABASE_URL)
