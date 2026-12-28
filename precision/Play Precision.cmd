@echo off
setlocal
set "PROFILE=%LOCALAPPDATA%\EarthTransport\Precision-0.6.0"
if not exist "%PROFILE%\Saves\Baltics.vcdbs" (
  echo Cannot find the Baltic preview save. See README.md.
  pause
  exit /b 1
)
if not exist "%APPDATA%\Vintagestory\Vintagestory.exe" (
  echo Cannot find the Vintage Story installation.
  pause
  exit /b 1
)
start "" /D "%APPDATA%\Vintagestory" "%APPDATA%\Vintagestory\Vintagestory.exe" --dataPath "%PROFILE%"



