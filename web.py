"""Local web server (FastAPI + uvicorn) for Marie's smart inbox."""

from __future__ import annotations

import logging
import math
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import marie_quotes as mq
from database import (
    BASE_DIR,
    UPLOADS_DIR,
    VALID_CATEGORIES,
    delete_item,
    get_item_by_id,
    init_db,
    list_items,
    update_item_fields,
    update_item_position,
    update_items_positions_batch,
)

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

TEMPLATES_DIR = BASE_DIR / "templates"
INDEX_FILE = TEMPLATES_DIR / "index.html"
ALLOWED_CATEGORIES = set(VALID_CATEGORIES)


_COORD_LIMIT = 1_000_000.0


def _validate_coord(value: float, name: str) -> float:
    """Validate that a canvas coordinate is a finite number within safe bounds."""
    if not math.isfinite(value) or abs(value) > _COORD_LIMIT:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid coordinate '{name}'. Must be a finite number within ±{int(_COORD_LIMIT)}.",
        )
    return float(value)


class ItemUpdateRequest(BaseModel):
    """JSON body expected to change an item's category and/or board coordinates."""

    category: str | None = Field(default=None, min_length=1, description="New category for the item.")
    pos_x: float | None = Field(default=None, description="Optional horizontal canvas position.")
    pos_y: float | None = Field(default=None, description="Optional vertical canvas position.")


class PositionUpdateRequest(BaseModel):
    """JSON body expected to persist a single card's board position."""

    pos_x: float = Field(..., description="Horizontal canvas coordinate.")
    pos_y: float = Field(..., description="Vertical canvas coordinate.")


class BatchPositionEntry(BaseModel):
    """Single item coordinate entry for batch board auto-arrange persistence."""

    id: int = Field(..., ge=1, description="Item ID.")
    pos_x: float = Field(..., description="Horizontal canvas coordinate.")
    pos_y: float = Field(..., description="Vertical canvas coordinate.")


class BatchPositionsRequest(BaseModel):
    """JSON body expected to persist coordinates for multiple cards at once."""

    positions: list[BatchPositionEntry] = Field(..., max_length=5000)


def _safe_upload_url(image_path: str | None) -> str | None:
    """Safely convert `image_path` into a public URL under `/uploads/`."""
    if not image_path:
        return None

    uploads_root = UPLOADS_DIR.resolve()
    raw_path = Path(image_path)

    try:
        rel_path = raw_path.resolve().relative_to(uploads_root)
        return f"/uploads/{rel_path.as_posix()}"
    except ValueError:
        # Compatibility if the project folder moved after the DB row was saved.
        candidate = (uploads_root / raw_path.name).resolve()
        if candidate.is_file() and candidate.parent == uploads_root:
            return f"/uploads/{raw_path.name}"
        return None


def _remove_upload_file_if_exists(image_path: str | None) -> None:
    """Delete the associated image file inside `data/uploads/` if present."""
    if not image_path:
        return

    uploads_root = UPLOADS_DIR.resolve()
    raw_path = Path(image_path)

    candidate = raw_path.resolve()
    try:
        candidate.relative_to(uploads_root)
    except ValueError:
        candidate = (uploads_root / raw_path.name).resolve()
        try:
            candidate.relative_to(uploads_root)
        except ValueError:
            logger.warning("Skipped deletion outside uploads directory: %s", image_path)
            return

    if candidate.is_file():
        try:
            candidate.unlink()
        except OSError as exc:
            logger.warning("Could not remove image file %s: %s", candidate, exc)


