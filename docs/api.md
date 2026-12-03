# API Module

## Base URL

Local backend:

```text
http://127.0.0.1:8000
```

## Exposed endpoints

### `GET /health/live`

Checks whether the application process is running. It does not require a database query.

Response:

```json
{"status":"ok"}
```

### `GET /health/ready`

Checks whether the application can reach the configured MariaDB database.

Response when ready:

```json
{"status":"ok"}
```

Response when the database is unavailable:

```json
{
  "error": {
    "code": "service_unavailable",
    "message": "The database is not reachable."
  }
}
```

## Disabled routes

Swagger UI, ReDoc, OpenAPI JSON, and the orders API are currently disabled. The application intentionally exposes health endpoints only.

## Response and request conventions

- Requests use JSON where a request body is required.
- Errors use the common `error` envelope.
- Responses include an `X-Request-ID` header.
- Unsafe or missing request IDs are replaced with a generated ID.
