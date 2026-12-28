@echo off
setlocal
set "PROFILE=%LOCALAPPDATA%\EarthTransport\Riga-0.1.0"
if not exist "%PROFILE%\Saves\RigaPilot.vcdbs" (
  echo Cannot find the local pilot save. See README.md.
  pause
  exit /b 1
)
if not exist "%APPDATA%\Vintagestory\Vintagestory.exe" (
  echo Cannot find the Vintage Story installation.
  pause
  exit /b 1
)
start "" /D "%APPDATA%\Vintagestory" "%APPDATA%\Vintagestory\Vintagestory.exe" --dataPath "%PROFILE%"
