"""Orchestrates extract -> dbt snapshot -> dbt build -> export."""

from __future__ import annotations

import json
import logging
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from etl.config import Settings
from etl.extract import jaffle_shop
from etl.load import export as export_mod
from etl.load import warehouse

logger = logging.getLogger(__name__)


@dataclass
class StepResult:
    name: str
    ok: bool
    detail: str = ""


@dataclass
class PipelineOptions:
    skip_extract: bool = False
    full_refresh: bool = False
    dbt_select: str | None = None
    skip_export: bool = False
    extra: dict = field(default_factory=dict)


def find_dbt() -> str:
    exe = "dbt.exe" if sys.platform == "win32" else "dbt"
    candidate = Path(sys.executable).parent / exe
    return str(candidate) if candidate.is_file() else "dbt"


def run_dbt(settings: Settings, args: list[str]) -> subprocess.CompletedProcess:
    cmd = [
        find_dbt(),
        *args,
        "--project-dir",
        str(settings.dbt_project_dir),
        "--profiles-dir",
        str(settings.dbt_profiles_dir),
        "--target",
        settings.dbt_target,
    ]
    logger.info("$ %s", " ".join(cmd))
    return subprocess.run(
        cmd,
        cwd=settings.repo_root,
        env=settings.env(),
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def dbt_summary(settings: Settings) -> str:
    results_path = settings.dbt_project_dir / "target" / "run_results.json"
    if not results_path.is_file():
        return "run_results.json not found"
    payload = json.loads(results_path.read_text(encoding="utf-8"))
    counts: dict[str, int] = {}
    for node in payload.get("results", []):
        status = node.get("status", "unknown")
        counts[status] = counts.get(status, 0) + 1
    elapsed = sum(float(node.get("execution_time", 0)) for node in payload.get("results", []))
    parts = ", ".join(f"{key}={value}" for key, value in sorted(counts.items()))
    return f"{parts} (dbt execution {elapsed:.1f}s)"


def run_pipeline(settings: Settings, run_id: str, options: PipelineOptions) -> list[StepResult]:
    results: list[StepResult] = []

    if not options.skip_extract:
        try:
            landed = jaffle_shop.land(
                dest_dir=settings.landing_dir,
                source_dir=settings.local_seed_dir if settings.source_mode == "local" else None,
            )
            conn = warehouse.connect(settings.duckdb_path)
            try:
                counts = warehouse.load_raw(conn, landed, run_id)
            finally:
                conn.close()
            results.append(StepResult("extract", True, f"loaded {counts}"))
        except Exception as exc:  # noqa: BLE001 - surface any extract failure in the summary
            logger.exception("extract failed")
            results.append(StepResult("extract", False, str(exc)))
            return results
    else:
        results.append(StepResult("extract", True, "skipped"))

    snapshot = run_dbt(settings, ["snapshot"])
    results.append(StepResult("dbt snapshot", snapshot.returncode == 0))
    if snapshot.returncode != 0:
        return results

    build_args = ["build"]
    if options.full_refresh:
        build_args.append("--full-refresh")
    if options.dbt_select:
        build_args += ["--select", options.dbt_select]
    build = run_dbt(settings, build_args)
    results.append(StepResult("dbt build", build.returncode == 0, dbt_summary(settings)))
    if build.returncode != 0:
        return results

    if not options.skip_export:
        try:
            manifest = export_mod.export_marts(settings)
        except Exception as exc:  # noqa: BLE001
            logger.exception("export failed")
            results.append(StepResult("export", False, str(exc)))
            return results
        summary = ", ".join(f"{t['name']}={t['rows']}" for t in manifest["tables"])
        results.append(StepResult("export", True, summary))
    else:
        results.append(StepResult("export", True, "skipped"))

    return results


def print_summary(results: list[StepResult]) -> bool:
    width = max(len(step.name) for step in results)
    print("\n" + "=" * (width + 40))
    for step in results:
        mark = "OK  " if step.ok else "FAIL"
        print(f"[{mark}] {step.name:<{width}}  {step.detail}")
    print("=" * (width + 40))
    return all(step.ok for step in results)
