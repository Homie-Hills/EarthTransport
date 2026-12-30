# Caravel berth test

This is a separate diagnostic mod for **empty, disposable servers**. Keep it out of player profiles and release ZIPs. The dock generator has no runtime dependency on this probe.

Use the Vintage Story 1.22.8 lab profile with the Earth Transport harbor lab build. Put the following original archives in the ignored `.work` directory here, then run `./Build.ps1`. The build extracts the Ships assembly locally for reference and packages only the probe assembly and its metadata.

| Mod | SHA-256 of the lab download |
| --- | --- |
| [Ships 0.1.7](https://mods.vintagestory.at/download/152122/ships-0.1.7.zip) | `255F97AA11AD7A4039EEAD7BE54EDB17604AD66510B9EB96276F03ABA122EEE3` |
| [Sea 0.6.4](https://mods.vintagestory.at/download/140839/sea-0.6.4.zip) | `D90B5AFFBBAB1CB8DBFA23E8DB9CA217D19B049DC9BF08CA3610E773A2C37A91` |

Pass `-ShipProbe` and a comma-separated `-Ports` list to [the lab runner](../lab/Live.ps1). Keep the dock chunks loaded while the probe runs. It reads the generated berth coordinates from `HarborProbe/ports.json` and writes live progress and results to `HarborProbe/ships.json`. Check the expected port IDs against both files. A skipped or deferred port has no vessel test.

## What a pass means

1. An unconnected test actor supplies the position and heading for the unarmed caravel via Ships' normal `TrySpawnShip`. The test fails if the native launch search falls back to a point farther out than the reserved berth.
2. The test checks the outside ladder from the clear outer plank. It invokes the 0.1.7 client's static `NearestOutsideLadder` geometry helper and the server's `MayBoardAt` check.
3. With the sails furled, the real ship uses Ships' harbor movement input to travel 30 blocks forward until the stern clears the pier. The probe keeps the entity active and temporarily disables the in-memory unmanned stop rule during these tests.
4. At the turning basin it checks terrain collisions with the native `PoseBlocked` query at 36 headings around the hull pivot. The ship itself returns in reverse. It must stop within a block of the starting position along the pier, stay within a block laterally, avoid grounding and pass the ladder check a second time. The probe removes its test vessel.

The automated test does not connect a client, mount a player, steer a complete turn, test traffic, or validate the rest of the route to the open sea.

## Manual check

Start with an empty berth. Stand on the single pale plank 12 blocks back from the end of the pier, one block left of its center while facing out. Turn right to look squarely across the berth. Hold right-click with the caravel charter to launch. Walk to the two pale edge planks aligned with the hull ladder, about two to three blocks farther inland. Face the ladder and move forward. At the helm, furl the sails, press Ctrl and use W and S to move forward and astern. See the [Ships controls](https://mods.vintagestory.at/ships).

## Verifying results

Run `python verify.py path/to/HarborProbe` in this directory. By default the check requires every port from [the catalogue](../data/ports.json). Use `--ports riga,liepaja` for an explicit subset. Add `--out path/to/results` to write only the verified measurements, omitting diagnostic strings, paths and entity IDs.

The verifier reconstructs the expected launch position, waterline, road endpoint, pier and water reservation bounds. It rejects a fallback launch, mismatched port coordinates, a failed movement or ladder check, an incomplete sweep or an omitted port. It can also recheck the exported pair of JSON files.
