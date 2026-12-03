# Database Module

## Database engine

The backend uses MariaDB through SQLAlchemy's asynchronous `asyncmy` driver.

Example connection string:

```env
DATABASE_URL=mariadb://restaurant_app:mariadb1234@127.0.0.1:3306/restaurant_db
```

The application normalizes `mariadb://` and `mysql://` URLs to the async SQLAlchemy driver.

Do not commit real credentials to source control.

## Current schema

| Table | Created by | Purpose |
| --- | --- | --- |
| `orders` | `0001_create_orders` | Order records and status workflow |
| `users` | `a781f6871e2f_create_users_table` | Customer/admin accounts |
| `alembic_version` | Alembic | Tracks applied migrations |

## Planned schema

These tables are requested but are not yet represented by migrations:

- `categories`
- `menu_items`
- `carts`
- `cart_items`
- `order_items`
- `payments`

## Migration commands

Apply all migrations:

```cmd
cd /d D:\Project\proquro\order_management_assistant\backend
.venv\Scripts\python.exe -m alembic upgrade head
```

Show the current revision:

```cmd
.venv\Scripts\python.exe -m alembic current
```

Create a new revision:

```cmd
.venv\Scripts\python.exe -m alembic revision -m "describe schema change"
```

## Migration rules

- Every schema change must be represented by an Alembic revision.
- Every revision must implement both `upgrade()` and `downgrade()`.
- Foreign-key column types must match the referenced column type.
- Never store plain-text passwords; store only secure password hashes.
