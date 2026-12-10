from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@pytest.fixture
def seed_dir(tmp_path: Path) -> Path:
    """Minimal local copy of the classic Jaffle Shop seeds."""
    path = tmp_path / "seeds"
    path.mkdir()
    (path / "raw_customers.csv").write_text(
        "id,first_name,last_name\n1,Michael,P.\n2,Shawn,M.\n3,Kathleen,P.\n",
        encoding="utf-8",
    )
    (path / "raw_orders.csv").write_text(
        "id,user_id,order_date,status\n"
        "1,1,2018-01-01,returned\n"
        "2,3,2018-01-02,completed\n"
        "3,3,2018-01-03,completed\n",
        encoding="utf-8",
    )
    (path / "raw_payments.csv").write_text(
        "id,order_id,payment_method,amount\n"
        "1,1,credit_card,1000\n"
        "2,2,credit_card,2000\n"
        "3,2,coupon,-500\n"
        "4,3,gift_card,1500\n",
        encoding="utf-8",
    )
    return path
