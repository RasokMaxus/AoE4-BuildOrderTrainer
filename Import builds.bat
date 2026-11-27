@echo off
rem Paste aoe4guides.com build links to download them, or just press Enter to
rem convert the .json files already in the "builds" folder.
rem Afterwards: Content Editor -> close the mod without saving, reopen it, Build.
cd /d "%~dp0"
py -3 tools\import_aoe4guides.py
echo.
pause
