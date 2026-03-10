from memledger.adapters.postgres import detect_database_capabilities


def test_sqlite_capabilities_report_pgvector_as_not_applicable() -> None:
    capabilities = detect_database_capabilities("sqlite:///memledger.db")

    assert capabilities.backend == "sqlite"
    assert capabilities.pgvector_status == "not-applicable"
