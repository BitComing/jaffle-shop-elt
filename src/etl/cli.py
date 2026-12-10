"""Command line entry point: `jaffle-etl {extract,transform,export,run}`."""

from __future__ import annotations

import argparse
import logging
import sys

from etl.config import load_settings
from etl.extract import jaffle_shop
from etl.load import export as export_mod
from etl.load import warehouse
from etl.logging_setup import configure_logging, new_run_id
from etl.pipeline import PipelineOptions, print_summary, run_dbt, run_pipeline

logger = logging.getLogger("etl")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="jaffle-etl", description=__doc__)
    parser.add_argument("-v", "--verbose", action="store_true", help="debug logging")
    sub = parser.add_subparsers(dest="command")

    extract = sub.add_parser("extract", help="land CSVs and load the DuckDB raw schema")
    extract.add_argument("--source-dir", help="read seeds from this folder instead of GitHub")
    extract.add_argument("--table", action="append", choices=sorted(jaffle_shop.SOURCE_FILES))

    transform = sub.add_parser("transform", help="run dbt snapshot + build")
    transform.add_argument("--full-refresh", action="store_true")
    transform.add_argument("--select", dest="dbt_select")

    sub.add_parser("export", help="export marts to Parquet + manifest")

    run = sub.add_parser("run", help="full pipeline (default)")
    run.add_argument("--skip-extract", action="store_true")
    run.add_argument("--skip-export", action="store_true")
    run.add_argument("--full-refresh", action="store_true")
    run.add_argument("--select", dest="dbt_select")
    return parser


def _report_error(exc: Exception, verbose: bool) -> int:
    if verbose:
        logger.exception("command failed")
    else:
        logger.error("%s", exc)
    return 2


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    command = args.command or "run"
    settings = load_settings()
    run_id = new_run_id()
    configure_logging(settings.log_dir, run_id, verbose=args.verbose)

    if command == "extract":
        source_dir = args.source_dir or settings.local_seed_dir
        try:
            landed = jaffle_shop.land(settings.landing_dir, args.table, source_dir)
            conn = warehouse.connect(settings.duckdb_path)
            try:
                warehouse.load_raw(conn, landed, run_id)
            finally:
                conn.close()
        except (FileNotFoundError, ValueError, RuntimeError) as exc:
            return _report_error(exc, args.verbose)
        return 0

    if command == "transform":
        steps = [["snapshot"]]
        build = ["build"]
        if args.full_refresh:
            build.append("--full-refresh")
        if args.dbt_select:
            build += ["--select", args.dbt_select]
        steps.append(build)
        return max(run_dbt(settings, step).returncode for step in steps)

    if command == "export":
        try:
            export_mod.export_marts(settings)
        except (FileNotFoundError, RuntimeError) as exc:
            return _report_error(exc, args.verbose)
        return 0

    options = PipelineOptions(
        skip_extract=getattr(args, "skip_extract", False),
        skip_export=getattr(args, "skip_export", False),
        full_refresh=getattr(args, "full_refresh", False),
        dbt_select=getattr(args, "dbt_select", None),
    )
    results = run_pipeline(settings, run_id, options)
    ok = print_summary(results)
    logger.info("run %s finished: %s", run_id, "success" if ok else "failure")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
