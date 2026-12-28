# Earth Transport

**649 critical rail sections at 1:10** · [Explore maps and driven profiles](worldpilot/Critical.html) · [Game tests, accuracy and limits](worldpilot/Critical.md)

**Bridge and tunnel tests at 1:10** · [Compare saved rail and elevation](worldpilot/Crossings.html) · [Results and limits](worldpilot/Crossings.md)

**International tests at 1:10** · [Automatic terrain placement](worldpilot/Automatic.md) · [Measured route comparison](worldpilot/Automatic.html)

**Terrain trial 1:10** · [Play the separate preview](worldpilot/Play%20Terrain%20Trial.cmd) · [Compare routes](worldpilot/Terrain.html) · [Locations and test coverage](worldpilot/Terrain.md)

**1:10 driving trial** · [Play European Railways](drive/Play%20European%20Railways.cmd) · [Driving instructions and test results](drive/README.md) · [International pilot](worldpilot/README.md)

**Earth scale preview 0.11.0** · [Server ZIP](adaptive/dist/earthtransport_0.11.0.zip) · [Compare station and airport locations](adaptive/ScaleLookup.html) · [Setup and limits](adaptive/README.md) · [Server trials](adaptive/results/live.json)

New Earth worlds can use 1:5, 1:10, 1:25, 1:50 or 1:100. The patch follows mapped bridges and tunnels where terrain allows. Choose 1:5 or 1:10 for the most complete network. Smaller maps share stations and can run out of runway space.

**Central Europe on demand 0.10.0** · [Original 1:10 patch](west/dist/earthtransport_0.10.0.zip) · [Offline atlas](west/CentralEurope.html) · [Player guide](west/README.md)

**Central Europe 0.9.0** · [Play the border demo](central/Play%20Central.cmd) · [Offline atlas](central/Central.html) · [Player guide](central/README.md) · [New-world patch](central/dist/earthtransport_0.9.0.zip) · [Catalogue checks](central/results/catalog.json) · [Generation progress](central/Check%20Progress.cmd)

The catalogue covers the Baltics, Poland and four border routes toward Dresden, Frankfurt (Oder), Ostrava and Žilina. The game builds infrastructure as terrain loads. The separate CentralNetwork lab checks placement, alignment and routing. Earlier saves retain their original launchers and patch versions.

**Baltics and northeast Poland 0.8.0** · [Play Europe](europe/Play%20Europe.cmd) · [Offline atlas](europe/Europe.html) · [Player guide](europe/README.md) · [Network checks](europe/results/review.json)

Includes the Baltic network and the first Polish corridor through Trakiszki, Suwałki and Augustów to Białystok. Try `/etroute Vilnius > Białystok` for the five changes, or `/etdepots` for the three turntables and two reversing triangles. Use the separate launchers to keep the prepared saves on their matching builds.

**Baltics 0.7.1** · [Play Baltics](complete/Play%20Baltics.cmd) · [Offline atlas](complete/Baltics.html) · [Player guide](complete/README.md) · [Network checks](complete/results/review.json)

The prepared world covers Latvia, Estonia and Lithuania with 519 named rail sites, 1,205 sections and 160 airfields. Two mapped turntables and two inferred reversing triangles have water and coal service. The patch uses the existing generators and disables vanilla ruins and lore structures.

## Earlier builds

[Baltic depots 0.7.0](depot/README.md) demonstrates two turntables, two reversing triangles and four coal and water service tracks. [Play the prepared world](depot/Play%20Depots.cmd) · [Depot atlas](depot/Baltics.html) · [Network checks](depot/results/review.json)

[Baltic accuracy build 0.6.0](precision/README.md) covers Latvia and selected areas of Estonia and Lithuania. All 545 built sections passed route checks in both directions. [Play the previous world](precision/Play%20Precision.cmd) · [Accuracy comparison](precision/results/comparison.json)

The [earlier Baltic preview 0.5.0](baltic/README.md) remains available with its original stations and a separate save.

[Regional 0.4.0](regional/README.md) includes the verified Latvia network, all 59 airfields and a rail crossing to Valga, Estonia. [Play Latvia and Valga](regional/Play%20Latvia%20and%20Valga.cmd) · [Regional route planner](regional/Regional.html)

For the nationwide save with ruins and story structures disabled, see [Latvia 0.3.0](latvia/Results.md), [network map](latvia/Network-revised.html) and [separate launcher](latvia/Play%20Latvia%20Network.cmd). The [earlier exploration save](latvia/README.md) remains separate.

## Original Riga pilot 0.1.0

This is an opt-in compatibility mod for a disposable Earth 1:10 world. It supplies one airfield, two station locations and one connection. While active it suppresses the other procedural airport and rail plans **worldwide**. Keep the original generators installed. Never add World Railways to a valued save.

## Play the prepared copy on this PC

1. Close other instances of Vintage Story. Run **Play Riga.cmd**. It uses the separate profile at `%LOCALAPPDATA%\EarthTransport\Riga-0.1.0`. A fresh profile may ask you to sign in. Your normal settings, saves and mods are separate.
2. Choose Singleplayer and open the only world, **A new world** (file `RigaPilot.vcdbs`). It was generated in survival with seed 715191. The data cache includes Riga. Exploring farther may download other Earth tiles.
3. Try `/earthtransport` for the saved records. Its coordinates are absolute server positions. Use the commands below for travel with admin privileges. Keep a little clear of active tracks.

