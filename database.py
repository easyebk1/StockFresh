from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).with_name("products.db")

ALLOWED_SORT_COLUMNS = {"name", "category", "quantity", "expiry_date", "created_at"}
ALLOWED_SORT_DIRECTIONS = {"ASC", "DESC"}


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                quantity INTEGER NOT NULL CHECK(quantity >= 0),
                expiry_date TEXT NOT NULL,
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()


def list_products(search: str = "", sort_by: str = "expiry_date", sort_dir: str = "ASC") -> list[sqlite3.Row]:
    if sort_by not in ALLOWED_SORT_COLUMNS:
        raise ValueError(f"Unsupported sort_by value: {sort_by}")
    if sort_dir not in ALLOWED_SORT_DIRECTIONS:
        raise ValueError(f"Unsupported sort_dir value: {sort_dir}")

    query = """
        SELECT id, name, category, quantity, expiry_date, notes, created_at
        FROM products
    """
    params: list[Any] = []
    where_clauses: list[str] = []

    normalized_search = search.strip().lower()
    if normalized_search:
        where_clauses.append(
            "(LOWER(name) LIKE ? OR LOWER(category) LIKE ? OR LOWER(notes) LIKE ?)"
        )
        search_token = f"%{normalized_search}%"
        params.extend([search_token, search_token, search_token])

    if where_clauses:
        query += " WHERE " + " AND ".join(where_clauses)

    query += f" ORDER BY {sort_by} {sort_dir}, id ASC"

    with get_connection() as conn:
        return list(conn.execute(query, params))


def get_product(product_id: int) -> sqlite3.Row | None:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT id, name, category, quantity, expiry_date, notes, created_at
            FROM products
            WHERE id = ?
            """,
            (product_id,),
        ).fetchone()
    return row


def create_product(
    *,
    name: str,
    category: str,
    quantity: int,
    expiry_date: str,
    notes: str,
) -> int:
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO products (name, category, quantity, expiry_date, notes)
            VALUES (?, ?, ?, ?, ?)
            """,
            (name, category, quantity, expiry_date, notes),
        )
        conn.commit()
        return int(cursor.lastrowid)


def update_product(
    product_id: int,
    *,
    name: str,
    category: str,
    quantity: int,
    expiry_date: str,
    notes: str,
) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE products
            SET name = ?, category = ?, quantity = ?, expiry_date = ?, notes = ?
            WHERE id = ?
            """,
            (name, category, quantity, expiry_date, notes, product_id),
        )
        conn.commit()


def delete_product(product_id: int) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
        conn.commit()
