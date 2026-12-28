# Expanding from the Latvian pilot

## Decision

The next practical step is the **Estonian corridor from Valga**, followed by a Lithuanian crossing. Keep each stage small enough to reload and inspect. The pilot demonstrates a real border extension and preserves the existing Latvia layout. It does not establish that all European countries can be generated together. The generator, terrain cache, native route graph and disk requirements still need measurement as the region grows.

## Pack format

[manifest.json](data/manifest.json) lists independent national packs, inter-country traces, one routing hub per connected network and an optional list of starting jobs. The first starting job is an airport UID, followed by ordered pairs of station UIDs. The [Estonian pack](data/ee.json) is the smallest example. The original Latvia catalogue is imported using a [frozen ID table](data/legacy-ids.json) plus the [airfield survey](data/airfield-surveys.json).

* **Stations** have a country-prefixed UID, positive permanent numeric `sid`, source `ref`, unique game name, kind, original `coord` and planned `build`. Both points use longitude then latitude. Names must be distinct for native routing. Qualify duplicates with the region and preserve short names as aliases. Keep the same SID when sorting or adding other countries. Never recycle a saved ID.
* **Links** name their endpoints by UID. Set `ns` to 0 for west to east and 1 for north to south. Store an ordered trace of source points and its OSM way IDs. Split long lines at intermediate sites. Assign a different exit to each approach. The original [Latvia compiler](../latvia/compile.py) illustrates graph extraction, port assignment and footprint clearance. It includes Latvia-specific corrections. Each new country still requires source preparation and local checks.
* **Airports** carry their own permanent SID, globally unique code, a unique two-integer native cell key, surface, runway length and axis. Reserve separate ID ranges before generating country packs. The current pack keeps every original cell key, including alternate keys where several fields share a grid square.
* **Borders** use an explicit continuation from an existing border node. Each continuation must use an unused exit and actual mapped railway ways. A national extract can overlap a neighbour. Match shared objects by OSM references before adding them. Never bridge two disconnected traces just because the stations are close.

The compiler validates IDs, source references, airport keys, station separation, endpoint clearance, trace anchors, occupied exits and connected components. It records a deterministic revision. The game checks that revision on reload. A new layout requires a fresh world or a separately validated migration of an unplayed lab copy.

## Build

Run in PowerShell 7 from EarthTransport with the same local tools and dependencies as [Latvia](../latvia/README.md). All inputs for the packaged layout are already checked in.

```powershell
$env:PYTHONUTF8='1'
$py="$env:LOCALAPPDATA/EarthTransport/BuildLV/env/Scripts/python.exe"
& $py regional/bundle.py
& $py -B regional/tests/catalog_test.py
./latvia/Build.ps1 -Regional
./regional/tests/Scale.ps1
```

To reproduce the Valga trace from the existing OSM rows, run the following before compiling. The connector follows a weighted railway graph from the exact national border point to a connected node near the target station. It rejects an unreachable target.

```powershell
& $py regional/connect.py "$env:LOCALAPPDATA/EarthTransport/BuildLV/osm.json" w766328486 n7804437999 regional/data/valga.json
```

## What to test for every extension

1. Compare old native registry keys and surveyed coordinates. Confirm all previous track chains remain intact. The pilot passed nine catalogue tests including input reordering, disconnected stops and duplicate exits.
2. Test the crossing in both a new world and a stopped copy of the preceding lab world. On the existing map, simply loading terrain did not request a second region decision. The test asked World Railways to reconsider the border region. This applies only to the controlled lab copy.
3. Check inside the old terminus. The outward line can be intact while a trimmed station stub isolates the new network. A normal rebuild left the disconnected interior unchanged. The lab used the exact yard template pair and the native Untrim and Link calls, then reloaded and verified both directions. A player-edited yard is excluded from this procedure.
4. Compare individual chain edges, native searches, changes and saved block coordinates. A placement flag or a zero-gap statistic alone missed real failures. Measure the largest track deviations and runway relocations. The [Latvia methods](../latvia/tests/FullNetwork.md) describe the individual tests.
5. Run a vehicle on the new section in both directions and inspect the results after restarting without the generator probe. Retain the previous playable version. Reapply the released ZIP only to a matching save.

The lab uses [LabRun.ps1](tests/LabRun.ps1) and isolated VS-Lab profiles. The pilot order was Fields on the stopped LatviaFullF copy, [freeze.py](tests/freeze.py) to export survey inputs, bundle, Generate, Restore, Verify, then Motion on another copy. Smoke uses a fresh world. The scripts are fixture-specific and [Release.py](tests/Release.py) intentionally pins this milestone's counts. After testing, run `& $py regional/tests/Release.py` and `& $py regional/map.py`. Never put the probe files in a play profile.

## Scale and remaining risks

The patch indexes each rail yard, line corridor and airfield in 512-block squares. It retains native rectangle filtering and input order. [1,800 queries](results/lookup.json) matched exhaustive enumeration in the game. A separate [synthetic run](results/scale.json) checked 303 queries against exhaustive scans and examined 38,856 candidates for 10,000 local queries over 150,002 entries. That benchmark measures only the index.

The live route finder follows valid turns and verifies the resulting legs through Rust & Railroads. It has a 120,000 directed-edge search limit for transfer planning. Larger countries will need profiling, potentially a region-level graph, and a way to stream country data. The offline map currently uses the Latvian outline and static initial view. Update the geography and viewport when adding the next country. The national extraction and verification tools still load their complete input in memory. Keep raw extracts and large saves on a drive with adequate free space.
