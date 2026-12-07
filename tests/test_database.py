from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import database


class DatabaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.original_db_path = database.DB_PATH
        self.temp_dir = tempfile.TemporaryDirectory()
        database.DB_PATH = Path(self.temp_dir.name) / "test_products.db"
        database.init_db()

    def tearDown(self) -> None:
        database.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def test_create_update_delete_product_flow(self) -> None:
        product_id = database.create_product(
            name="Γάλα",
            category="Ψυγείο",
            quantity=2,
            expiry_date="2026-12-20",
            notes="2% λιπαρά",
        )

        created = database.get_product(product_id)
        self.assertIsNotNone(created)
        self.assertEqual(created["name"], "Γάλα")
        self.assertEqual(created["quantity"], 2)

        database.update_product(
            product_id,
            name="Γάλα Φρέσκο",
            category="Ψυγείο",
            quantity=3,
            expiry_date="2026-12-21",
            notes="Ενημερωμένο",
        )
        updated = database.get_product(product_id)
        self.assertIsNotNone(updated)
        self.assertEqual(updated["name"], "Γάλα Φρέσκο")
        self.assertEqual(updated["quantity"], 3)
        self.assertEqual(updated["expiry_date"], "2026-12-21")

        database.delete_product(product_id)
        deleted = database.get_product(product_id)
        self.assertIsNone(deleted)

    def test_list_products_search_and_sort(self) -> None:
        database.create_product(
            name="Milk",
            category="Dairy",
            quantity=5,
            expiry_date="2026-12-22",
            notes="protein",
        )
        database.create_product(
            name="Bread",
            category="Bakery",
            quantity=1,
            expiry_date="2026-12-09",
            notes="whole grain",
        )
        database.create_product(
            name="Almonds",
            category="Snacks",
            quantity=10,
            expiry_date="2027-01-15",
            notes="milk alternative",
        )

        filtered = database.list_products(search="milk")
        self.assertEqual(len(filtered), 2)
        self.assertEqual({row["name"] for row in filtered}, {"Milk", "Almonds"})

        sorted_rows = database.list_products(sort_by="quantity", sort_dir="DESC")
        self.assertEqual([row["quantity"] for row in sorted_rows], [10, 5, 1])

    def test_list_products_rejects_invalid_sort_values(self) -> None:
        with self.assertRaises(ValueError):
            database.list_products(sort_by="drop table")
        with self.assertRaises(ValueError):
            database.list_products(sort_dir="DOWN")


if __name__ == "__main__":
    unittest.main()
