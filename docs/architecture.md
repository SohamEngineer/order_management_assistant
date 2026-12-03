# Architecture

## Purpose

This document describes the current application structure and the responsibility of each major module.

## System overview

```text
Browser
  |
  v
Next.js frontend (:3000)
  |
  v
FastAPI backend (:8000)
  |
  v
SQLAlchemy async session
  |
  v
MariaDB (restaurant_db)
```

## Repository layout

```text
backend/
  app/api/             HTTP routers and dependencies
  app/core/            settings, errors, logging, middleware
  app/db/              SQLAlchemy base and async database engine
  app/models/          SQLAlchemy domain models
  app/repositories/    Database query objects
  app/schemas/         Pydantic request/response schemas
  app/services/        Business logic and transaction boundaries
  migrations/          Alembic migration environment and revisions
  tests/               Backend tests
frontend/              Next.js application
docs/                  Project documentation
```

## Request flow

1. FastAPI receives an HTTP request.
2. CORS and request-context middleware run.
3. The route resolves dependencies from `app/api/deps.py`.
4. The service layer applies business rules.
5. The repository layer performs database operations.
6. Pydantic schemas serialize the response.
7. Request ID and access logging are returned/emitted.

## Runtime ownership

- `create_app()` owns application configuration and lifespan startup/shutdown.
- `Database` owns the SQLAlchemy async engine and session factory.
- Alembic owns database schema changes.
- Docker Compose owns the local MariaDB container.
