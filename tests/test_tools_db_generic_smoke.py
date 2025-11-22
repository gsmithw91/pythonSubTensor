from pathlib import Path
from typing import Dict

from tools.tools_db_generic import (
    db_create_table_py,
    db_list_tables_py,
    db_describe_table_py,
)


def test_db_generic_wrappers_smoke(tmp_path: Path):
    # Arrange
    db_path = tmp_path / "gen.sqlite"
    schema: Dict[str, str] = {"id": "INTEGER", "name": "TEXT", "ts": "INTEGER"}

    # Act: create table
    res_create = db_create_table_py(str(db_path), "events", schema, primary_key=["id"], if_not_exists=True)

    # Assert: create ok
    assert isinstance(res_create, dict)
    assert res_create.get("success") is True

    # Act: list tables
    res_list = db_list_tables_py(str(db_path))
    assert res_list.get("success") is True
    assert "events" in (res_list.get("tables") or [])

    # Act: describe table
    res_desc = db_describe_table_py(str(db_path), "events")
    assert res_desc.get("success") is True
    cols = [c.get("name") for c in (res_desc.get("columns") or [])]
    assert "id" in cols
