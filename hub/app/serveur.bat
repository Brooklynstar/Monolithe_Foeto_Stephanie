@echo off
rem SPDX-License-Identifier: CC-BY-NC-SA-4.0
setlocal EnableExtensions DisableDelayedExpansion
set "APP=%~dp0"
set "PY="
rem Lancer uniquement un Python deja installe, y compris avec le Python install manager.
set "PYTHON_MANAGER_AUTOMATIC_INSTALL=false"
set "PYLAUNCHER_ALLOW_INSTALL="

call :essayer "%APP%.venv-windows\Scripts\python.exe"
call :essayer "%APP%python\python.exe"
for /d %%D in ("%APP%WPy*") do (
  for /d %%P in ("%%~fD\python-*") do call :essayer "%%~fP\python.exe"
)
if not defined PY for /f "delims=" %%P in ('where.exe $PATH:py.exe 2^>nul') do call :essayer_py "%%P"
if not defined PY for /f "delims=" %%P in ('where.exe $PATH:python.exe 2^>nul') do (
  if /i not "%%P"=="%LOCALAPPDATA%\Microsoft\WindowsApps\python.exe" call :essayer "%%P"
)
if not defined PY (
  echo Aucun Python Windows 3.10 ou plus recent utilisable.
  echo Installer un Python complet avec venv et pip, ou le faire fournir par la DSI.
  pause
  exit /b 2
)

%PY% -I -X utf8 -u "%APP%lancer_windows.py" %*
set "CODE=%ERRORLEVEL%"
if "%CODE%"=="0" exit /b 0
if "%CODE%"=="130" exit /b 130
echo Lancement interrompu. Voir le message ci-dessus.
pause
exit /b %CODE%

:essayer_py
if defined PY exit /b 0
rem Le gestionnaire peut ouvrir un installateur s'il est lance sans Python.
"%~1" -0p 2>nul | findstr.exe /i /l "python.exe" >nul
if errorlevel 1 exit /b 1
call :essayer "%~1" -3
exit /b %ERRORLEVEL%

:essayer
if defined PY exit /b 0
if not exist "%~1" exit /b 1
"%~1" %~2 -I -c "import sys, venv, ensurepip; sys.exit(sys.platform != 'win32' or sys.version_info < (3, 10))" >nul 2>&1
if errorlevel 1 exit /b 1
set PY="%~1" %~2
exit /b 0
