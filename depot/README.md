# Earth Transport 0.7.0 · Baltic depots

[Play the prepared world](Play%20Depots.cmd) · [Open the depot atlas](Baltics.html) · [Patch ZIP](dist/earthtransport_0.7.0.zip) · [Test results](results/review.json)

Close Vintage Story, run **Play Depots.cmd**, then open **Singleplayer → Latvia 1-10 | Earth Transport**. This new copy has its own profile at `%LOCALAPPDATA%\EarthTransport\Depots-0.7.0`. It does not update earlier saves. Sign-in may be required.

Use `/etdepots` for live facility status and `/etfind Saurieši` for the station's Earth teleport command. In the [atlas](Baltics.html), open the depot selector and choose a station. The detail view shows the track layout, coal and water stops, and either a crank or three switches. Bring a short standard-gauge steam engine and a compatible tender.

| Station | Facility | Direction from platform |
|---|---|---|
| Saurieši | Turntable | East |
| Liepāja | Turntable | West |
| Skulte | Reversing triangle | North |
| Alūksne | Reversing triangle | North |

These are gameplay additions at surveyed stations. The equipment and service tracks are designed for the game. They are not a historical inventory of real depots.

## Service the locomotive

Drive beyond the terminal platform. The first service point is the water tower, 52 blocks from the station centre. The coal stage is 16 blocks farther along. Both start with a quarter of their native capacity. The stock is finite and persists between sessions.

Stop with the engine centred under the water tower until the boiler takes water. Move the **tender** under the coal stage to take fuel. The tested Rocket engine receives water, and its tender takes coal. A firebox alone cannot receive coal directly from this stage. The native mod handles transfers. An empty tower or stage needs refilling.

## Turn an engine

**Turntable** · Uncouple the engine, drive slowly onto the 26-block bridge and stop in the middle. Make sure the whole vehicle is on the bridge. Use the crank beside the approach four times in the same direction, letting each movement finish before starting the next. Each step selects the next of four track axes. The fourth step brings the bridge back into line with the approach, with the engine facing the station. Drive forward to return. The other three tracks are short radial stubs with buffer stops.

**Triangle** · Use the switch stands while the junctions are clear. Start with the near turnout set straight. Set the far turnout for the curve when coming back from the straight tail. Set the side turnout for the arm nearest the station when leaving the side tail.

1. Drive straight past the far switch and stop clear of it before the buffer.
2. Back through the far curve onto the side tail. Stop once the engine clears the side switch.
3. Drive forward along the other curve and return to the station. Reset the far switch for straight running.

The two tails provide about 24 blocks of track beyond the turnouts. The test used a single uncoupled locomotive. Allow for the vehicle's full length and stopping distance.

## Scope and evidence

The prepared world keeps the 0.6.0 network and adds four depots. It still has 239 named rail sites, 545 built sections and 65 airfields. The remaining 660 mapped sections are outside the verified build. The capital test areas and some freight branches remain separate. Ruins, ruined villages, story locations and lore dungeons remain disabled.

The [movement trials](results/Drive.json) used a live Vintage Story 1.22.8 dedicated server. The lab spawned a Rocket tender and locomotive separately and supplied speed and switch commands. Native train physics, fuel and water handling, switches and turntables performed the movements. No player-operated client, full consist or aircraft was tested. The [second inspection](results/Audit.json) checked physical rails, controls, buffer stops and supply stocks after a restart.

For a **new world** use [the patch](dist/earthtransport_0.7.0.zip) with the [seven pinned dependencies](../versions.json), the [Earth 1:10 preset](../latvia/Latvia-WorldConfig.json) and **Earth Transport · Baltics (preview)** enabled. Keep old saves on the matching patch. In new worlds the depot system waits for the native station to be placed, then checks the actual spare exit and terrain before building. A site may be skipped. The prepared world includes the earlier [Baltic accuracy build](../precision/README.md) and its lab repairs.

[Engineering notes](Build.md) · [All rail sections](results/sections.csv) · [Turning audit](results/turning.csv) · [Original accuracy comparison](../precision/results/comparison.json)

The [underlying network](../precision/data/network.json) and atlas use © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). See the [source notes](../precision/README.md) for Geofabrik, OurAirports and Latvian data credits.
