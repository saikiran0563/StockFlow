# Architecture and data model

[Back to README](../README.md)

StockFlow uses a three-tier architecture: the presentation layer (React), application layer (FastAPI) and persistence layer (SQLAlchemy with PostgreSQL or SQLite). The frontend does not connect to the database directly.

```mermaid
flowchart TD
    UI[React pages and forms] --> API[Typed API client]
    API -->|HTTP and JSON| Routes[FastAPI routes]
    Routes --> Auth[JWT validation and session lookup]
    Auth --> Roles[Role authorization]
    Roles --> Schema[Pydantic validated request]
    Schema --> Logic[Business services]
    Logic --> ORM[SQLAlchemy transaction]
    ORM --> DB[(Database)]
```

This is a conceptual processing diagram, not a strict ordering guarantee for FastAPI dependency resolution.

## Source map

| File | Responsibility |
| --- | --- |
| [main.py](../backend/app/main.py) | REST routes, permissions, reports, middleware |
| [models.py](../backend/app/models.py) | Tables, foreign keys and constraints |
| [schemas.py](../backend/app/schemas.py) | Request validation |
| [services.py](../backend/app/services.py) | Atomic inventory updates and order transitions |
| [security.py](../backend/app/security.py) | Password hashing, JWT and session validation |
| [config.py](../backend/app/config.py) | Environment-dependent safety settings |
| [rate_limit.py](../backend/app/rate_limit.py) | Bounded in-memory login throttle |
| [db.py](../backend/app/db.py) | Engine and database session lifecycle |
| [alembic/versions](../backend/alembic/versions) | Schema migrations (0001 and 0002) |
| [api.ts](../frontend/src/api.ts) | Typed HTTP client and in-memory bearer token |
| [main.tsx](../frontend/src/main.tsx) | UI, workflow forms and role-based navigation |

## Entity relationship diagram

The 11 application tables are shown below; Alembic also maintains its version table.

```mermaid
erDiagram
    users ||--o{ orders : creates
    users ||--o{ auth_sessions : authenticates
    users ||--o{ audit : performs
    users ||--o{ movements : records
    customers ||--o{ orders : places
    warehouses ||--o{ orders : fulfils
    orders ||--|{ order_items : contains
    products ||--o{ order_items : priced_as
    products ||--o{ balances : tracks
    warehouses ||--o{ balances : stores
    products ||--o{ movements : affects
    warehouses ||--o{ movements : located_at
    orders o|--o{ movements : references
    suppliers o|--o{ movements : supplies
    balances {
        int product_id PK,FK
        int warehouse_id PK,FK
        int on_hand
        int reserved
    }
    orders {
        int id PK
        int customer_id FK
        int warehouse_id FK
        int created_by FK
        string status
    }
    order_items {
        int id PK
        int order_id FK
        int product_id FK
        int quantity
        int price_paise
    }
    auth_sessions {
        string id PK
        int user_id FK
        bigint expires_at
    }
```

## Stock consistency and transactions

Available quantity equals on-hand minus reserved. The composite primary key on balances identifies a product at a specific warehouse; CHECK constraints require non-negative physical and reserved quantities, with reserved no greater than on-hand. The business service uses a conditional SQL UPDATE instead of a stale read-modify-write, and a conditional order-state transition. Product IDs are processed in a consistent order for multi-line transactions. Stock changes, order changes and movement/audit records commit together or roll back together on failure. Order-time prices are stored as integer paise.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> CONFIRMED: reserve
    DRAFT --> CANCELLED
    CONFIRMED --> SHIPPED: deduct and release
    CONFIRMED --> CANCELLED: release
    SHIPPED --> [*]
    CANCELLED --> [*]
```

The ledger is append-only at the API level; it is not tamper-proof against privileged database administrators. PostgreSQL concurrent reservation is tested in CI. SQLite may return a busy error under competing writes; refresh before retrying.

## Session lifecycle

A successful login generates a one-hour signed bearer token and database session. Each authenticated request validates the token and looks up the active user and session. Logout revokes only the current session. Password changes and non-admin account status changes revoke affected sessions. The frontend keeps tokens in memory rather than persistent browser storage, so reloading requires login.

## Production boundary

Single company; no tenant or warehouse-level access isolation. Production settings are implemented but not deployed. See [security policy](../SECURITY.md) and [setup notes](setup.md).
