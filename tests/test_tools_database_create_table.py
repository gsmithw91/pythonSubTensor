from pathlib import Path
import sqlite3
from typing import Dict

from tools.tools_database import create_database_table_py


def test_create_database_table_py_creates_table(tmp_path: Path):
    # Arrange: temp sqlite file and simple schema
    db_path = tmp_path / "test_db.sqlite"
    table_name = "metrics"
    schema: Dict[str, str] = {
        "id": "INTEGER",
        "name": "TEXT",
        "value": "REAL",
        "created_at": "DATETIME"
    }

    # Act: create
    res = create_database_table_py(
        db_path=str(db_path),
        table_name=table_name,
        table_schema=schema,
        description="unit test table",
        drop_if_exists=True,
    )

    # Assert: tool reported success
    assert isinstance(res, dict)
    assert res.get("success") is True
    assert res.get("table_name") == table_name
    assert Path(res.get("database", "")).exists()

    # Assert: table exists with expected columns
    with sqlite3.connect(str(db_path)) as conn:
        cur = conn.cursor()
        cur.execute(f"PRAGMA table_info({table_name})")
        cols = {row[1] for row in cur.fetchall()}  # row[1] = name
    for col in schema.keys():
        assert col in cols
