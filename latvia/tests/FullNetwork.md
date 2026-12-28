# Full network test

These commands use a local, isolated Vintage Story 1.22.8 server with the dependency versions in `versions.json`. The probe requests generation on the server. It does not simulate a player exploring or driving a train. Keep it out of a play profile. The save and the audit exports live under the lab's data path on C.

## Reproduce the revised layout

Run from the EarthTransport directory in PowerShell 7. This lab uses the stopped EarthTransportLV4 instance as the source of the world settings and Earth cache. The revised run starts with an empty Saves directory. Use a new LatviaFull profile suffix for a new experiment. The two named profiles in After.ps1 and monitor.py are reserved for this comparison.

```powershell
$env:PYTHONUTF8 = '1'
$py = "$env:LOCALAPPDATA/EarthTransport/BuildLV/env/Scripts/python.exe"
& $py latvia/tests/revise.py
if ((Get-FileHash latvia/.work/adjusted.json).Hash -ne (Get-FileHash latvia/data/latvia-revised.json).Hash) { throw 'Layout differs' }
& $py latvia/audit.py --revised
./latvia/tests/Full.ps1 -Trial -Profile LatviaFullF
& $py latvia/tests/monitor.py LatviaFullF
```

The monitor writes an interim map and stops the server after the final graph export. An interim graph can be three minutes older than the site registry. If a test is interrupted, use `../VS-Lab/Lab.ps1 stop -Profile LatviaFullF` and check for a clean shutdown. Resume the same layout with `-Resume`. The test pauses below 35 GiB of free space on the lab drive.

Archive the stopped save before repairs. The scripts retain JSON and CSV snapshots in FullCheck before each pass. Run each command only after the preceding server has stopped.

```powershell
# Only for a failed section or a station skipped because of an airfield reservation
./latvia/tests/After.ps1 -Profile LatviaFullF -Mode repair
# Inspect saved chunks, rebuild damaged sites and lines, check station entrances
./latvia/tests/After.ps1 -Profile LatviaFullF -Mode restore
# Reload, independently inspect blocks and ask Rust & Railroads for routes
./latvia/tests/After.ps1 -Profile LatviaFullF -Mode verify -Inspect
```

## Read the evidence

* **Placed** records the generator's decision. A station or line can be marked placed even when part of it is missing on disk.
* **Checked links** require reciprocal graph edges along the whole recorded chain from one station exit to the other and graph routes in both directions between the platform names. The reachability calculation tracks the arriving edge at every switch and checks the configured angle, gauge and one-way rules.
* **Native searches** use Rust & Railroads' FindRoute. The first 954 searches are the two directions of each planned section. Another 408 check each named destination against its network hub in each direction. Additional searches check possible transfer legs. A native search can take a different path between the same stations, so the chain test is also needed.
* **Journeys** combine only legs for which both native directions passed. At each intermediate name the next search may depart from another platform or reverse direction. Among the tested legs the itinerary planner first minimizes changes, then distance. Some direct game routes involve long detours. The blocks column sums the longer direction of each leg, rounded to a whole block for the trip.
* **Saved blocks** come from reading the stopped world's stored chunk columns before normal chunk loading. The probe checks the rail mod's block domain at each graph node, then compares a digest of the surveyed coordinates to the reloaded graph. Nodes with no incoming or outgoing connection and no station name are excluded only from the in-use count. Unused positions remain in the total. The check does not inspect every sleeper, spline or structure block.
* **Offsets** measure horizontal distance in Earth game blocks. Samples occur at intervals of at most four blocks along straight chords between the generator's recorded rail nodes. Each sample uses the nearest point on its own projected source trace. The reverse maximum, `shortcut`, omits portions beyond the two projected station exits. Both measurements exclude travel within station yards. `mapped_offset` compares a surveyed site centre to the original catalogue point. `survey_shift` measures just the extra move from the adjusted plan.

To repeat a comparison, pass two FullCheck directories and an output directory to `compare.py`. It checks the traces and station identities before comparing sections built in both runs. The earlier layout used the pilot area's existing terrain. Terrain state, timing and build order can vary between runs.
