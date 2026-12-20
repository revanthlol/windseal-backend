"""Deep gateway module unifying auth, bounded pagination, exact search counts, fetch, and idempotent writes.

Every v1 API module delegates across this single seam so invariants (role checks,
pagination caps, `or_filters` total accuracy, 404 errors, idempotency replay) live in one place.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from typing import Any

from windseal_core.utils.auth import require_roles
from windseal_core.utils.idempotency import execute_idempotent
from windseal_core.utils.pagination import paginated_envelope, parse_pagination


def query_page(
    doctype: str,
    *,
    roles: Iterable[str],
    fields: Sequence[str],
    page: int | str | None = 1,
    page_size: int | str | None = 25,
    filters: dict[str, Any] | None = None,
    search: str | None = None,
    search_fields: Sequence[str] = (),
    order_by: str = "modified desc",
) -> dict[str, Any]:
    """Authorize, paginate safely, count accurately (including `or_filters`), and return envelope."""
    import frappe

    require_roles(roles)
    p, ps, offset = parse_pagination(page, page_size)
    resolved_filters = dict(filters or {})

    or_filters = None
    if search and search.strip() and search_fields:
        like = f"%{search.strip()}%"
        or_filters = [[f, "like", like] for f in search_fields]

    if or_filters:
        # frappe.db.count ignores or_filters; use pluck='name' so meta.total stays exact.
        total = len(
            frappe.get_all(
                doctype,
                filters=resolved_filters,
                or_filters=or_filters,
                pluck="name",
                limit_page_length=0,
            )
        )
    else:
        total = frappe.db.count(doctype, filters=resolved_filters)

    rows = frappe.get_all(
        doctype,
        filters=resolved_filters,
        or_filters=or_filters,
        fields=list(fields),
        order_by=order_by,
        start=offset,
        page_length=ps,
    )
    return paginated_envelope(rows, total, p, ps)


def fetch_doc(doctype: str, name: str, *, roles: Iterable[str]) -> dict[str, Any]:
    """Authorize and fetch a single DocType record, raising DoesNotExistError cleanly."""
    import frappe

    require_roles(roles)
    if not name or not frappe.db.exists(doctype, name):
        frappe.throw(f"{doctype} '{name}' not found.", frappe.DoesNotExistError)
    return frappe.get_doc(doctype, name).as_dict()


def mutate(
    *,
    roles: Iterable[str],
    endpoint: str,
    payload: Any,
    handler: Callable[[], dict[str, Any]],
    idempotency_key: str | None = None,
    method: str = "POST",
) -> dict[str, Any]:
    """Authorize and execute a write handler exactly once per idempotency key."""
    require_roles(roles)
    return execute_idempotent(
        endpoint=endpoint,
        payload=payload,
        handler=handler,
        idempotency_key=idempotency_key,
        method=method,
    )
