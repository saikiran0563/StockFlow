# API and role reference

[Back to README](../README.md)

Base URL in native development: http://127.0.0.1:8000. Interactive Swagger documentation: http://127.0.0.1:8000/docs. Production mode disables Swagger, ReDoc and OpenAPI endpoints.

All business endpoints require a valid bearer token. Login takes form-encoded `username` and `password`; other request bodies use JSON. Never paste actual credentials into examples or issue reports.

**Role abbreviations:** A = admin, M = manager, S = sales, W = warehouse, V = viewer. All = A, M, S, W, V.

| Method | Endpoint | Access |
| --- | --- | --- |
| GET | /health | Public |
| POST | /api/auth/login | Public |
| GET | /api/auth/me | All |
| POST | /api/auth/logout | All |
| POST | /api/auth/change-password | All |
| GET | /api/users | A |
| POST | /api/users | A |
| PUT | /api/users/{ident}/status | A (non-admin target only) |
| GET | /api/products | All |
| POST | /api/products | A, M |
| PUT | /api/products/{ident} | A, M |
| GET | /api/warehouses | All |
| POST | /api/warehouses | A, M |
| GET | /api/customers | All |
| POST | /api/customers | A, M, S |
| GET | /api/suppliers | All |
| POST | /api/suppliers | A, M |
| GET | /api/inventory | All |
| POST | /api/inventory/receipts | A, M, W |
| POST | /api/inventory/adjustments | A, M |
| GET | /api/movements | All |
| GET | /api/audit | A, M |
| GET | /api/orders | All |
| GET | /api/orders/{ident} | All |
| POST | /api/orders | A, M, S |
| POST | /api/orders/{ident}/confirm | A, M, S |
| POST | /api/orders/{ident}/ship | A, M, W |
| POST | /api/orders/{ident}/cancel | A, M, S |
| GET | /api/dashboard | All |
| GET | /api/reports/inventory.csv | All |

## Request examples

Order creation (use existing IDs from your own local demo database):

```json
{
  "customer_id": 1,
  "warehouse_id": 1,
  "items": [{"product_id": 1, "quantity": 7}]
}
```

Change password accepts `current_password` and `new_password` (12–128 characters for the new password). A successful change requires a fresh login. Staff status accepts `{"active": false}` or `{"active": true}`.

List endpoints generally accept `limit` (1–100) and `offset`; products support search, orders support status filtering and inventory supports warehouse filtering. Refer to the live development Swagger schema for complete validation details.

| Status | Meaning |
| --- | --- |
| 200 | Successful retrieval or action |
| 201 | Created resource |
| 401 | Invalid or missing authentication |
| 403 | Insufficient permission or incorrect current password |
| 404 | Resource not found |
| 409 | Stock conflict, invalid transition or duplicate record |
| 422 | Request validation failed |
| 429 | Production login limit reached |
| 503 | Database temporarily unavailable |

Permissions are enforced by backend dependencies. The frontend hides controls for convenience, not as the security boundary. All roles read company-wide operational data.
