# Private harbor tests

Run from the repository root with PowerShell 7, the .NET 10 SDK and Vintage Story 1.22.8. This lab uses a sibling VS-Lab checkout, the [pinned game dependencies](../../versions.json) in your Mods directory, and the two original maritime archives and diagnostic build described in [the Ships probe instructions](../ships/README.md). Keep diagnostics out of playable profiles.

Use a harbor build compiled with HARBORLAB for automated survey requests. The controller copies the VS-Lab bridge into a new dedicated profile under D:\VintageModding\EarthTransport\HarborLab by default. The server binds to loopback and runs with an empty player list, Earth 1:10, Rīga spawn and seed 715191. Supply a different unused Dock profile for each fresh run. An optional `-Cache` path points at the earth folder inside ModData of a stopped test world and copies only its Earth terrain cache.

```powershell
$ports = 'riga,liepaja,ventspils,roja,pavilosta,mersrags,skulte,engure,jurmala,salacgriva,kuivizi'
$argsLab = @{Profile='DockExample'; Ports=$ports; ShipProbe=$true; Controls=$true}
./harbors/lab/Live.ps1 @argsLab
./harbors/lab/Live.ps1 -Profile DockExample -Action ready
./harbors/lab/Live.ps1 -Profile DockExample -Action call -Request mods
```

The launch command prints the new profile directory. Wait for the harbor queue to finish in Logs/server-main.log, all entries in HarborProbe/ships.json to reach passed or failed and DemandTest/result.json to appear. Compare the requested IDs with HarborProbe/ports.json to find deferred sites. A missing port has no Ships trial. The server can take several minutes to generate terrain and fetch missing elevation tiles.

The following sequence checks persistence using the player preview without automated harbor generation or a ship probe. It compares both builds against the previous public test build using [the planner regression](../../worldpilot/Regression.cs). This part covers catalogue geometry, exits and site layout. Use the same pair of ZIPs throughout the test.

```powershell
$profileRoot='D:\VintageModding\EarthTransport\HarborLab\VintageStoryLab\DockExample'
$dir=Join-Path $profileRoot (Get-Content "$profileRoot/session.json" -Raw | ConvertFrom-Json).world
$preview="$PWD/harbors/.work/preview/dist/earthtransport_0.13.0.zip"
$dependencies=@{Game="$env:APPDATA/Vintagestory"; Mods="$dir/Mods"; Compare=$true}
./harbors/lab/BuildChecks.ps1 @dependencies -Patch "$dir/Mods/earthtransport_0.13.0.zip" -Work "$dir/report-first"
./harbors/lab/BuildChecks.ps1 @dependencies -Patch $preview -Work "$dir/report"
./harbors/lab/Live.ps1 -Profile DockExample -Action stop
./harbors/lab/Live.ps1 -Profile DockExample -Restart -Controls -Patch $preview
# Wait for the new DemandTest/result.json and HarborProbe/restored.json
./harbors/lab/Live.ps1 -Profile DockExample -Action stop
./harbors/lab/Verify.ps1 -DataPath $dir -Output "$dir/controls.json"
```

The restart archives prior reports under previous-reports-* in the same dedicated profile. HarborProbe/saved.json checks actual saved deck, bollard, headroom and facility blocks before new construction. HarborProbe/restored.json records the preview's public dock list and /etharbor replies. DemandTest/result.json contains the real command replies for Mettlach to Besseringen (Saar), the reverse route and EVRA, plus saved rail node counts. The verifier checks that positions, lookups and control routes survived. Check [the ship results](../ships/README.md) separately for deferred ports and vessel behavior.

## Combined shoreline survey

A lab build records a depth grid for each surveyed window. Each byte is the water depth plus one. Zero marks an excluded cell and one marks a bank. The filename contains the site, the minimum X and Z, the water level and the row width. The player build omits this recording code. Run the independent clearance check before reusing a profile, so earlier survey files cannot mask a change.

```powershell
python -B harbors/tests/depth.py "$dir/HarborProbe" --out "$dir/depth.json"
python -X utf8 -B harbors/tests/world.py
```

The first check compares each recorded approach and turning basin against a single survey covering the whole berth. The second checks the exported trials, including the failed survey attempts in the per-port table. The Ships probe tests actual vessel motion separately.

To test saved berths alongside new requests, export the first trial with the Ships verifier before stopping. Restart the same profile with `-Restart -Controls -ShipProbe` and a list of new port IDs. The probe will test only the requested sites. Run `python -B harbors/tests/restore.py "$dir" PATH_TO_FIRST_EXPORT` after the saved deck and lookup reports appear. It compares the stored deck blocks, terminal dimensions, lookup text and shallow-water warnings with that first export. The original rail persistence procedure above still requires controls on both runs.
