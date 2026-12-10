"""Load landed CSVs into the DuckDB `raw` schema with ingest metadata."""

from __future__ import annotations

import logging
from pathlib import Path

import duckdb

from etl.extract.jaffle_shop import LandedTable

logger = logging.getLogger(__name__)

RAW_SCHEMA = "raw"

COLUMN_TYPES: dict[str, dict[str, str]] = {
    "customers": {"id": "BIGINT", "first_name": "VARCHAR", "last_name": "VARCHAR"},
    "orders": {
        "id": "BIGINT",
        "user_id": "BIGINT",
        "order_date": "DATE",
        "status": "VARCHAR",
    },
    "payments": {
        "id": "BIGINT",
        "order_id": "BIGINT",
        "payment_method": "VARCHAR",
        "amount": "BIGINT",
    },
}


def connect(db_path: Path, read_only: bool = False) -> duckdb.DuckDBPyConnection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(db_path), read_only=read_only)


def _sql_str(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _ensure_audit_table(conn: duckdb.DuckDBPyConnection) -> None:
    conn.execute(
        f"""
        create table if not exists {RAW_SCHEMA}._load_audit (
            run_id       varchar not null,
            table_name   varchar not null,
            rows_loaded  bigint  not null,
            source_file  varchar not null,
            loaded_at    timestamptz not null
        )
        """
    )


def load_raw(
    conn: duckdb.DuckDBPyConnection,
    landed: list[LandedTable],
    run_id: str,
) -> dict[str, int]:
    """Recreate `raw.<table>` from each CSV. Replacement keeps re-runs idempotent."""
    conn.execute(f"create schema if not exists {RAW_SCHEMA}")
    _ensure_audit_table(conn)

    counts: dict[str, int] = {}
    for table in landed:
        columns = COLUMN_TYPES[table.name]
        select_list = ",\n                ".join(
            f"cast({name} as {dtype}) as {name}" for name, dtype in columns.items()
        )
        column_spec = ", ".join(f"'{name}': '{dtype}'" for name, dtype in columns.items())

        conn.execute(
            f"""
            create or replace table {RAW_SCHEMA}.{table.name} as
            select
                {select_list},
                current_timestamp as _loaded_at,
                {_sql_str(str(table.path))} as _source_file,
                {_sql_str(run_id)} as _ingest_run_id
            from read_csv(
                {_sql_str(str(table.path))},
                header = true,
                columns = {{{column_spec}}}
            )
            """
        )
        rows = int(conn.execute(f"select count(*) from {RAW_SCHEMA}.{table.name}").fetchone()[0])
        if rows != table.rows:
            raise RuntimeError(f"raw.{table.name}: loaded {rows} rows but file had {table.rows}")
        counts[table.name] = rows

        conn.execute(
            f"delete from {RAW_SCHEMA}._load_audit where run_id = ? and table_name = ?",
            [run_id, table.name],
        )
        conn.execute(
            f"insert into {RAW_SCHEMA}._load_audit values (?, ?, ?, ?, current_timestamp)",
            [run_id, table.name, rows, str(table.path)],
        )
        logger.info("raw.%-9s %5s rows", table.name, rows)

    return counts


def table_counts(conn: duckdb.DuckDBPyConnection, schema: str) -> dict[str, int]:
    rows = conn.execute(
        """
        select table_name, estimated_size
        from duckdb_tables()
        where schema_name = ?
        order by table_name
        """,
        [schema],
    ).fetchall()
    return {name: int(count) for name, count in rows}
