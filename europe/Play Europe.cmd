@echo off
setlocal
set "PROFILE=D:\VintageModding\EarthTransport\Europe-0.8.0"
if not exist "%PROFILE%\Saves\Europe.vcdbs" (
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



