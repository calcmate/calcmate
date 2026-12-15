@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

set "FASTAPI_PORT=8000"
set "REACT_PORT=5173"
set "PY_EXE=.venv\Scripts\python.exe"

echo ============================================
echo   CalcMate Dashboard Launcher
echo ============================================
echo.

REM -- Pre-flight checks --------------------------------------------------
if not exist "%PY_EXE%" (
    echo CalcMate Dashboard failed to start.
    echo.
    echo .venv\Scripts\python.exe was not found.
    echo Please check the project environment.
    echo.
    echo Press any key to exit.
    pause >nul
    exit /b 1
)

if not exist "frontend" (
    echo CalcMate Dashboard failed to start.
    echo.
    echo The frontend folder was not found.
    echo Please check the project environment.
    echo.
    echo Press any key to exit.
    pause >nul
    exit /b 1
)

where npm >nul 2>nul
if errorlevel 1 (
    echo CalcMate Dashboard failed to start.
    echo.
    echo npm was not found. Please check your Node.js installation.
    echo.
    echo Press any key to exit.
    pause >nul
    exit /b 1
)

REM -- Avoid duplicate FastAPI (8000) --------------------------------------
set "SKIP_FASTAPI=0"
netstat -ano | findstr /r /c:":%FASTAPI_PORT% .*LISTENING" >nul 2>nul
if not errorlevel 1 (
    set "HEALTH_CODE="
    for /f %%A in ('curl.exe -s -o nul -w "%%{http_code}" --max-time 2 http://127.0.0.1:%FASTAPI_PORT%/api/health 2^>nul') do set "HEALTH_CODE=%%A"
    if "!HEALTH_CODE!"=="200" (
        echo [INFO] FastAPI is already running on port %FASTAPI_PORT%. Skipping restart.
        set "SKIP_FASTAPI=1"
    ) else (
        echo [WARN] Port %FASTAPI_PORT% is in use but does not look like the CalcMate FastAPI server.
        echo        Please check what else is using this port.
        echo        FastAPI will not be started, and the existing process will not be closed.
        set "SKIP_FASTAPI=1"
    )
)

if "!SKIP_FASTAPI!"=="0" (
    echo [INFO] Starting FastAPI server...
    REM CALCMATE_WP_TARGET: passed to the FastAPI process only (read by worker_manager only). Not global, not React.
    set "CALCMATE_WP_TARGET=production"
    start "CalcMate FastAPI" cmd /k %PY_EXE% -m uvicorn api.main:app --host 127.0.0.1 --port %FASTAPI_PORT%
    set "CALCMATE_WP_TARGET="
)

REM -- Avoid duplicate React/Vite (5173) ------------------------------------
set "SKIP_REACT=0"
netstat -ano | findstr /r /c:":%REACT_PORT% .*LISTENING" >nul 2>nul
if not errorlevel 1 (
    set "VITE_HEALTH_CODE="
    for /f %%A in ('curl.exe -s -o nul -w "%%{http_code}" --max-time 2 http://127.0.0.1:%REACT_PORT%/ 2^>nul') do set "VITE_HEALTH_CODE=%%A"
    if "!VITE_HEALTH_CODE!"=="200" (
        echo [INFO] React dev server confirmed on 127.0.0.1:%REACT_PORT%. Skipping restart.
        set "SKIP_REACT=1"
    ) else (
        echo [WARN] Port %REACT_PORT% is in use but not responding on 127.0.0.1.
        echo        This may be a different process or Vite bound to IPv6 only.
        echo        React dev server will not be started automatically to avoid conflicts.
        echo        Please check the existing process manually if needed.
        set "SKIP_REACT=1"
    )
)

if "!SKIP_REACT!"=="0" (
    echo [INFO] Starting React dev server...
    start "CalcMate React" cmd /k npm run dev --prefix frontend -- --host 127.0.0.1 --port %REACT_PORT%
)

REM -- Wait for FastAPI to become ready (simple polling, ~20s max) ---------
echo.
echo Waiting for the servers to become ready...
set "READY=0"
for /l %%i in (1,1,20) do (
    if "!READY!"=="0" (
        set "POLL_CODE="
        for /f %%A in ('curl.exe -s -o nul -w "%%{http_code}" --max-time 1 http://127.0.0.1:%FASTAPI_PORT%/api/health 2^>nul') do set "POLL_CODE=%%A"
        if "!POLL_CODE!"=="200" (
            set "READY=1"
        ) else (
            timeout /t 1 /nobreak >nul
        )
    )
)

if "!READY!"=="0" (
    echo [WARN] Could not confirm the FastAPI server is ready. Please check the CalcMate FastAPI window for errors.
)

REM React/Vite: no dedicated readiness check, just a short extra wait.
timeout /t 2 /nobreak >nul

REM -- Open the browser -----------------------------------------------------
echo.
echo Opening Dashboard in your browser...
start "" "http://127.0.0.1:%REACT_PORT%"

echo.
echo ============================================
echo   CalcMate Dashboard is running.
echo   You can close this window; the servers keep running.
echo ============================================
echo.
echo Press any key to close this window.
pause >nul
exit /b 0
