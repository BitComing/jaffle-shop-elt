from __future__ import annotations

from pathlib import Path

import pytest

from etl.extract import jaffle_shop


def test_land_copies_and_counts_rows(seed_dir: Path, tmp_path: Path) -> None:
    landed = jaffle_shop.land(tmp_path / "landing", source_dir=seed_dir)

    assert [table.name for table in landed] == ["customers", "orders", "payments"]
    assert [table.rows for table in landed] == [3, 3, 4]
    assert all(table.path.is_file() for table in landed)
    assert (tmp_path / "landing" / "raw_orders.csv").is_file()


def test_land_accepts_string_paths(seed_dir: Path, tmp_path: Path) -> None:
    """CLI flags arrive as strings; land() must coerce them to Path."""
    landed = jaffle_shop.land(str(tmp_path / "landing"), source_dir=str(seed_dir))

    assert [table.rows for table in landed] == [3, 3, 4]


def test_land_in_place_when_source_is_destination(seed_dir: Path) -> None:
    """Pointing --source-dir at the landing zone must not raise SameFileError."""
    landed = jaffle_shop.land(seed_dir, source_dir=seed_dir)

    assert [table.rows for table in landed] == [3, 3, 4]
    assert (seed_dir / "raw_customers.csv").is_file()


def test_land_rejects_unexpected_header(seed_dir: Path, tmp_path: Path) -> None:
    (seed_dir / "raw_orders.csv").write_text("id,buyer_id,date\n1,2,2018-01-01\n", encoding="utf-8")

    with pytest.raises(ValueError, match="unexpected header"):
        jaffle_shop.land(tmp_path / "landing", tables=["orders"], source_dir=seed_dir)


def test_land_rejects_empty_file(seed_dir: Path, tmp_path: Path) -> None:
    (seed_dir / "raw_customers.csv").write_text("id,first_name,last_name\n", encoding="utf-8")

    with pytest.raises(ValueError, match="no data rows"):
        jaffle_shop.land(tmp_path / "landing", tables=["customers"], source_dir=seed_dir)


def test_land_unknown_table(seed_dir: Path, tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Unknown tables"):
        jaffle_shop.land(tmp_path / "landing", tables=["refunds"], source_dir=seed_dir)
