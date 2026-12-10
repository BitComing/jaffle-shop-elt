from __future__ import annotations

from pathlib import Path

from etl.extract import jaffle_shop
from etl.load import warehouse


def test_load_raw_is_idempotent(seed_dir: Path, tmp_path: Path) -> None:
    landed = jaffle_shop.land(tmp_path / "landing", source_dir=seed_dir)
    db_path = tmp_path / "warehouse.duckdb"

    conn = warehouse.connect(db_path)
    try:
        first = warehouse.load_raw(conn, landed, run_id="run-1")
        second = warehouse.load_raw(conn, landed, run_id="run-2")

        assert first == {"customers": 3, "orders": 3, "payments": 4}
        assert second == first
        assert conn.execute("select count(*) from raw.orders").fetchone()[0] == 3
        assert conn.execute("select count(*) from raw._load_audit").fetchone()[0] == 6

        run_ids = {row[0] for row in conn.execute("select run_id from raw._load_audit").fetchall()}
        assert run_ids == {"run-1", "run-2"}

        columns = [row[0] for row in conn.execute("describe raw.payments").fetchall()]
        assert columns == [
            "id",
            "order_id",
            "payment_method",
            "amount",
            "_loaded_at",
            "_source_file",
            "_ingest_run_id",
        ]
    finally:
        conn.close()


def test_table_counts_lists_loaded_tables(seed_dir: Path, tmp_path: Path) -> None:
    landed = jaffle_shop.land(tmp_path / "landing", source_dir=seed_dir)
    conn = warehouse.connect(tmp_path / "warehouse.duckdb")
    try:
        warehouse.load_raw(conn, landed, run_id="run-1")
        assert warehouse.table_counts(conn, "raw")["customers"] == 3
    finally:
        conn.close()