def _serialize_item(item: dict[str, Any]) -> dict[str, Any]:
    """Return a SQLite item enriched with its public image URL."""
    return {
        **item,
        "image_url": _safe_upload_url(item.get("image_path")),
    }


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize the database and upload directories on server startup."""
    init_db()
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    logger.info("Web server ready. Serving uploads from: %s", UPLOADS_DIR)
    yield


# Ensure the uploads directory exists before mounting StaticFiles.
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="Marie's Archive — Smart Inbox",
    description="Local web interface for managing notes, links, and images captured via Telegram.",
    lifespan=lifespan,
)

app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")


@app.get("/", include_in_schema=False)
def read_index() -> FileResponse:
    """Serve the main web interface."""
    if not INDEX_FILE.is_file():
        raise HTTPException(
            status_code=500,
            detail="Could not find templates/index.html.",
        )
    return FileResponse(INDEX_FILE)


@app.get("/api/quote")
def api_random_quote() -> dict[str, str]:
    """Return a random Marie quote for the web header."""
    return {"quote": mq.pick_quote()}


@app.get("/api/items")
def api_list_items(
    category: str | None = Query(default=None, description="Optional category filter."),
    q: str | None = Query(default=None, description="Search title, content, or summary (EN/ES)."),
) -> list[dict[str, Any]]:
    """List items ordered from newest to oldest."""
    clean_category = category.strip().lower() if category else None
    if clean_category in ("", "all"):
        clean_category = None

    if clean_category is not None and clean_category not in ALLOWED_CATEGORIES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid category: '{clean_category}'.",
        )

    items = list_items(category=clean_category, search=q)
    return [_serialize_item(item) for item in items]


@app.patch("/api/items/positions")
def api_update_items_positions(
    payload: BatchPositionsRequest,
) -> dict[str, Any]:
    """Persist coordinates for multiple board cards in a single transaction."""
    cleaned: list[tuple[int, float, float]] = [
        (
            entry.id,
            _validate_coord(entry.pos_x, "pos_x"),
            _validate_coord(entry.pos_y, "pos_y"),
        )
        for entry in payload.positions
    ]
    updated_count = update_items_positions_batch(cleaned)
    return {"updated": updated_count}


@app.patch("/api/items/{item_id}/position")
def api_update_item_position(
    item_id: int,
    payload: PositionUpdateRequest,
) -> dict[str, Any]:
    """Persist a single item's `(pos_x, pos_y)` coordinates on the board."""
    pos_x = _validate_coord(payload.pos_x, "pos_x")
    pos_y = _validate_coord(payload.pos_y, "pos_y")

    updated = update_item_position(item_id, pos_x, pos_y)
    if not updated:
        raise HTTPException(status_code=404, detail="Item not found.")

    item = get_item_by_id(item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Item not found.")

    return _serialize_item(item)


@app.patch("/api/items/{item_id}")
def api_update_item(
    item_id: int,
    payload: ItemUpdateRequest,
) -> dict[str, Any]:
    """Update the category and/or spatial coordinates of an existing item."""
    new_category: str | None = None
    if payload.category is not None:
        new_category = payload.category.strip().lower()
        if new_category not in ALLOWED_CATEGORIES:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Invalid category: '{new_category}'. "
                    f"Allowed: {', '.join(sorted(ALLOWED_CATEGORIES))}."
                ),
            )

    pos_x: float | None = None
    pos_y: float | None = None
    if payload.pos_x is not None or payload.pos_y is not None:
        if payload.pos_x is None or payload.pos_y is None:
            raise HTTPException(
                status_code=400,
                detail="Both pos_x and pos_y must be provided together.",
            )
        pos_x = _validate_coord(payload.pos_x, "pos_x")
        pos_y = _validate_coord(payload.pos_y, "pos_y")

    if new_category is None and pos_x is None:
        raise HTTPException(
            status_code=400,
            detail="Provide 'category' and/or both 'pos_x' and 'pos_y'.",
        )

    updated = update_item_fields(
        item_id,
        category=new_category,
        pos_x=pos_x,
        pos_y=pos_y,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Item not found.")

    item = get_item_by_id(item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Item not found.")

    return _serialize_item(item)


@app.delete("/api/items/{item_id}")
def api_delete_item(item_id: int) -> dict[str, Any]:
    """Delete an item from the database and remove its uploaded image if present."""
    item = get_item_by_id(item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Item not found.")

    deleted = delete_item(item_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Item not found.")

    _remove_upload_file_if_exists(item.get("image_path"))
    return {"deleted": True, "id": item_id}


if __name__ == "__main__":
    host = os.getenv("WEB_HOST", "0.0.0.0")
    port = int(os.getenv("WEB_PORT", "8000"))
    uvicorn.run("web:app", host=host, port=port)
