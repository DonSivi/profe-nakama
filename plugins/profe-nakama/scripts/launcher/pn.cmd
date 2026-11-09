:; # profe-nakama launcher: one command form for bash, zsh, Git Bash and PowerShell (no bin/ folder needed):
:; #   . "<plugin root>/scripts/launcher/pn.cmd" [--if-ready] "<plugin data>" <script.py | -c code> [args...]
:; # --if-ready (hooks): never installs nor downloads; runs when ready, else with the computer's own Python >= 3.9,
:; # else exits 0 with no output. run.py drops the flag, since cmd's %* keeps it.
:; # bash and zsh source this file and run only the next line; PowerShell and cmd run it as a batch file.
:; sh "$(dirname -- "${BASH_SOURCE[0]:-$0}")/pn.sh" "$@"; return $? 2>/dev/null; exit $? #
@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "PN_HERE=%~dp0"
set "PN_ONLY="
set "PN_DATA=%~1"
if not "%PN_DATA%"=="--if-ready" goto have_data
set "PN_ONLY=1"
set "PN_DATA=%~2"
:have_data
if not defined PN_ONLY if "%PN_DATA%"=="" (echo usage: pn.cmd [--if-ready] ^<data_dir^> ^<script.py^> [args...] 1>&2 & exit /b 2)
set "PN_RT=%PN_DATA%\runtime"
set "PN_KEY="
set /p PN_KEY=<"%PN_HERE%key.txt"
call :mode
if "%PN_MODE%"=="" if defined PN_ONLY goto run_system
if "%PN_MODE%"=="" (
  if not exist "%PN_RT%" mkdir "%PN_RT%" >nul 2>&1
  powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "%PN_HERE%setup.ps1" "%PN_DATA%" >>"%PN_RT%\setup.log" 2>&1
  call :mode
)
if "%PN_MODE%"=="uv" goto run_uv
if "%PN_MODE%"=="system" goto run_system
echo PROFE_NAKAMA_SETUP_FAILED 1>&2
exit /b 69
:run_uv
"%PN_RT%\venv\Scripts\python.exe" "%PN_HERE%run.py" %*
exit /b %ERRORLEVEL%
:run_system
rem Same search order as setup.ps1: python, then the py launcher.
rem Arguments stay outside parenthesised blocks: a ")" in a file name would close the block.
python -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>&1
if errorlevel 1 goto try_py
python "%PN_HERE%run.py" %*
exit /b %ERRORLEVEL%
:try_py
py -3 -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>&1
if errorlevel 1 goto failed
py -3 "%PN_HERE%run.py" %*
exit /b %ERRORLEVEL%
:failed
if defined PN_ONLY exit /b 0
echo PROFE_NAKAMA_SETUP_FAILED 1>&2
exit /b 69
:mode
set "PN_MODE="
set "PN_STAMP="
if exist "%PN_RT%\ready" set /p PN_STAMP=<"%PN_RT%\ready"
if "%PN_STAMP%"=="%PN_KEY% uv" if exist "%PN_RT%\venv\Scripts\python.exe" set "PN_MODE=uv"
if "%PN_STAMP%"=="%PN_KEY% system" set "PN_MODE=system"
exit /b 0
