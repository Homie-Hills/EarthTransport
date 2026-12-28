# Baltic accuracy build

Use PowerShell 7 in EarthTransport. See the [previous build](../baltic/Build.md) for the source snapshot setup and [regional build](../regional/Expansion.md) for Vintage Story 1.22.8 and SDK requirements. The [dependency pins](../versions.json) have not changed.

## Rebuild the patch

```powershell
$env:PYTHONUTF8=1
$cache="$env:LOCALAPPDATA/EarthTransport/BuildLV"
$py="$cache/env/Scripts/python.exe"
& $py -B precision/tests/catalog.py
./latvia/Build.ps1 -Precision
```

The ZIP embeds the checked-in [network](data/network.json). To reproduce the network from the 0.5.0 plan and the cached OSM extracts, run these commands before building.

```powershell
& $py -B precision/refine.py $cache
& $py -B precision/tests/catalog.py
& $py -B precision/tests/coverage.py $cache
```

[refine.py](refine.py) uses six reviewed freight destinations. It follows mapped graph edges from the source station, checks for branch track, excludes artificial platform links, and splits long traces at source vertices. Each added support site has a permanent synthetic ID. These sites are excluded from the passenger station count. The Maardu port approach reuses EE · 156. Its first new trace vertex is 104 blocks from that site, so the generator must bridge that offset. [Branch provenance](data/branches.json) lists endpoints and OSM ways. [Remaining gaps](results/gaps.csv) lists lengths of non-service main and branch ways beyond the distance threshold, including alternate parallel routes.

The [yard code](Yards.cs) creates a new RnR halt layout for each compact site. The generator still surveys terrain, chooses levels, lays rails and builds platforms. A rotated halt swaps the local track axes. Curved arms branch from the through track or continue beyond a platform on a corner. Each exit serves one direction. The [portal test](tests/portals.py) checks the actual saved coordinates even if the survey moved the station. Compact layouts are selected for specific sites, with explicit offsets for tight pairs. This pass does not automatically redesign every junction in a new country.

## Server tests

Use fresh, isolated VS Lab profiles. These steps expect the stopped RegionalProof lab and the previous BalticPreview for comparison. Do not rerun generation over a played world.

```powershell
./precision/tests/LabRun.ps1 -Mode Smoke
./precision/tests/LabRun.ps1 -Mode Motion
./precision/tests/LabRun.ps1 -Mode Pilot
./precision/tests/LabRun.ps1 -Mode Restore
./precision/tests/LabRun.ps1 -Mode Verify
$base="$env:LOCALAPPDATA/VintageStoryLab/BalticPrecision"
$world=(Get-Content "$base/session.json" -Raw|ConvertFrom-Json).world
$check="$base/$world/FullCheck"
& $py -B precision/tests/review.py
& $py -B precision/tests/compare.py
& $py -B precision/tests/turning.py $check precision/results/turning.csv
& $py -B precision/map.py $check
./precision/tests/atlas.ps1
./precision/tests/CheckLaunch.ps1
```

Smoke builds eleven sections and eighteen sites in a fresh world. Motion uses its own copy and applies speed to a coach across the Turmantas border section in each direction. Pilot starts with an unplayed copy of the previous Latvia–Valga test. The lab adapter can reopen trimmed exits, rejoin approaches, reinstate freight routing names removed by the original buffer-stop logic and repair missing rail blocks on that copy. Restore and Verify both inspect saved blocks before normal world generation. Verify also samples runways and queries native route finding. The final launch uses only the production patch and dependencies.

## Interpreting accuracy

[compare.py](tests/compare.py) matches 56 sections by native key and verifies their endpoint IDs and source polylines. It samples built rails every four blocks or less, including both ends, then measures the nearest point on the same section’s projected trace. Short sections are defined by their original built length below 250 blocks. Each sample has equal weight. Station distances use the original surveyed coordinates. The 478 earlier Latvia–Valga sections are checked separately.

[coverage.py](tests/coverage.py) samples the source tracks at intervals up to 50 metres and weights by approximate ground length. It uses the closest planned trace within 150 metres. This measures geographic coverage and may count nearby parallel tracks. It cannot establish connectivity or successful placement.

[turning.py](tests/turning.py) removes interstation line edges and tests each named yard separately. An ordered edge represents the locomotive facing. A permitted transition can be followed forwards or backed over. If both orientations of the same segment are connected, the track layout could reverse the locomotive's facing. A simple passing loop does not qualify. The calculation excludes vehicle length, switch access, signal operation, off-site turning and any movable turntable. No locomotive manoeuvre was tested.
