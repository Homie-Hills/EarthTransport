# Latvian harbor test results

## Eleven ports on Earth 1:10

An isolated Vintage Story 1.22.8 server ran Earth 2.2.1, Ships 0.1.7 and Sea 0.6.4 on seed **715191**. The initial lab build used the same pier generator as the preview. For diagnostics it loaded the 11 survey areas on demand without a connected player, kept their chunks loaded and sent finished berth coordinates to the [separate ship probe](ships/README.md). The probe launched a real Ships caravel beside every pier.

| Check | Observed |
| --- | ---: |
| Ports with completed piers | 11 of 11 |
| Pier lengths | 36–82 blocks |
| Correct marked launch position | 11 of 11 |
| Ladder reach before departure and after return | 22 of 22 |
| Forward trips with stern clear | 11 of 11 |
| Distance forward | 31.47–31.66 blocks |
| Native hull collision checks at 36 headings per basin | 396 clear |
| Groundings | 0 |
| Distance from starting position on return | 0.23–0.35 blocks |
| Saved deck, bollard and headroom checks on restart | 9,050 of 9,050 |
| Saved rail nodes at the control route | 36 of 36 |

The vessels used the mod's low-speed harbor controls to travel out and reverse back. A proxy stood at launch and ladder positions. No connected player physically climbed aboard or steered a full turn. The turning check queried the real hull at fixed headings. No open-sea route between ports, storm passage, heavy cargo or multiplayer traffic was tested.

[Berth coordinates](results/ports.json) · [Motion and clearance readings](results/ships.json) · [Placement report](Accuracy.md)

The median distance from the bank to the selected mapped feature was **137 m**. Locations refer to the generated bank, measured in geographic metres. The largest move from the original first choice was about **2.06 km** at Jūrmala, where the river mouth offered room for a caravel. Ventspils also needed an alternate mapped site. These are gameplay-sized piers, with one berth for each port.

## Railways, airfields and restarts

The layout comparison against 0.11.20-stops covered 23,433 European rail sites, 24,194 rail links and 1,771 airfields. European and international layout fingerprints matched. Live checks showed a direct 241-block route both ways between Mettlach and Besseringen (Saar), and a placed EVRA airfield. These checks sampled live construction. They cannot establish every route's behavior in every world.

Generation under load triggered server overload warnings. The first full test recorded a maximum tick of 1.406 seconds while building ports, railways and an airport concurrently. Players may see short pauses when visiting a new area.

## Road compatibility exercise

On seed **715192**, the [road probe](tests/access/RoadTest.cs) ran the preview through the normal administrator commands. It reserved a cell in the first otherwise suitable proposal at each major port. A callback vetoed every overlapping plan. Rīga, Liepāja and Ventspils each had to select a different location. A second request had to return the existing pier. The road probe retained local chunks for ship trials only after the pier was placed.

The simulated planner [rejected seven proposals](results/roads/roads.json). All three alternate berths avoided the reserved cells and [passed the caravel trials](results/roads/ships.json). Earth 1.23 was unavailable, so compatibility with the actual road generator remains unverified.

The player build retries missing survey columns without keeping them permanently loaded. An earlier remote Ventspils survey waited for the third candidate to time out. In the final run that candidate finished in four seconds and the fourth produced the pier. No retries were needed in that run, so it did not exercise the retry code.

The [final restart checks](results/controls.json) on seed 715191 and the alternate berth trials on seed 715192 both used the player ZIP with SHA-256 `7BA1F3393FFC0F09D7C3EDE5AF834E79D9519BE73D3FB9D861258A6BAADBE046`. The initial eleven-port trial used a diagnostic build with chunk retention and berth export enabled.

## Reproduce the checks

Run from the repository root. See the [lab guide](lab/README.md) for the separate server setup and original mod archives. The evidence checks run without the game.

```powershell
dotnet run --project harbors/tests/HarborTests.csproj
python harbors/ships/verify.py harbors/results
python harbors/accuracy.py harbors/results/ports.json
python harbors/ships/verify.py harbors/results/roads --ports riga,liepaja,ventspils
python harbors/tests/access/verify.py harbors/results/roads
```

Use a new disposable server for the road exercise. After building the player preview and the ship probe, run the following.

```powershell
./harbors/tests/access/Build.ps1
./harbors/lab/Live.ps1 -Profile DockRoadExample -Seed 715192 -ShipProbe `
    -Patch "$PWD/harbors/.work/preview/dist/earthtransport_0.12.0.zip" `
    -ExtraProbe "$PWD/harbors/tests/access/.work/etharbortest_0.1.0.zip"
```

Check the live HarborProbe folder with the two road verification commands above, replacing the evidence directory with that folder. Stop the private server with `./harbors/lab/Live.ps1 -Profile DockRoadExample -Action stop`.
