@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "PYTHONPATH=%CD%\src"
set "PROJECT_PYTHON=py -3"
if exist ".venv\Scripts\python.exe" goto use_venv
where py >nul 2>&1
if not errorlevel 1 goto run

set "PROJECT_PYTHON=python"
where python >nul 2>&1
if not errorlevel 1 goto run
echo Install Python 3.12 or newer for Windows, then reopen the terminal.
popd
exit /b 1

:use_venv
set PROJECT_PYTHON="%CD%\.venv\Scripts\python.exe"

:run
%PROJECT_PYTHON% -c "import sys; sys.exit(sys.version_info < (3, 12))"
if errorlevel 1 goto bad_version
if "%~1"=="" goto demo
%PROJECT_PYTHON% -m pramaan %*
goto finish

:demo
%PROJECT_PYTHON% -m pramaan examples\claims.json examples\sources.json
goto finish

:bad_version
echo Python 3.12 or newer is required.
popd
exit /b 1

:finish
set "PROJECT_STATUS=%ERRORLEVEL%"
popd
exit /b %PROJECT_STATUS%
