"""Bounded pagination helpers for list endpoints."""

from __future__ import annotations

from typing import Any

DEFAULT_PAGE_SIZE = 25
MAX_PAGE_SIZE = 100


def parse_pagination(
    page: int | str | None = 1,
    page_size: int | str | None = DEFAULT_PAGE_SIZE,
    max_page_size: int = MAX_PAGE_SIZE,
) -> tuple[int, int, int]:
    """Return `(page, page_size, offset)` clamped to safe bounds."""
    try:
        p = int(page or 1)
    except (TypeError, ValueError):
        p = 1
    try:
        ps = int(page_size or DEFAULT_PAGE_SIZE)
    except (TypeError, ValueError):
        ps = DEFAULT_PAGE_SIZE

    p = max(1, p)
    ps = max(1, min(ps, max_page_size))
    offset = (p - 1) * ps
    return p, ps, offset


def paginated_envelope(
    items: list[dict[str, Any]],
    total: int,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    """Standard paginated response envelope for v1 API endpoints."""
    total_pages = (total + page_size - 1) // page_size if page_size else 0
    return {
        "data": items,
        "meta": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": total_pages,
            "has_next": page < total_pages,
        },
    }
