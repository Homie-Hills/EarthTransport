# European Railways at 1:10

Run [Play European Railways.cmd](Play%20European%20Railways.cmd), open **Singleplayer** and select **Earth Transport · European Railways 1:10**. Vintage Story 1.22.8 uses a dedicated data folder at `D:\VintageModding\EarthTransport\European-Railways-1-10`. Sign in if prompted. The profile contains Earth Transport 0.11.0 and its [seven dependencies](../versions.json). Keep the same versions for this world. Please leave the test folders out of Mods.

### Drive a Rocket

Start at Hojsova Stráž-Brčálník for the long tunnel. Each test locomotive is parked about four blocks from a station exit. Check boiler pressure and the regulator readout before moving. Keep water and fuel topped up. A fire can burn down while you explore.

1. Get on the locomotive and aim at the brake lever. Left-click until released.
2. Right-click the regulator once to select one quarter forward. Watch the track and the speed.
3. To stop, left-click the regulator back to shut. Right-click the brake lever to apply it. Allow room before the station.
4. To back up, stop first. From shut, left-click the regulator to select reverse and release the brake. This reverses travel with the locomotive still facing the same way.

Use `/etfind Mettlach`, `/etfind Hojsova` or `/etfind Hämerten` and enter the returned `/earth tp` command for a station. These routes are separate demonstrations. Additional lines and airports generate on demand. Use `/earthtransport` for world status and `/etroute Hämerten > Schönhausen (Elbe)` to check routing.

These shortcuts target the original parking coordinates. Earth chooses the surface height, so look beside the track and below nearby slopes. The coordinates stay fixed after you move a train.

| Starting point | Chat command |
|---|---|
| Hojsova Stráž-Brčálník | `/earth tp 49.189216 13.223198` |
| Mettlach | `/earth tp 49.491749 6.598392` |
| Hämerten | `/earth tp 52.599692 11.975265` |

### What ran

Three uncoupled Rocket steam engines ran in the dedicated server under automatic control. The lab filled and lit each boiler, then operated the regulator and brake. The trains moved under Rust & Railroads physics. The test used loaded track columns, with no riders, wagons or manual speed changes. It did not measure client frame rate, passenger behavior, extremely long trips or chunk loading ahead of a moving player.

| Section | Constructed feature | Segments out and back | Moving samples under cover or above water |
|---|---|---:|---:|
| Hojsova Stráž-Brčálník to Špičák | 150 blocks of tunnel | 24 + 24 | 154 + 149 |
| Mettlach to Besseringen (Saar) | Three bores totaling 72 blocks | 12 + 12 | 67 + 69 |
| Hämerten to Schönhausen (Elbe) | 45 trestle blocks across the Elbe | 59 + 59 | 29 + 29 |

All six passes reached the last segment, used water and stopped within five blocks of the destination portal. Total sampled travel was about 2,218 blocks. Cover and water counts are time samples. The feature lengths are from the [construction report](../adaptive/results/live.json). That world also contains Bartnica to Świerki Dolne, where the terrain produced a cutting at 1:10. It was excluded from the tunnel drives.

[Driving telemetry](results/RailSteamA-21672.json) · [Save fingerprint at staging](results/save.sha256) · [European plans and limits](../adaptive/README.md)

The first restart exposed a lost boiler refill on stationary trains. The preparation tool now marks each engine's chunk for saving. A [fresh refill](results/RailPlayerB-9816.json) and [read-only check of engine state on restart](results/RailPlayerB-39328.json) verified all three engine IDs and positions, full brakes, water above 299 units and a default spawn at 2047883, 190, 454376. These changes apply to the prepared save. They do not change how the railway mod persists later player interactions.

### Recheck

Run `python -B drive/verify.py` from EarthTransport to check the recorded passes. For a new test, use `drive/Build.ps1`, then `drive/Prepare.ps1` with a fresh Rail profile and the stopped WestBore10 lab, then `drive/Run.ps1` with the same profile. The Steam mod is for isolated test worlds only. Staging copies a stopped save after a parking run and a separate restart check. It refuses to overwrite the player profile.
