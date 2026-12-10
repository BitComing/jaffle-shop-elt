from __future__ import annotations

from pathlib import Path

import pytest

from etl.config import load_settings


def test_relative_duckdb_path_resolves_against_repo_root(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DUCKDB_PATH", "data/warehouse.duckdb")
    monkeypatch.setenv("JAFFLE_SOURCE", "local")
    monkeypatch.setenv("JAFFLE_LOCAL_SEED_DIR", "seeds")

    settings = load_settings(tmp_path)

    assert settings.duckdb_path == (tmp_path / "data" / "warehouse.duckdb").resolve()
    assert settings.local_seed_dir == (tmp_path / "seeds").resolve()
    assert settings.dbt_project_dir == tmp_path / "transform"


def test_invalid_source_mode_fails(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("JAFFLE_SOURCE", "s3")
    with pytest.raises(ValueError, match="JAFFLE_SOURCE"):
        load_settings(tmp_path)
