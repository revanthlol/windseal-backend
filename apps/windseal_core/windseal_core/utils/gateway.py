"""Deep gateway module unifying auth, bounded pagination, exact search counts, fetch, and idempotent writes.

Every v1 API module delegates across this single seam so invariants (role checks,
pagination caps, `or_filters` total accuracy, branch/date filtering, 404 errors,
and idempotency replay) live in one place.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from windseal_core.utils.auth import require_roles
from windseal_core.utils.idempotency import execute_idempotent
from windseal_core.utils.pagination import paginated_envelope, parse_pagination


@dataclass(frozen=True)
class DocQuerySpec:
    """Declarative specification for querying an ERPNext/Windseal DocType safely."""

    doctype: str
    fields: Sequence[str]
    roles: Iterable[str]
    search_fields: Sequence[str] = ()
    date_field: str | None = None
    branch_field: str | None = None
    soft_delete_field: str | None = "tally_soft_deleted"
    order_by: str = "modified desc"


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


def list_by_spec(
    spec: DocQuerySpec,
    *,
    page: int | str | None = 1,
    page_size: int | str | None = 25,
    search: str | None = None,
    status: str | None = None,
    branch: str | None = None,
    from_date: str | None = None,
    to_date: str | None = None,
    extra_filters: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Query a DocType using a declarative `DocQuerySpec` with unified branch/date/status filters."""
    filters: dict[str, Any] = {}
    if spec.soft_delete_field:
        filters[spec.soft_delete_field] = 0
    if status:
        filters["status"] = status
    if branch and spec.branch_field:
        filters[spec.branch_field] = branch
    if spec.date_field:
        if from_date and to_date:
            filters[spec.date_field] = ["between", [from_date, to_date]]
        elif from_date:
            filters[spec.date_field] = [">=", from_date]
        elif to_date:
            filters[spec.date_field] = ["<=", to_date]
    if extra_filters:
        for k, v in extra_filters.items():
            if v is not None and v != "":
                filters[k] = v

    return query_page(
        spec.doctype,
        roles=spec.roles,
        fields=spec.fields,
        page=page,
        page_size=page_size,
        filters=filters,
        search=search,
        search_fields=spec.search_fields,
        order_by=spec.order_by,
    )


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


def upsert_doc(
    doctype: str,
    *,
    endpoint: str,
    roles: Iterable[str],
    docname: str | None,
    payload: dict[str, Any],
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Idempotently update an existing DocType or insert a new one."""
    import frappe

    def _run() -> dict[str, Any]:
        if docname and frappe.db.exists(doctype, docname):
            doc = frappe.get_doc(doctype, docname)
            doc.update(payload)
            doc.save()
            return {"name": doc.name, "action": "updated"}
        doc = frappe.get_doc(payload)
        doc.insert()
        return {"name": doc.name, "action": "created"}

    return mutate(
        roles=roles,
        endpoint=endpoint,
        payload={**payload, "name": docname},
        handler=_run,
        idempotency_key=idempotency_key,
    )


def create_doc(
    endpoint: str,
    payload: dict[str, Any],
    *,
    roles: Iterable[str],
    idempotency_key: str | None = None,
    extra_fields: Sequence[str] = ("status", "grand_total"),
) -> dict[str, Any]:
    """Idempotently insert a new DocType record and return `name` plus selected fields."""
    import frappe

    def _run() -> dict[str, Any]:
        doc = frappe.get_doc(payload)
        doc.insert()
        out: dict[str, Any] = {"name": doc.name}
        for field in extra_fields:
            out[field] = getattr(doc, field, None)
        return out

    return mutate(
        roles=roles,
        endpoint=endpoint,
        payload=payload,
        handler=_run,
        idempotency_key=idempotency_key,
    )
