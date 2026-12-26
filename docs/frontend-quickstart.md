# Frontend Integration Quickstart

The frontend is a separate project that talks to `windseal_core` over HTTPS. Full contract: [api/openapi.yaml](api/openapi.yaml).

## 1. Auth & Next.js BFF Proxy

For browser dashboards (`windseal-dashboard`), authenticate users via `POST /api/method/windseal_core.api.v1.auth.login` inside a server-side proxy (forwarding the `sid` HttpOnly cookie) rather than shipping raw API secrets in client bundles. Server-to-server callers can also use Frappe token auth:

```http
Authorization: token <api_key>:<api_secret>
Content-Type: application/json
```

(Public endpoints: `health.ping`, `catalog.submit_enquiry`, `auth.login`, `auth.logout`.)

## 2. Idempotency on writes

Every `POST` endpoint requires an `Idempotency-Key` header (UUID v4 per user action). Retrying the same key returns the cached response with `_idempotent_replay: true`; reusing it with a different body returns a validation error.

## 3. Standard response envelope

Frappe wraps RPC responses in `{ "message": ... }`. All paginated Windseal list endpoints return:

```json
{
  "message": {
    "data": [ /* rows */ ],
    "meta": {
      "page": 1,
      "page_size": 25,
      "total": 42,
      "total_pages": 2,
      "has_next": true
    }
  }
}
```

## 4. Minimal TypeScript helper

```ts
export async function windsealFetch<T>(
  baseUrl: string,
  token: string,
  methodPath: string,
  options?: { method?: "GET" | "POST"; query?: Record<string, string | number>; body?: unknown; idempotencyKey?: string }
): Promise<T> {
  const url = new URL(`/api/method/${methodPath}`, baseUrl);
  Object.entries(options?.query ?? {}).forEach(([k, v]) => url.searchParams.set(k, String(v)));

  const headers: Record<string, string> = {
    Authorization: `token ${token}`,
    "Content-Type": "application/json",
  };
  if (options?.method === "POST") {
    headers["Idempotency-Key"] = options.idempotencyKey ?? crypto.randomUUID();
  }

  const res = await fetch(url, {
    method: options?.method ?? "GET",
    headers,
    body: options?.body ? JSON.stringify(options.body) : undefined,
  });
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
  const json = await res.json();
  return json.message as T;
}
```

## 5. Seed demo data on staging

Once the ERPNext site is running:

```bash
bench --site <site> execute windseal_core.demo.seed_demo_data
```

This creates sample Customers, Suppliers, Leads, Tally mappings, a completed sync batch, and a reconciliation report so UI screens have realistic data immediately.
