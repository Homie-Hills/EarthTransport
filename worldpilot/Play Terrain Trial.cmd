@echo off
setlocal
set "PROFILE=D:\VintageModding\EarthTransport\Terrain-Trial-1-10"
if not exist "%PROFILE%\Saves\Terrain-Trial-1-10.vcdbs" (
    echo Missing Terrain Trial 1:10 save.
    pause
    exit /b 1
)
if not exist "%APPDATA%\Vintagestory\Vintagestory.exe" (
    echo Vintage Story 1.22.8 was not found.
    pause
    exit /b 1
)
start "" /D "%APPDATA%\Vintagestory" "%APPDATA%\Vintagestory\Vintagestory.exe" --dataPath "%PROFILE%"

