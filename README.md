# Earth Transport

**[Download the 0.13.0 development preview](https://github.com/Homie-Hills/EarthTransport/raw/refs/heads/main/harbors/dist/earthtransport_0.13.0.zip)** for a fresh 1:10 Earth world. It surveys 3,696 mapped port sites as you explore. In [five server trials](harbors/World.md), 24 of 25 tested sites generated and all 51 caravel runs passed. Construction can still cause brief pauses.

Build railways, stations, airfields and harbors as you explore a Vintage Story Earth world. Earth Transport projects real routes onto the terrain and passes them to the existing railway and airfield generators for construction.

The [Baltic harbors](harbors/README.md) add 20 mapped ports in Latvia, Estonia and Lithuania. Try `/etharbor Tallinn` to find a pier. See the [boarding diagram](harbors/berth.svg), [placement measurements](harbors/BalticAccuracy.md) and [in-game tests](harbors/Baltic.md). Cargo handling is manual.

**[Download Earth Transport 0.12.3](https://github.com/Homie-Hills/EarthTransport/raw/refs/heads/main/harbors/dist/earthtransport_0.12.3.zip)** · [Rail test results](worldpilot/Critical.md) · [Crossing explorer](worldpilot/Critical.html) · [Dependency versions](versions.json)

## Try it in a new world

This experimental server mod was tested with **Vintage Story 1.22.8** on **1:10 Earth worlds**. Use a separate profile and leave existing worlds on the versions that created them.

1. Install [Earth](https://mods.vintagestory.at/earth), [World Railways](https://mods.vintagestory.at/show/mod/78895), [Airfields](https://mods.vintagestory.at/show/mod/79026) and their dependencies. Check the [seven tested packages and hashes](versions.json).
   For sailing, add [Ships](https://mods.vintagestory.at/show/mod/76802) and [Sea](https://mods.vintagestory.at/show/mod/76798). The piers use vanilla blocks.
2. Put the Earth Transport ZIP in the server or singleplayer profile's Mods folder. Keep only one Earth Transport version active.
3. Create a fresh Earth world at **1:10** and enable **Earth Transport · Central Europe on demand** under Transport. This setting disables random transport generation, vanilla ruins and lore structures in supported worlds.
4. Run `/earthtransport` to check the detected scale. Explore to trigger construction, or try the administrator commands below.

```text
/etfind Mettlach
/etbuild Mettlach > Besseringen (Saar)
/etbuild status
/etroute Mettlach > Besseringen (Saar)
```

## Coverage and accuracy

The catalogue covers Latvia, Estonia, Lithuania, Poland, Germany, Czechia and Slovakia, plus [twelve international test extracts](worldpilot/Automatic.md). Terrain, water, station footprints and the room needed for turns can move tracks away from their real routes. Short bridges and shallow tunnels remain difficult to reproduce.

The planner found routes for **649 of 649 critical sections** in the terrain replay. Live tests covered 45 of those sections plus nine controls. All **122 one-way steam runs** passed across two seeds. [Read the measurements and limitations](worldpilot/Critical.md). To explore the maps and elevation profiles, download [Critical.html](https://github.com/Homie-Hills/EarthTransport/raw/refs/heads/main/worldpilot/Critical.html) and open the saved file in a browser.

During Baltic testing, nine of 36 sampled rail blocks at Mettlach were missing after the first restart. A station visit repaired them and all 36 persisted after a completed save and restart. The cause remains unknown. Large terrain requests can still pause the server.

## Build from source

Use PowerShell 7 on Windows, the .NET 10 SDK and the tested game and dependency versions. Place the dependency ZIPs with the filenames in `versions.json` in your chosen Mods directory. From the repository root, run

```powershell
./latvia/Build.ps1 -Harbors -Game "$env:APPDATA/Vintagestory" -Mods "$env:APPDATA/VintagestoryData/Mods"
```

The build uses the [included catalogue](worldpilot/data) and writes `harbors/.work/preview/dist/earthtransport_0.13.0.zip`. Only install the mod ZIP. The separate diagnostic probes are for development.

[Development history](HISTORY.md) includes the older regional trials. Historical launchers, data preparation scripts and server tests refer to local lab folders, earlier builds, external data extracts and prepared saves that are outside this repository.

## Credits and map data

Earth by Andris, World Railways and Airfields by Chrissi / MoRe Innovations, and their dependencies are distributed separately.

Railway and map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via [Geofabrik](https://download.geofabrik.de/). The derived map databases are available under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Airport and runway data also use [OurAirports](https://ourairports.com/data/). See [source notes](central/sources.md) and the [international manifest](worldpilot/results/panel.json).

[Download on Vintage Story Mod DB](https://mods.vintagestory.at/earthtransport)
