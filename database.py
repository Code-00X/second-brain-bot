"""SQLite database management for Marie's smart inbox."""

from __future__ import annotations

import math
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

# Absolute paths relative to this file so execution works from any directory.
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
UPLOADS_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "inbox.db"

VALID_TYPES = {"text", "link", "image"}
VALID_CATEGORIES = ("music", "todo", "shopping", "general", "unclassified")

_LEGACY_TYPE_MAP = {
    "texto": "text",
    "enlace": "link",
    "imagen": "image",
}

_LEGACY_CATEGORY_MAP = {
    "musica": "music",
    "todo": "todo",
    "compras": "shopping",
    "general": "general",
    "sin_clasificar": "unclassified",
}


def _get_connection(db_path: Path | str = DB_PATH) -> sqlite3.Connection:
    """Open a SQLite connection configured with Row factory and WAL mode."""
    db_file = Path(db_path)
    db_file.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(db_file, timeout=10.0)
    conn.row_factory = sqlite3.Row
    # WAL improves concurrency when the Telegram bot and FastAPI share the DB.
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn


def _create_items_table(conn: sqlite3.Connection) -> None:
    """Create the English-schema `items` table and indexes."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT NOT NULL CHECK(type IN ('text', 'link', 'image')),
            content TEXT NOT NULL DEFAULT '',
            image_path TEXT,
            category TEXT NOT NULL DEFAULT 'unclassified',
            short_title TEXT NOT NULL DEFAULT '',
            summary TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            pos_x REAL,
            pos_y REAL
        )
        """
    )
    conn.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_items_category
        ON items (category)
        """
    )
    conn.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_items_created_at
        ON items (created_at DESC)
        """
    )


def _migrate_position_columns(conn: sqlite3.Connection) -> None:
    """Safely add nullable `pos_x` and `pos_y` columns for existing databases."""
    table_info = conn.execute("PRAGMA table_info(items)").fetchall()
    if not table_info:
        return

    columns = {row["name"] for row in table_info}
    if "pos_x" not in columns:
        conn.execute("ALTER TABLE items ADD COLUMN pos_x REAL")
    if "pos_y" not in columns:
        conn.execute("ALTER TABLE items ADD COLUMN pos_y REAL")


def _migrate_legacy_spanish_schema(conn: sqlite3.Connection) -> None:
    """Migrate legacy Spanish column/value names if an older `items` table exists."""
    table_info = conn.execute("PRAGMA table_info(items)").fetchall()
    if not table_info:
        return

    columns = {row["name"] for row in table_info}
    if "type" in columns:
        # Already migrated to the English schema.
        return

    if "tipo" not in columns:
        return

    old_rows = conn.execute("SELECT * FROM items ORDER BY id ASC").fetchall()
    conn.execute("ALTER TABLE items RENAME TO items_legacy")
    _create_items_table(conn)

    for row in old_rows:
        item_type = _LEGACY_TYPE_MAP.get(row["tipo"], "text")
        category = _LEGACY_CATEGORY_MAP.get(row["categoria"], "unclassified")
        conn.execute(
            """
            INSERT INTO items (
                id,
                type,
                content,
                image_path,
                category,
                short_title,
                summary,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                row["id"],
                item_type,
                row["contenido"],
                row["ruta_imagen"],
                category,
                row["titulo_corto"],
                row["resumen"],
                row["fecha_creacion"],
            ),
        )

    conn.execute("DROP TABLE items_legacy")


def init_db(db_path: Path | str = DB_PATH) -> None:
    """Create required folders and initialize (or migrate) the `items` table."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

    with _get_connection(db_path) as conn:
        _migrate_legacy_spanish_schema(conn)
        _create_items_table(conn)
        _migrate_position_columns(conn)
        conn.commit()


def insert_item(
    item_type: str,
    content: str,
    category: str,
    short_title: str,
    summary: str,
    image_path: str | None = None,
    db_path: Path | str = DB_PATH,
) -> int:
    """Insert a new item into the database and return its `id`."""
    if item_type not in VALID_TYPES:
        raise ValueError(
            f"Invalid type '{item_type}'. Allowed values: {sorted(VALID_TYPES)}"
        )

    created_at = datetime.now().isoformat(timespec="seconds")

    with _get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO items (
                type,
                content,
                image_path,
                category,
                short_title,
                summary,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item_type,
                content,
                image_path,
                category,
                short_title,
                summary,
                created_at,
            ),
        )
        conn.commit()
        return int(cursor.lastrowid)


def get_item_by_id(
    item_id: int,
    db_path: Path | str = DB_PATH,
) -> dict[str, Any] | None:
    """Fetch a single item by `id`, or `None` if it does not exist."""
    with _get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM items WHERE id = ?",
            (item_id,),
        ).fetchone()
        return dict(row) if row is not None else None


def update_item_category(
    item_id: int,
    category: str,
    db_path: Path | str = DB_PATH,
) -> bool:
    """Update an item's category by `id`. Returns `True` if a row changed."""
    with _get_connection(db_path) as conn:
        cursor = conn.execute(
            "UPDATE items SET category = ? WHERE id = ?",
            (category, item_id),
        )
        conn.commit()
        return cursor.rowcount > 0


