# Earth Transport · Baltic harbors

See the [0.13.0 world preview](World.md) for worldwide coverage, country pages and in-game test results. The instructions below describe the published Baltic release.

The experimental 0.12.3 release covers 20 mapped ports on the Earth 1:10 map. Use `/etharbor EE`, `/etharbor LV` or `/etharbor LT` to list local names. Use `/etharbor Tallinn` or `/etharbor Klaipeda` to find a particular berth.

| Country | Commercial | Other ports |
| --- | --- | --- |
| Estonia | Tallinn, Muuga, Paldiski | Pärnu, Kuivastu, Virtsu |
| Latvia | Rīga, Liepāja, Ventspils | Skulte, Mērsrags, Salacgrīva, Pāvilosta, Roja, Jūrmala, Engure, Kuiviži |
| Lithuania | Klaipėda | Šventoji, Nida |

See [the Estonia and Lithuania sources](data/baltic/README.md) and [measured bank positions](BalticAccuracy.md). The package includes the railway and airfield generators. Vehicles come from their respective mods.

## How commercial ports take shape

The [industrial map compiler](data/industry/README.md) uses nearby berths, cranes, port areas and buildings to score six locations per port. It chooses a cargo theme, an expansion direction and a size budget. A real berth tag or crane is evidence for a site. The game builds a compact period interpretation, so its structures, loading arrangements and capacities are approximate.

Each pier uses its own shoreline, road landing and clear ship maneuvering space. The planner prefers parallel piers near 40 blocks apart and can turn around a corner on irregular coastlines. If the first survey leaves berths unbuilt, a second window centered on the first pier can reveal more usable shoreline. The planner stops short of the target when the remaining options would obstruct other infrastructure or run aground.

Working aprons attach to a pier and stand on oak piles. The layout adapts to available space along the bank. The transit sheds have walk-through loading bays, pitched roofs and storage areas. The treadwheel cranes, stacked goods and tanks are decorative. Players load and unload their own cargo by hand. The generator builds no roads.

## Try a caravel

Use a **fresh Vintage Story 1.22.8 Earth 1:10 world** in a separate profile. Keep existing saves with their original patch. Install the [seven pinned dependencies](../versions.json) and follow the [Earth Transport setup](../README.md). Use just the new Earth Transport ZIP in place of any older Earth Transport ZIP. Existing 0.12.0 piers are preserved. They do not receive automatic expansions. Add [Ships](https://mods.vintagestory.at/show/mod/76802) and [Sea](https://mods.vintagestory.at/show/mod/76798) for the [tested maritime setup](ships/README.md). The pier uses vanilla blocks and has no dependency on a test mod.

1. Under Transport enable **Earth Transport · Central Europe on demand**. This also disables random transport generation, vanilla ruins and lore structures.
2. Run `/etharbor` for the port list or `/etharbor Riga` to find Rīga. Travel within 320 blocks on each map axis of a mapped site to start a survey. Administrators can also run `/etbuild harbor Riga` from a distance.
3. Repeat `/etharbor Riga` after construction. The reported Earth teleport command now points near the launch marker. For other berths use the numbered names listed in the reply, for example `/etharbor Liepaja-2`. A survey can choose an alternate site. If every candidate is unsafe the port is deferred. An administrator can retry after an obstruction has cleared.
4. Walk toward the end of the pier. Stand on the **single pale birch plank**, look squarely right across the open edge and use the caravel charter. The pair of pale planks a little closer to shore marks the ladder. Move forward toward it.
5. At the helm, furl the sails, raise the anchor if necessary and press Ctrl. Use W and S for slow forward and reverse travel. See the [Ships controls and launch instructions](https://mods.vintagestory.at/show/mod/76802).

![The caravel lies parallel to the pier. The single pale plank is for launch and the paired planks are for boarding.](berth.svg)

## What the generator checks

The [Latvian catalogue](data/README.md) contributes 53 mapped starting points and [the northern and southern additions](data/baltic/README.md) contribute another 45. The patch projects them using the active Earth geometry. On demand it surveys one 9 × 9 chunk area at a time. It requests at most four columns per normal callback, samples depth in batches, and searches for berths on a worker using a detached depth grid. The server checks live blocks and commits each berth separately. It samples actual water heights and terrain, scores possible bearings by proximity and length, then checks the live blocks before writing. A commercial pier is at least 44 blocks long, a smaller pier at least 36. All are five blocks wide. The deck follows the local water level and the posts reach the bottom.

The berth needs four blocks of water, clear overhead space for the mast and a 32 × 33 block maneuvering area. A nine-block-wide depth check must lead to the surveyed boundary. This screens out enclosed basins within that window. It cannot guarantee an entire voyage, clearance under distant bridges or a usable approach in later ice. The pier avoids land claims, planned rail corridors, station and airfield areas and existing shared reservations. It can replace ordinary grasses and aquatic plants at the pier. It never dredges a river or levels the bank.

The server stores accepted berths in the world save. Repeated requests return the recorded position, so restarting or breaking a plank will not regenerate a dock. A survey can take longer when Earth needs new elevation tiles.

## Integration with planned Earth roads

Earth 1.23 was unavailable for this trial. These are proposed integration points on the Earth Transport side. The current build targets Earth 2.2.1. It makes no changes to Earth road generation or pathfinding.

A server adapter can obtain `EarthTransport.Latvia.LatviaSystem` and use the following on the main server thread.

- Read `Harbors` after startup to see restored and newly committed sites. Listen to `HarborPlaced` for new construction.
- Subscribe to `AcceptHarbor` before the first survey. Return false if the proposed pier, approach or basin overlaps a planned road or a low bridge. Each subscriber must agree. The callback should be quick and free of side effects because many proposals can be evaluated.
- Use `Dock.RoadEnd` as a candidate pathfinding destination on land. Its X and Z are absolute world block coordinates. Survey the actual bank for grade and connect from inland, opposite the offshore vector (dx, dz). The deck block is at y.
- Enumerate `Dock.Footprints()` for each berth including siblings, or inspect `Dock.Yard?.Bounds(dock)` for its optional working apron. The planner evaluates the bare pier and candidate aprons before committing one layout. The apron, `Deck`, `Approach` and `Basin` are half-open rectangles [x0,x1) × [z0,z1). Earth Transport publishes them through the existing rail and airfield reservation lists with owner `earthtransport:harbor/<id>`. The shared 2D lists conservatively exclude any overlap. A future height-aware planner should keep supports outside the channel and the underside of any overhead span at or above `BridgeFloorMinY`.

## Build and reproduce

From the repository root on Windows with the [build prerequisites](../README.md#build-from-source), run these commands in PowerShell 7. The standalone planner tests target .NET 8.

```powershell
./latvia/Build.ps1 -Harbors -Mods "$env:APPDATA/VintagestoryData/Mods"
dotnet run --project harbors/tests/HarborTests.csproj
```

The development build is `harbors/.work/preview/dist/earthtransport_0.13.0.zip`. The ordinary `-Snapshot` build still selects the original 0.11.20 patch.

For disposable servers only, build with `-HarborLab` instead. See the [lab guide](lab/README.md) and [caravel probe](ships/README.md). The lab variant pins test chunks and exports berth positions. The player build contains neither the export nor the automated vessel driver. See the [Baltic trials](Baltic.md) and [previous terminal tests](Commercial.md). The [original pilot results](Results.md) cover 0.12.0.
