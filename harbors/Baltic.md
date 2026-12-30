# Baltic harbor trials · 0.12.2

The first Baltic test used a fresh Vintage Story 1.22.8 server with Earth 2.2.1, scale 1:10, seed 715191, Ships 0.1.7 and Sea 0.6.4. The build used normal site selection and added test-only survey requests, chunk retention and berth exports. The [nine new port profiles](data/baltic/README.md) use the same pinned regional map snapshots as the railways.

| Region | Sites built | Berths | Median displacement | Maximum |
| --- | ---: | ---: | ---: | ---: |
| Estonia | 6 | 9 | 237 m | 456 m |
| Lithuania | 3 | 3 | 319 m | 343 m |
| Latvia | 11 | 15 | 235 m | 1,284 m |
| Total | 20 | 27 | 277 m | 1,284 m |

[Geographic offsets](BalticAccuracy.md) compare the landward end with the selected map feature. The second berth shares its group's survey feature. The distances do not measure agreement with individual real quay walls. All 15 Latvian berths retained the previous trial's placement and footprint. The Klaipėda survey needed its third mapped candidate and found space for one safe berth out of a target of two. The existing Ventspils group retained two of its three target berths.

## Vessel and persistence checks

The [ship probe](ships/README.md) exercised the native caravel at all [27 berths](results/baltic/ports.json). It recorded [27 launches and returns](results/baltic/ships.json), 54 ladder access checks, no groundings and 972 clear sampled headings. Forward travel was 31.46–31.66 blocks. Vessels reversed to within 0.36 blocks of their starting position. These local tests do not cover a continuous turn, ship traffic or an entire sailing route.

The game generated harbors concurrently with railway and airfield controls. Requests for new terrain are staggered, terrain sampling is split across callbacks, and search runs off-thread on a private depth grid. All game access remains on the server thread. The longest measured harbor callback was 271.40 ms. The previous 0.12.1 run had a worst full-server tick of 1.554 s. This run recorded 1.251 s during active testing and 5.244 s during the final save. Region counts and workloads differed, so these timings cannot isolate the change's impact. There can still be pauses and a remote survey may wait for terrain.

## Client trials

The original lab click could reach a hotbar slot when the operating system pointer happened to rest there. The [new client procedure](tests/client/README.md) holds the in-world mouse button after HUD routing for 2.2 seconds. It still uses the game's normal held-item handling, client network messages and Ships server-side launch rules. It does not exercise the physical mouse or GUI hit testing.

The [four client launches](results/baltic/charters.json) at Rīga, Ventspils, Tallinn and Klaipėda each consumed one survival charter with an empty inventory cursor and replicated the same new ship on both sides. The largest center offset was 0.007 blocks. In an earlier session the client also walked from the marked planks at Tallinn onto the caravel. That session used the same dock generator and the earlier chest check. The 0.12.3 release removes the prototype chest transfers and keeps the tested dock layout and ship access.

The [restart checks](results/baltic/controls.json) found no mismatches in 30,057 saved block comparisons, including 8,007 industrial facility blocks. The same catalogue fingerprints as the 0.11.20 baseline and the two successful routing commands did not establish that every physical rail block survived. The strict first-reload rail test **failed**. It found nine missing rail blocks among 36 saved positions on the German control route. The rail generator detected two incomplete columns at Mettlach and restored the station on a player visit in the client copy. All [36 positions](results/baltic/rail-recovery.json) then contained rail mod blocks and both route queries reported 241 blocks. The original failure remains in the results. The first client shutdown overlapped saving and the next inspection still found nine missing blocks. After a second visit and a confirmed completed autosave, the [final restart](results/baltic/rail-recheck.json) found all 36 rail blocks before further player travel. The cause of the original loss remains unknown.

## Reproduction

Follow the [private lab guide](lab/README.md) with the following port order.

```powershell
$ports = 'tallinn,muuga,paldiski,parnu,kuivastu,virtsu,klaipeda,sventoji,nida,riga,liepaja,ventspils,jurmala,skulte,mersrags,salacgriva,pavilosta,roja,engure,kuivizi'
```

The following checks use the exported results and require no game installation. The default `baltic.py` check and the lab's strict verification fail on the first reload recorded above. The separate `--check-recovery` check covers the same berths and tests the subsequent rail repair in the client copy.

```powershell
dotnet run --project harbors/tests/HarborTests.csproj
python -B harbors/data/baltic/test_profiles.py
python -B harbors/data/industry/test_profiles.py
python -B harbors/ships/verify.py harbors/results/baltic --baltic --require-industry
python -B harbors/tests/baltic.py --check-recovery
python -B harbors/tests/baltic.py
python -B harbors/accuracy.py harbors/results/baltic/ports.json
```
