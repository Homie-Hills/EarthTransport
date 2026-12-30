# Commercial port trials · Earth Transport 0.12.1

These results are for Vintage Story 1.22.8, Earth 2.2.1 at 1:10, Ships 0.1.7 and Sea 0.6.4. The clean first run used an isolated dedicated server with the diagnostic build, seed 715191. The [site compiler](data/industry/README.md) and the [placement report](CommercialAccuracy.md) explain the map evidence and geographic offsets.

| Port | Built / targeted berths | Pier lengths in blocks | Warehouses | Static cranes | Cargo groups | Bank to survey point |
| --- | ---: | --- | ---: | ---: | ---: | --- |
| Rīga | 2 / 2 | 44, 44 | 1 | 2 | 3 | 303–441 m |
| Liepāja | 3 / 3 | 66, 65, 65 | 2 | 2 | 5 | 112–390 m |
| Ventspils | 2 / 3 | 82, 66 | 1 | 1 | 4 | 880–1,284 m |

All three commercial ports selected their highest-scoring survey site. The Rīga search follows the industrial waterfront near mapped portal cranes. Liepāja has two parallel loading aprons and a third pier. The ship clearance window at Ventspils initially had room for only one pier. A second 9 × 9 chunk survey around the first pier found room for a second berth. The planner exhausted the eligible options for a third. These offsets refer to the starting map feature for the group. They are not errors against surveyed replicas of individual quays.

## Ship and road checks

The [first run](results/commercial/ports.json) placed 15 independent berths including eight smaller ports. All 15 [Ships trials](results/commercial/ships.json) succeeded. The native caravel launched at its marker, had a reachable ladder, travelled 31.46–31.66 blocks, reversed and stopped within 0.35 blocks of its starting position. All 540 sampled headings cleared the hull collision query. The [diagnostic](ships/README.md) uses an unconnected actor. The collision samples do not demonstrate a continuous turn or an open-sea passage.

A second server used the player build on seed 715192. The [simulated road planner](results/commercial/roads/roads.json) reserved one conflicting cell per proposed berth. Eighteen proposals crossed reserved cells. The planner found [seven alternate berths](results/commercial/roads/ports.json) with no overlaps between reservations, decks, working aprons, approaches and basins. All seven [additional ship trials](results/commercial/roads/ships.json) passed. The future Earth road generator was unavailable. Connecting roads, moving cargo and crane operation are outside this build.

## Saved world and client

[Restart evidence](results/commercial/controls.json) covers 16,171 block comparisons including 3,921 modeled facility blocks. The first checker reported 15 differences because the engine automatically connects fence pieces to the adjacent log or brace. A second reload verified the exact directional variants with zero mismatches. All 36 rail control nodes survived. Mettlach to Besseringen (Saar) stayed direct in both directions and EVRA remained placed. European and international layout fingerprints matched the 0.11.20-stops baseline. The busiest first-run tick took 1.554 seconds during simultaneous generation. This experiment does not isolate port generation costs.

The screenshots are actual client captures of a copy of the first save using the player ZIP. The camera used spectator mode and selected daylight. The lab switched to survival to use Ships charters. Three client launches succeeded together at Liepāja. Later clicks in Rīga and Ventspils did not confirm a launch. The inventory cursor picked up a charter during troubleshooting. The server vessel checks above were independent of these clicks. No first-person trip between ports was tested.

The player ZIP tested on the second seed and on restart has SHA-256 `3C323D4DAD598321B54A9F7ECB02EC37F89FED8A32627A11F1A9D8C0D08DEE45`.

## Verification

Run these checks in the repository root. They require the .NET 8 SDK and Python. The profile tests replay the checked-in evidence. Extracting new map data requires pyosmium.

```powershell
dotnet run --project harbors/tests/HarborTests.csproj
python harbors/data/industry/test_profiles.py -v
python harbors/ships/verify.py harbors/results/commercial --min-berths 2 --require-industry
python harbors/accuracy.py harbors/results/commercial/ports.json
python harbors/ships/verify.py harbors/results/commercial/roads --ports riga,liepaja,ventspils --min-berths 2 --require-industry
python harbors/tests/access/verify.py harbors/results/commercial/roads --min-berths 2
```

For an isolated in-game rerun, see the [lab setup](lab/README.md). The lab uses a separate build for diagnostic chunk loading, site export and automated vessel trials. The player package includes none of these tools. To repeat the road exercise on a new disposable server, build the player and ship probe, then run the following.

```powershell
./harbors/tests/access/Build.ps1
./harbors/lab/Live.ps1 -Profile DockCommercialRoad -Seed 715192 -ShipProbe `
  -Patch "$PWD/harbors/.work/preview/dist/earthtransport_0.12.1.zip" `
  -ExtraProbe "$PWD/harbors/tests/access/.work/etharbortest_0.1.0.zip"
```

Pass the live HarborProbe directory to the road and ship checks. Stop the server with `./harbors/lab/Live.ps1 -Profile DockCommercialRoad -Action stop`.
