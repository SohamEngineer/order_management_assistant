# Project Standards

## Documentation standard

Each module document should contain:

1. Purpose
2. Scope and current status
3. Module responsibilities
4. Configuration or commands
5. Limitations and follow-up work

Documents should describe the current repository state and include dates when behavior is likely to change.

## Python standard

- Target Python 3.12 or newer.
- Use async database operations.
- Keep HTTP parsing in routes, business rules in services, and database queries in repositories.
- Use Pydantic schemas at API boundaries.
- Run formatting, linting, type checking, and tests before merging.

## Database standard

- Use Alembic for schema changes.
- Use foreign keys for relationships.
- Add indexes for frequently filtered or joined columns.
- Store UTC timestamps.
- Store password hashes, never plain-text passwords.
- Keep development credentials out of committed files.

## API standard

- Use versioned API prefixes for feature routes, such as `/api/v1`.
- Keep health endpoints under `/health`.
- Return consistent error envelopes.
- Propagate `X-Request-ID` through responses and logs.

## Git standard

- Keep generated caches and local database files out of commits.
- Make one focused change per commit.
- Include migration files with the application changes that require them.
