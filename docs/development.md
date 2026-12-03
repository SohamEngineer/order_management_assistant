# Development Guide

## Prerequisites

- Windows with Command Prompt or PowerShell
- Docker Desktop
- Python 3.12
- Node.js and npm
- Backend virtual environment at `backend\.venv`

## One-click startup

Double-click:

```text
run-dev.cmd
```

The launcher starts MariaDB, applies migrations, and opens backend and frontend terminals.

- Press `S` to stop both application services.
- Press `X` to stop services and close the launcher.

## Manual startup

Start MariaDB from the repository root:

```cmd
docker compose up -d --wait mariadb
```

Apply migrations:

```cmd
cd /d D:\Project\proquro\order_management_assistant\backend
.venv\Scripts\python.exe -m alembic upgrade head
```

Start the backend:

```cmd
.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --reload
```

Start the frontend in a second terminal:

```cmd
cd /d D:\Project\proquro\order_management_assistant\frontend
npm run dev
```

## Verification

```cmd
curl http://127.0.0.1:8000/health/live
curl http://127.0.0.1:8000/health/ready
```

## Environment

Backend configuration is loaded from `backend/.env`. The current local database configuration uses MariaDB:

```env
DATABASE_URL=mariadb://restaurant_app:mariadb1234@127.0.0.1:3306/restaurant_db
```

Use a different password and secret configuration outside local development.
