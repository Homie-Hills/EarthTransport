@echo off
setlocal
set "PROFILE=D:\VintageModding\EarthTransport\European-Railways-1-10"
if not exist "%PROFILE%\Saves\European-Railways-1-10.vcdbs" (
    echo Missing European Railways 1:10 save.
    pause
    exit /b 1
)
if not exist "%APPDATA%\Vintagestory\Vintagestory.exe" (
    echo Vintage Story 1.22.8 was not found.
    pause
    exit /b 1
)
start "" /D "%APPDATA%\Vintagestory" "%APPDATA%\Vintagestory\Vintagestory.exe" --dataPath "%PROFILE%"
