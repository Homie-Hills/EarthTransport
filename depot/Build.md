# Reproducing the depot trial

Use PowerShell 7 in EarthTransport and the [0.6.0 build environment](../precision/Build.md). Vintage Story 1.22.8, Rust & Railroads 3.2.0, World Railways 0.42.0 and the other [pinned archives](../versions.json) are required. The patch contains the 0.6.0 network without changing its station IDs or section traces.

## Patch

```powershell
./latvia/Build.ps1 -Depot
```

This includes the previous compact layouts and compiles [DepotSystem](src/DepotSystem.cs) and [Depot](src/Depot.cs) only for the new package. The service queue enrolls new enabled Earth worlds when the regional plan is active. It stores individual installation decisions in the world. Loading the ZIP on an existing 0.6.0 save does not enable retrofitting. There is no automatic inventory replenishment by the patch.

## Placement

The four terminal assignments are in `DepotSystem.Sites`. Every selected station must have exactly one planned connection. The direction of that connection determines the unused exit. The local frame rotates with the actual station orientation and translates with its surveyed position. Each layout requires a standard-gauge station with a trimmed portal 36 blocks beyond its centre, with the adjoining rail eight blocks closer. Restrict future assignments to terminals with this layout. Review previously assigned sites again when changing the network.

The system waits for an idle generator and loaded terrain. It checks the observed site state, player edits, land claims, runway clearance, fluid layers, ground height and natural block types. It levels the track beds, control areas and bridge pit. It uses the railway mod's station fill, service blocks, switch stands, rail placement and connection routines and the native Rust & Railroads turntable and crank. It reopens the trimmed exit last. Four radial axes on a turntable allow a half turn with four successive operations. The triangle uses three switches and two 24-block tails.

The original broad terrain survey is [recorded here](results/Survey.json). The selected sites passed a separate detailed check. No claim is made that the same design fits every station, other scale or world seed.

## Tests on disposable copies

The lab runner expects the previous stopped BalticPrecision profile. Only use a new lab profile for another installation trial. Do not point this script at a played world. Survey, Install, Drive and Audit use a separate probe. Verify uses the network-wide FullCheck harness. Neither harness is shipped.

```powershell
$env:PYTHONUTF8=1
$py="$env:LOCALAPPDATA/EarthTransport/BuildLV/env/Scripts/python.exe"
./depot/tests/LabRun.ps1 -Mode Survey
./depot/tests/LabRun.ps1 -Mode Install
./depot/tests/LabRun.ps1 -Mode Drive
./depot/tests/LabRun.ps1 -Mode Audit
./depot/tests/LabRun.ps1 -Mode Verify
& $py -B depot/tests/review.py
./depot/tests/CheckLaunch.ps1
$lab="$env:LOCALAPPDATA/VintageStoryLab/BalticDepotB"
$world=(Get-Content "$lab/session.json" -Raw|ConvertFrom-Json).world
& $py -B depot/map.py "$lab/$world/FullCheck"
./depot/tests/atlas.ps1
```

The lab deliberately enables installations on its fresh, unplayed copy of the verified network. The initial experiment lost new nodes when their chunks were forcibly unloaded. Production now marks modified chunks and leaves release to the server. The corrected trial began from a new copy. The lab never directs a train by changing its position after spawning. It feeds speed to the standard train simulation, sets native switch states and calls the same cycle operation as the turntable crank. It checks transfers from station inventories and measures the actual entity yaw on the return approach.

Audit checks the depots after a cold restart and exports the routing system's node positions. Verify reads the previous positions directly from saved terrain before generation begins. It then runs native route searches and samples the runway centrelines. The [regression review](tests/review.py) compares station positions, surveyed portals, actual section geometry, original graph edges and successful routes with the previous build. It checks clearance to unrelated mapped lines even if they are still unbuilt. A separate production-only launch checks for unexpected jobs and confirms the structure settings.
