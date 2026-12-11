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

Create your local configuration files from the committed examples:

```cmd
copy backend\.env.example backend\.env
copy frontend\.env.example frontend\.env.local
```

Backend configuration is loaded from `backend/.env`. The local database is the MariaDB container from `docker-compose.yml`, published on host port **3307**:

```env
DATABASE_URL=mariadb://restaurant_app:mariadb1234@127.0.0.1:3307/restaurant_db
```

Port 3307 is used because this machine also runs a Windows service called `MariaDB` on port 3306. That database is **not** used by the project. To use another port, set `MARIADB_HOST_PORT` before running `docker compose` and change `DATABASE_URL` to match.

The frontend reads `NEXT_PUBLIC_API_BASE_URL` from `frontend/.env.local` (default `http://localhost:8000`). The home page at `http://localhost:3000` shows whether it can reach the backend and the database.

Use a different password and secret configuration outside local development.
