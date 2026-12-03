# Frontend Module

## Purpose

The frontend is a Next.js application using React, TypeScript, Tailwind CSS, and client-side form validation.

## Main modules

- `frontend/app` — Next.js layouts and login/signup routes.
- `frontend/components/auth` — authentication UI components.
- `frontend/components/ui` — shared form, icon, alert, and button components.
- `frontend/services/auth.ts` — authentication service boundary; currently contains demo integration behavior.
- `frontend/lib/schemas.ts` — form validation schemas.
- `frontend/lib/theme.ts` — theme configuration.
- `frontend/lib/use-form.ts` — form helper logic.

## Run the frontend

```cmd
cd /d D:\Project\proquro\order_management_assistant\frontend
npm install
npm run dev
```

The development server normally runs at:

```text
http://localhost:3000
```

## Current integration status

The frontend authentication service is still a demo boundary. It is not currently connected to a backend authentication API. The backend currently exposes health checks only.
