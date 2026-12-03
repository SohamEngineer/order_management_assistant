# Backend Module

## Purpose

The backend is a Python 3.12 FastAPI application using asynchronous SQLAlchemy and MariaDB.

## Entry point

File: `backend/app/main.py`

The application is created through the `create_app()` factory.

Run it with:

```cmd
.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --reload
```

## Modules

### `app/api`

Defines FastAPI routers and dependency injection. The only registered feature router is the health router. The orders router is currently not registered.

### `app/core`

- `config.py` — environment-backed settings and production validation.
- `errors.py` — common error envelope and exception handlers.
- `logging.py` — console/JSON logging and request ID context.
- `middleware.py` — request ID propagation, access logging, and unexpected-error handling.

### `app/db`

- `base.py` — declarative base, UTC timestamps, and metadata naming conventions.
- `session.py` — async SQLAlchemy engine and session factory.

### `app/models`

Contains the current SQLAlchemy `Order` model and order status workflow. The `users` table currently exists through migration but does not yet have a corresponding application model.

### `app/repositories`

Contains database query objects. The current repository implementation is for orders.

### `app/services`

Contains business logic and transaction boundaries. The current service implementation is for orders.

### `app/schemas`

Contains Pydantic request and response schemas. Current schemas include common pagination and order schemas.

## Current limitations

- No authentication or user API is implemented.
- No category, menu, cart, payment, or order-item application modules are implemented.
- The orders domain code is not exposed through HTTP routes.