def update_item_position(
    item_id: int,
    pos_x: float,
    pos_y: float,
    db_path: Path | str = DB_PATH,
) -> bool:
    """Persist a board card's `(pos_x, pos_y)` coordinates by `id`."""
    if not (math.isfinite(pos_x) and math.isfinite(pos_y)):
        raise ValueError("Coordinates must be finite numbers.")

    with _get_connection(db_path) as conn:
        cursor = conn.execute(
            "UPDATE items SET pos_x = ?, pos_y = ? WHERE id = ?",
            (round(float(pos_x), 2), round(float(pos_y), 2), item_id),
        )
        conn.commit()
        return cursor.rowcount > 0


def update_items_positions_batch(
    positions: list[tuple[int, float, float]],
    db_path: Path | str = DB_PATH,
) -> int:
    """Persist multiple board card coordinates in a single transaction."""
    cleaned: list[tuple[float, float, int]] = []
    for item_id, pos_x, pos_y in positions:
        if not (math.isfinite(pos_x) and math.isfinite(pos_y)):
            raise ValueError(f"Coordinates for item {item_id} must be finite numbers.")
        cleaned.append((round(float(pos_x), 2), round(float(pos_y), 2), int(item_id)))

    if not cleaned:
        return 0

    with _get_connection(db_path) as conn:
        cursor = conn.executemany(
            "UPDATE items SET pos_x = ?, pos_y = ? WHERE id = ?",
            cleaned,
        )
        conn.commit()
        return cursor.rowcount


def update_item_fields(
    item_id: int,
    category: str | None = None,
    pos_x: float | None = None,
    pos_y: float | None = None,
    db_path: Path | str = DB_PATH,
) -> bool:
    """Update an item's category and/or spatial coordinates atomically."""
    assignments: list[str] = []
    params: list[Any] = []

    if category is not None:
        assignments.append("category = ?")
        params.append(category)

    if pos_x is not None or pos_y is not None:
        if pos_x is None or pos_y is None:
            raise ValueError("Both pos_x and pos_y must be provided together.")
        if not (math.isfinite(pos_x) and math.isfinite(pos_y)):
            raise ValueError("Coordinates must be finite numbers.")
        assignments.append("pos_x = ?")
        params.append(round(float(pos_x), 2))
        assignments.append("pos_y = ?")
        params.append(round(float(pos_y), 2))

    if not assignments:
        return False

    params.append(item_id)
    sql = f"UPDATE items SET {', '.join(assignments)} WHERE id = ?"

    with _get_connection(db_path) as conn:
        cursor = conn.execute(sql, params)
        conn.commit()
        return cursor.rowcount > 0


def _build_filter_clause(
    category: str | None = None,
    search: str | None = None,
) -> tuple[str, list[Any]]:
    """Build a reusable SQL WHERE clause and parameter list."""
    conditions: list[str] = []
    params: list[Any] = []

    if category:
        conditions.append("category = ?")
        params.append(category)

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        conditions.append(
            "(content LIKE ? OR short_title LIKE ? OR summary LIKE ?)"
        )
        params.extend([pattern, pattern, pattern])

    if not conditions:
        return "", params

    return " WHERE " + " AND ".join(conditions), params


def list_items(
    category: str | None = None,
    search: str | None = None,
    limit: int | None = None,
    offset: int = 0,
    db_path: Path | str = DB_PATH,
) -> list[dict[str, Any]]:
    """List items ordered from newest to oldest.

    Supports optional filtering by `category`, keyword `search` (matching
    `content`, `short_title`, and `summary` in either English or Spanish),
    and optional `limit`/`offset` pagination.
    """
    where_sql, params = _build_filter_clause(category=category, search=search)
    query = f"SELECT * FROM items{where_sql} ORDER BY id DESC"

    if limit is not None:
        query += " LIMIT ? OFFSET ?"
        params.extend([limit, max(0, offset)])

    with _get_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]


def count_items(
    category: str | None = None,
    search: str | None = None,
    db_path: Path | str = DB_PATH,
) -> int:
    """Count items matching the optional `category` and `search` filters."""
    where_sql, params = _build_filter_clause(category=category, search=search)
    query = f"SELECT COUNT(*) FROM items{where_sql}"

    with _get_connection(db_path) as conn:
        row = conn.execute(query, params).fetchone()
        return int(row[0]) if row else 0


def get_category_counts(db_path: Path | str = DB_PATH) -> dict[str, int]:
    """Return a dict mapping every known category to its stored item count."""
    counts = {cat: 0 for cat in VALID_CATEGORIES}

    with _get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT category, COUNT(*) AS total FROM items GROUP BY category"
        ).fetchall()
        for row in rows:
            cat = row["category"]
            counts[cat] = int(row["total"])

    return counts


def delete_item(
    item_id: int,
    db_path: Path | str = DB_PATH,
) -> bool:
    """Delete an item by `id`. Returns `True` if it existed and was removed."""
    with _get_connection(db_path) as conn:
        cursor = conn.execute(
            "DELETE FROM items WHERE id = ?",
            (item_id,),
        )
        conn.commit()
        return cursor.rowcount > 0
