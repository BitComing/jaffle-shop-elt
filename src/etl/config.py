"""Runtime settings, resolved from environment with repo-root defaults."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


def find_repo_root(start: Path | None = None) -> Path:
    """Walk upwards looking for pyproject.toml, falling back to the package parents."""
    if env_root := os.getenv("JAFFLE_REPO_ROOT"):
        return Path(env_root).expanduser().resolve()
    current = (start or Path(__file__)).resolve()
    for candidate in (current, *current.parents):
        if (candidate / "pyproject.toml").is_file() and (candidate / "transform").is_dir():
            return candidate
    return Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    repo_root: Path
    duckdb_path: Path
    landing_dir: Path
    export_dir: Path
    log_dir: Path
    dbt_project_dir: Path
    dbt_profiles_dir: Path
    dbt_target: str
    source_mode: str
    local_seed_dir: Path | None

    def env(self) -> dict[str, str]:
        """Environment for child dbt processes (absolute paths only)."""
        return {
            **os.environ,
            "DUCKDB_PATH": str(self.duckdb_path),
            "DBT_PROFILES_DIR": str(self.dbt_profiles_dir),
            "DBT_TARGET": self.dbt_target,
        }


def load_settings(repo_root: Path | None = None) -> Settings:
    root = (repo_root or find_repo_root()).resolve()
    load_dotenv(root / ".env", override=False)

    def _path(env_var: str, default: str) -> Path:
        raw = Path(os.getenv(env_var, default)).expanduser()
        return raw if raw.is_absolute() else (root / raw).resolve()

    local_seed = os.getenv("JAFFLE_LOCAL_SEED_DIR", "").strip()
    source_mode = os.getenv("JAFFLE_SOURCE", "remote").strip().lower()
    if source_mode not in {"remote", "local"}:
        raise ValueError(f"JAFFLE_SOURCE must be 'remote' or 'local', got {source_mode!r}")

    return Settings(
        repo_root=root,
        duckdb_path=_path("DUCKDB_PATH", "data/warehouse.duckdb"),
        landing_dir=_path("JAFFLE_LANDING_DIR", "data/landing"),
        export_dir=_path("JAFFLE_EXPORT_DIR", "data/exports"),
        log_dir=_path("JAFFLE_LOG_DIR", "logs"),
        dbt_project_dir=root / "transform",
        dbt_profiles_dir=root / "transform",
        dbt_target=os.getenv("DBT_TARGET", "dev"),
        source_mode=source_mode,
        local_seed_dir=(root / local_seed).resolve() if local_seed else None,
    )
