import os
import unittest
from tools.tools_dataloader import load_file_data
from tools.tools_database import create_database_table


class TestSafetyAndAPI(unittest.TestCase):
    def test_load_file_data_prevents_traversal(self):
        # Attempt to escape base directory should fail
        result = load_file_data.invoke({"file_path": "../secret.txt", "base_dir": "data"})
        self.assertFalse(result["success"])  # Expect failure
        self.assertIn("error", result)

    def test_create_database_table_sanitizes_name(self):
        db_path = "data/test_safety.db"
        try:
            result = create_database_table.invoke({
                "db_path": db_path,
                "table_name": "users; DROP TABLE x; --",
                "schema": {"id": "INTEGER", "name": "TEXT"},
                "drop_if_exists": True,
            })
            self.assertTrue(result["success"])  # Should succeed with sanitized name
            safe_name = result["table_name"]
            self.assertNotIn(" ", safe_name)
            self.assertNotIn(";", safe_name)
        finally:
            # Clean up
            if os.path.exists(db_path):
                os.remove(db_path)


if __name__ == "__main__":
    unittest.main()