| Destination | Command |
|---|---|
| RIX runway | `/earth tp 56.920752 23.970711` |
| Rīga Centrālā | `/earth tp 56.94640 24.12291` |
| Vagonu parks | `/earth tp 56.9440222 24.1569528` |

The generators also offer `/airfield tp` and `/rnr worldgen list`. The test save has two named stations with standard-gauge track. No train or aircraft is supplied. The runway is for small planes. Aircraft add-ons can be installed separately.

## What was verified

Vintage Story 1.22.8 dedicated server, Earth 2.2.1, Cylinder World 1.1.2, Hydrology 0.6.2, Rust & Railroads 3.2.0, World Railways 0.42.0, Vintage Planes 0.2.42, Airfields 0.2.12. Exact filenames and checksums are in versions.json. Use these builds for this experiment.

- The original airfield job built a 320 × 28 block north–south runway and seven buildings. A server test sampled its centre and positions 150 blocks to either side along the runway.
- World Railways built two full stations, a 313-block connecting section with zero reported gaps, and the station approaches. Vagonu parks was adjusted eight blocks south by the generator. A small terminus halt lost its only named stop in early tests, so both sites use the full station layout.
- The test probe verified rail blocks at 51 of 51 graph nodes. Rust & Railroads found a 34-node route of approximately 376 blocks between named stops in each direction. The same checks passed after restarting without queuing construction. A separate fresh world with the toggle off started without the pilot. See tests/Results.txt.
- These checks ran headlessly. The client, driving a train, flying a plane, multiplayer and other seeds remain untested. Initial terrain generation caused occasional server ticks around one second.

## How it works

EarthMapSystem.ParamsReady supplies the active EarthParams. The patch uses BuildGeometry, FromGeo and ToGeo to project and check the three coordinates. A fresh Earth world must have earthTransportRiga enabled and match the 1:10 scale. The pilot writes a save marker so it can resume on reload. An unmarked existing world is ineligible.

The generator DLLs expose public planning methods and construction jobs. I found no documented external geographic plan provider. Harmony prefixes intercept the public SiteGrid and NetworkGrid lookups, including the area and directional queries, for the selected pilot world. The original map-region decisions, shared reservations, terrain work, construction jobs, registries and train routing stay in the original mods. This integration is version-sensitive. The patch ZIP contains no original mod DLLs, textures or source. It is a local experiment. Check compatibility with the authors before publishing.

The locations are a fixed sample. Track alignment is computed by World Railways, and the airport uses an axis-aligned generator template with gameplay width. There is no global dataset, exact track trace, real airport building model or arbitrary runway heading support yet.

## Rebuild and reproduce

From PowerShell 7 in this directory, use `./Build.ps1 -Test` with the original ZIPs in .work/mods, or supply -Mods with their directory. The build uses the installed .NET SDK compiler and the game's .NET 10 runtime. Only dist/earthtransport_0.1.0.zip is the patch. The probe stays outside the ZIP.

The following tests use the adjacent VS-Lab harness and a fresh local server profile. Launch waits only for process startup. Check waits for the result. If a check fails, stop the profile before trying again.

```powershell
./Build.ps1 -Test
try {
    ./tests/Launch.ps1
    ./tests/Check.ps1
    ./tests/Launch.ps1 -Resume
    ./tests/Check.ps1 -Restore
} finally { ../VS-Lab/Lab.ps1 stop -Profile EarthTransportRiga }
try {
    ./tests/Launch.ps1 -Inactive
    ./tests/Check.ps1 -Inactive
} finally { ../VS-Lab/Lab.ps1 stop -Profile EarthTransportOff }
```

For another fresh dedicated test world, merge Riga-WorldConfig.json into the WorldConfig object of a newly generated serverconfig.json before the first world start. It includes the required WorldConfiguration.earthTransportRiga boolean and disables automatic railway pregeneration. Leave both generators enabled. On a new singleplayer Earth 1:10 world the intended setting is Earth Transport · Riga pilot under Transport. The supplied save is already enabled. The client menu has not been checked.

## Data and mod credits

- [OurAirports, EVRA](https://ourairports.com/airports/EVRA/changes.html) and [runway data](https://ourairports.com/airports/EVRA/runways.html), public domain.
- Rīga Centrālā coordinates from [OpenStreetMap node 7799405223](https://www.openstreetmap.org/node/7799405223) via [Mapcarta](https://mapcarta.com/N7799405223). © OpenStreetMap contributors, [ODbL](https://www.openstreetmap.org/copyright). [Vagonu Parks station coordinates](https://en.wikipedia.org/wiki/Vagonu_Parks_Station).
- [Earth by Andris](https://mods.vintagestory.at/earth), [World Railways](https://mods.vintagestory.at/show/mod/78895) and [Airfields](https://mods.vintagestory.at/show/mod/79026) by Chrissi / MoRe Innovations.
