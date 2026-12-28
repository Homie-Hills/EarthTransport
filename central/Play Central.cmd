@echo off
setlocal
set "PROFILE=D:\VintageModding\EarthTransport\Central-Borders-0.9.0"
if not exist "%PROFILE%\Saves\Central.vcdbs" (
  echo Missing border demonstration. See README.md.
  pause
  exit /b 1
)
if not exist "%APPDATA%\Vintagestory\Vintagestory.exe" (
  echo Cannot find the Vintage Story installation.
  pause
  exit /b 1
)
start "" /D "%APPDATA%\Vintagestory" "%APPDATA%\Vintagestory\Vintagestory.exe" --dataPath "%PROFILE%"
