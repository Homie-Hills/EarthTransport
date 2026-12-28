@echo off
setlocal
set "PROFILE=D:\VintageModding\EarthTransport\Baltics-0.7.1"
if not exist "%PROFILE%\Saves\Baltics.vcdbs" (
  echo Cannot find the prepared save. See README.md.
  pause
  exit /b 1
)
if not exist "%APPDATA%\Vintagestory\Vintagestory.exe" (
  echo Cannot find the Vintage Story installation.
  pause
  exit /b 1
)
start "" /D "%APPDATA%\Vintagestory" "%APPDATA%\Vintagestory\Vintagestory.exe" --dataPath "%PROFILE%"



