# Central generation trials · 27 December 2026

The isolated headless labs used the same 34 selected placements, including four airfields. Times run from the server's initial decision count to the last recorded placement. They exclude startup, connection repairs, shutdown and restart verification. The log timestamps for the start have one-second precision.

| Lab | Terrain workers | Concurrent jobs | Placed | Last rail decision | All decisions |
| --- | ---: | ---: | ---: | ---: | ---: |
| CentralFinal | 1 | 3 | 34 | 136 s | 178 s |
| CentralSpeed4 | 4 | 4 | 34 | 130 s | 236 s |
| CentralSpeed2 | 2 | 4 | 31 | 120 s | Terrain loop, server exited |
| CentralSpeed1 | 1 | 4 | 34 | 140 s | 229 s |

Each configuration ran once on C:. Background disk and CPU load varied. The last two trials included the database guard and connection tuning. These small runs did not activate the bulk queue ordering. They give no evidence for increasing the concurrency limits on D:. Treat the terrain failure as an observed failure of that run. Its exact cause is unknown.

The full extension uses the same input catalogue, placement logic and route checks. The queue comparison measures locality before runtime dependency checks. It cannot predict elapsed time. The rolling speed in [Check Progress](../Check%20Progress.cmd) excludes restored decisions. Its estimate covers generation only.

## Saved-world checks

The original trial was missing 84 of 737 rail blocks on the first inspection. The single-terrain-worker, four-job trial was missing 47 of 738. Native restoration rebuilt eight sites and sections in the latter. Its [restart audit](speed1-restart.json) found all 738 nodes in 224 columns and passed all 26 directional checks. The 13 selected sections had a median deviation of 13.12 blocks and a 95th percentile of 51.90. These results cover that trial only.

## Continuation queue

The 10:21 local restart on D: retained all 229 previously reported placements in the registry. The save and WAL were copied together before SQLite checkpointed all 4,825 pending frames. Targeted quick checks passed on game and player data. The sample covered 41 rail chunks and the corresponding map chunks. The full block-by-block audit runs after generation.

The exported queue contains all 11,544 selected jobs and three extra station dependencies exactly once. Of 11,398 section-to-endpoint pairs, 10,099 are within ten queue positions, up from 3,576. The median gap fell from 17 to 2. The last 341 positions contain 16 airfields, down from 332. A blocked station, a busy area or a pending prerequisite can change the actual order.

Between 10:22:42 and 10:27:08 local the new run logged 50 fresh decisions, including 28 station jobs, 20 rail sections and two airfields. Forty-nine placed and one airfield was skipped. The rate from the first to the last event was 11.07 decisions per minute, compared with 9.78 over 198 fresh decisions before restart. These are different workloads and sample sizes. The first autosave completed at 10:26:56 with 7,904 off-thread chunks and generation continued. This sample does not establish a sustained speedup or long-term stability.
