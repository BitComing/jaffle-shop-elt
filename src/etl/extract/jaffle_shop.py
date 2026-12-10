"""Land the classic Jaffle Shop CSVs from a pinned commit or a local folder.

Remote downloads are pinned to a commit so every run extracts the exact same
bytes; swap JAFFLE_COMMIT when you intentionally upgrade the source.
"""

from __future__ import annotations

import csv
import logging
import shutil
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

JAFFLE_COMMIT = "fd7bfacae4f497ff044a6a0275268676bf1b64c3"
REMOTE_BASE_URL = f"https://raw.githubusercontent.com/dbt-labs/jaffle-shop-classic/{JAFFLE_COMMIT}/seeds"

SOURCE_FILES: dict[str, str] = {
    "customers": "raw_customers.csv",
    "orders": "raw_orders.csv",
    "payments": "raw_payments.csv",
}

EXPECTED_COLUMNS: dict[str, tuple[str, ...]] = {
    "customers": ("id", "first_name", "last_name"),
    "orders": ("id", "user_id", "order_date", "status"),
    "payments": ("id", "order_id", "payment_method", "amount"),
}


@dataclass(frozen=True)
class LandedTable:
    name: str
    path: Path
    rows: int


def _download(url: str, dest: Path, retries: int = 3, backoff_s: float = 1.5) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": "jaffle-etl/0.1"})
    for attempt in range(1, retries + 1):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                dest.write_bytes(response.read())
            return
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            if attempt == retries:
                raise RuntimeError(f"Failed to download {url} after {retries} attempts") from exc
            wait = backoff_s**attempt
            logger.warning(
                "Download attempt %s/%s failed (%s); retrying in %.1fs",
                attempt,
                retries,
                exc,
                wait,
            )
            time.sleep(wait)


def _validate(path: Path, table: str) -> int:
    expected = EXPECTED_COLUMNS[table]
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.reader(handle)
        header = next(reader, None)
        if tuple(header or ()) != expected:
            raise ValueError(
                f"{path.name}: unexpected header {header!r}, expected {list(expected)!r}"
            )
        rows = sum(1 for row in reader if any(cell.strip() for cell in row))
    if rows == 0:
        raise ValueError(f"{path.name}: file has no data rows")
    return rows


def land(
    dest_dir: Path | str,
    tables: list[str] | None = None,
    source_dir: Path | str | None = None,
) -> list[LandedTable]:
    """Copy or download the requested tables into `dest_dir` and validate them."""
    dest_dir = Path(dest_dir).expanduser()
    source_dir = Path(source_dir).expanduser() if source_dir is not None else None

    selected = tables or list(SOURCE_FILES)
    unknown = sorted(set(selected) - set(SOURCE_FILES))
    if unknown:
        raise ValueError(f"Unknown tables requested: {unknown}. Known: {sorted(SOURCE_FILES)}")

    dest_dir.mkdir(parents=True, exist_ok=True)
    landed: list[LandedTable] = []

    for table in selected:
        filename = SOURCE_FILES[table]
        dest = dest_dir / filename
        if source_dir is not None:
            src = source_dir / filename
            if not src.is_file():
                raise FileNotFoundError(
                    f"Local seed not found: {src}. Expected {filename} in {source_dir} "
                    "(drop --source-dir to download the pinned originals instead)."
                )
            if src.resolve() == dest.resolve():
                logger.info("landed %-9s <- %s (already in place)", table, src)
            else:
                shutil.copyfile(src, dest)
                logger.info("landed %-9s <- %s", table, src)
        else:
            url = f"{REMOTE_BASE_URL}/{filename}"
            _download(url, dest)
            logger.info("landed %-9s <- %s", table, url)

        rows = _validate(dest, table)
        landed.append(LandedTable(name=table, path=dest, rows=rows))

    return landed
