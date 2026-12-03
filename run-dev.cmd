@echo off
setlocal

set "ROOT=%~dp0"
set "BACKEND=%ROOT%backend"
set "FRONTEND=%ROOT%frontend"

if not exist "%BACKEND%\.venv\Scripts\python.exe" (
    echo Backend virtual environment was not found:
    echo %BACKEND%\.venv
    pause
    exit /b 1
)

if not exist "%FRONTEND%\node_modules" (
    echo Frontend dependencies were not found. Run npm install in the frontend folder first.
    pause
    exit /b 1
)

echo Starting local MariaDB...
docker compose up -d --wait mariadb
if errorlevel 1 (
    echo Could not start MariaDB. Make sure Docker Desktop is running.
    pause
    exit /b 1
)

echo Applying database migrations...
pushd "%BACKEND%"
.venv\Scripts\python.exe -m alembic upgrade head
if errorlevel 1 (
    popd
    echo Database migration failed.
    pause
    exit /b 1
)
popd

echo Starting backend and frontend...
start "Order Backend" /D "%BACKEND%" cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --reload"
start "Order Frontend" /D "%FRONTEND%" cmd /k "npm run dev"

echo.
echo Services started.
echo Press S to stop both services.
echo Press X to stop both services and close this launcher.
echo.

:menu
choice /c SX /n /m "Choose S or X: "
if errorlevel 2 goto close
if errorlevel 1 goto stop
goto menu

:stop
echo Stopping backend and frontend...
taskkill /FI "WINDOWTITLE eq Order Backend" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq Order Frontend" /T /F >nul 2>&1
echo Both services stopped.
echo Press X to close this launcher.

:wait_close
choice /c X /n /m "Press X: "
goto close

:close
taskkill /FI "WINDOWTITLE eq Order Backend" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq Order Frontend" /T /F >nul 2>&1
exit /b 0
