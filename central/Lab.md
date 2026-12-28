# CentralNetwork lab

Use PowerShell 7 from EarthTransport. [Run.ps1](Run.ps1) operates on one unplayed, headless VS-Lab world. Its root is `D:\VintageModding\EarthTransport\CentralLab\VintageStoryLab\CentralNetwork`. The runner has no player save or profile override.

## Prepare the copy

```powershell
./central/Run.ps1 -PrepareOnly
./central/Run.ps1 -Status
```

The first command reads the stopped `EuropePilot` session under `%LOCALAPPDATA%\EarthTransport\BatchLab\VintageStoryLab`. It copies the save, Earth cache, server settings, routing graph and airfield records. It writes the new save and mod paths into the copy and checks the database against [the pilot hash](../europe/results/save.sha256) before publishing `session.json`. Running preparation again reuses the existing session. This step needs no Central catalogue and starts no server.

The saved Earth world retains its 1:10 settings. The VS-Lab session uses `preset-surviveandbuild` and the same world ID on subsequent launches. VS-Lab picks a free loopback port on each start. Port zero in a newly prepared session means it has never launched.

## Run a stage

Generation needs the assembled `central/data/network.json`, facility list, [Central analyzer](analyze.py), [pinned dependencies](../versions.json) in `.work/mods`, and the BuildLV Python environment. Run [groups.py](groups.py) after assembling the catalogue to produce the named selections, including Approaches, Borders, Hubs and Pilot. Each stage builds the 0.9.0 patch and separate FullCheck probe. Only the first Generate migrates the copied 0.8 save. Keep the same catalogue for later stages.

```powershell
./central/Run.ps1 -Mode Generate -Group Borders -GroupsFile central/data/groups.json
./central/Run.ps1 -Mode Verify   -Group Borders -GroupsFile central/data/groups.json
```

Use a JSON object mapping group names to arrays of work IDs. For example, `{"Sample":["S1244","L101"]}` defines a group called `Sample`. For a revision check, wrap that mapping in an object with `revision` and `groups` keys. The default file is `central/data/groups.json`. Select IDs using the **current** zero-based station (`S`), section (`L`) and airfield (`A`) arrays. Old link indices can move when a junction gains another exit.

```powershell
./central/Run.ps1 -Mode Generate -Only S1244,L101
./central/Run.ps1 -Mode Verify -Only L101
```

The IDs above illustrate the syntax. Choose actual targets from the catalogue or `FullCheck/index.json`. The runner writes one ID per line in `FullCheck/only.txt`. Generation includes the endpoints of selected links. Verify runs directional searches for selected `L` IDs. Selecting only stations or airfields leaves that test empty. Omitting both selectors dispatches the full catalogue. Native generation can also place nearby sites. A partial run cannot establish full coverage.

## Bulk scheduling

The continuation lab uses three concurrent placements, a single terrain worker and one writer. For selections over 1,000 jobs, the probe orders 512-block regions along a Hilbert curve. Explicit priority groups still go first. Section dependencies, the 1,300-block exclusion in both axes and native generator safeguards still apply. One airfield can share the queue with distant rail work. Airfields wait for nearby rail decisions, except for existing priority resurveys, which keep their own footprint and reservation checks. The actual completion order can vary.

The separate FullCheck probe requires both `unplayed-lab-copy` and `batch-tuning` to enable the database changes. It checks the save path and uses the engine's transaction lock for individual chunk reads. The connection gets a 256 MiB page cache target and an 8,192-page WAL checkpoint interval. Short suspend requests get up to 20 seconds to let the disk catch up. The journal mode and synchronous setting stay unchanged. Never run two writers against one world.

Run the following checks with the BuildLV interpreter. The first compares the exported queue with the old queue and checks every selected ID and dependency. The second times fresh trials using identical catalogues and selections. See the [benchmark notes](results/throughput.md).

```powershell
$python="$env:LOCALAPPDATA\EarthTransport\BuildLV\env\Scripts\python.exe"
$check=(./central/Run.ps1 -Status | ConvertFrom-Json).folder
& $python -B central/tests/schedule.py $check
& $python -B central/tests/bench.py CentralFinal CentralSpeed4 CentralSpeed2 CentralSpeed1
```

## Monitor and resume

Use [Check Progress.cmd](Check%20Progress.cmd) or `./central/Progress.ps1 -Failures 10` for progress, the most recent issues and a rolling time estimate. The estimate covers placement decisions. Final connection repairs, shutdown, restarts, disk checks and route tests take additional time. Progress during disk inspection is logged every thousand columns in `Logs/server-main.log`.

[Campaign.ps1](Campaign.ps1) drives the full extension from a stopped continuation lab. The optional `-AfterApproaches` switch queues it after an active Approaches verification. This requires a complete restart report and passing native direction and geometry checks for the approaches. The campaign checks all 11,544 additions. It prioritizes the hubs and the international corridors, then works through the rest of Poland. The first wave of station and link jobs can also trigger nearby sites. Incomplete placements stay in the reports. No campaign stage publishes or overwrites a player profile.

The lab appends `alignment.jsonl` when newly selected rails first report placement. Each line includes the section ID, endpoints, reciprocal connections and the mean and maximum sampled deviation in blocks. Full snapshots replace this preliminary check after settlement. Large jobs write small progress counters between final reports, with graph checkpoints every 20 minutes. To pause new placements, create the file `FullCheck/pause` under the active lab world. Remove the pause marker to continue. To stop the campaign after its current stage, create `stop-after-stage` beside the lab's `session.json`. Do not terminate a server while it is writing the world.

The campaign copies audits to `central/results` after generation and restart. It calls the native repair pass on the unplayed lab if there are missing rail blocks or broken track geometry, then repeats the verification. Review `extension-build.json`, `extension-restart.json` and any `extension-recheck.json` before treating a bulk save as playable. The campaign's success condition includes all 11,398 directional checks for the extension.

Use `./central/Run.ps1 -Status` from another PowerShell window for the last dispatch, live process state, report time, queue and placement counts. The first report can take time while the server loads or inspects saved blocks. The runner allows 24 hours by default. Override with `-TimeoutHours`. Below 12 GB free on D: it requests a clean stop.

Each run archives prior reports and flags under `FullCheck/prior-*`, then reuses the existing save. Repeat the same Generate command to resume after a clean stop. The server reads saved decisions, so earlier failures can remain. If a process or pending database journal remains, resolve the shutdown before continuing. Keep the database and its journal together.

Verify inspects saved rails before ordinary chunk loading, samples the recorded runways and runs native route checks. If repairs are required, `./central/Run.ps1 -Mode Restore` operates on the **whole lab graph** and can change saved rails. Run Verify again after repairs. Every completed mode stops the server and runs `central/analyze.py` against the world’s `FullCheck` directory. Inspect `FullCheck/audit/central.json` for scope, direction counts, broken geometry and failures. Routing checks alone do not test driving or flight.
