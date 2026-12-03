# Order Management Assistant Documentation

## Document status

- **Project:** Order Management Assistant
- **Documentation version:** 1.0
- **Last reviewed:** 2026-12-03
- **Source of truth:** The source code and Alembic migrations in this repository

## Contents

| Document | Description |
| --- | --- |
| [Architecture](architecture.md) | System components and runtime flow |
| [Backend](backend.md) | FastAPI modules and current backend behavior |
| [Database](database.md) | MariaDB configuration, tables, and migrations |
| [API](api.md) | Currently exposed HTTP endpoints |
| [Frontend](frontend.md) | Next.js frontend modules and run commands |
| [Development](development.md) | Local setup, startup, migrations, and verification |
| [Standards](standards.md) | Project conventions for code, database, and documentation |

## Current product scope

The backend currently exposes health checks only. The database currently contains the `orders` and `users` tables through Alembic migrations. Order-domain code remains in the repository, but the orders router is not registered.

The following planned tables are not yet part of the migrations: `categories`, `menu_items`, `carts`, `cart_items`, `order_items`, and `payments`.
