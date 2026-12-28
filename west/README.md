# Earth Transport 0.10.0 · Central Europe on demand

[Server mod](dist/earthtransport_0.10.0.zip) · [Offline atlas](CentralEurope.html) · [Connectivity](results/connectivity.json) · [Source audit](results/catalog.json) · [Rebuild](Build.md)

## Play

Use Vintage Story 1.22.8 with the [pinned mods](../versions.json) and this server ZIP. Use a separate mod profile with one Earth Transport version. Select **Earth Transport · Central Europe on demand** in a **new Earth 1:10 world**. The 0.9 bulk-generation lab and earlier worlds retain their own catalogue and matching patch. The new version checks the saved revision on load. No existing world is migrated.

World Railways and VP Airfields still survey and build their own infrastructure. This patch supplies the real-world locations and track guides. Random transport outside the catalogue, vanilla ruins, ruined villages and lore structures are disabled. Lore creature settings are unchanged.

Exploration triggers nearby discovery. The mod starts without a priming queue. Search the [offline atlas](CentralEurope.html) or use `/etfind` to see a site's status and teleport command. Live train routing needs actual built track.

| In-game command | Effect |
| --- | --- |
| `/earthtransport` | Show catalogue totals and built counts |
| `/etfind Berlin Hauptbahnhof` | Look up a station |
| `/etfind LKPR` | Look up an airport |
| `/etbuild Praha hlavní nádraží` | Request one station |
| `/etbuild Falkensee > Seegefeld` | Request both stations and the mapped section between them |
| `/etbuild Rovinka > Miloslavov` | Include intermediate stations and sections on the shortest mapped route |
| `/etbuild LZPP` | Request Piešťany Airport |
| `/etbuild status` | Check pending jobs, session counts and the last four problems |
| `/etbuild cancel` | Clear waiting requests, allowing current native work to finish |
| `/etroute Rovinka > Miloslavov` | Search the live Rust & Railroads graph |
| `/etdepots` | Check installed facilities |

The build commands require the server-control privilege. Use exact station names or unambiguous aliases, and airport codes for airfields. The queue accepts 512 pending jobs. Use shorter legs for long trips. The queue is held in memory. After a restart, request an unfinished route again. Already placed and pending targets are skipped. Requests on separate networks are refused. Native terrain and reservation checks can reject jobs. A successful queue request alone does not establish train connectivity.

For long journeys, the atlas gives a sequence of shorter commands. Wait for the current leg to finish before submitting the next one. The atlas shows the planned path. Use the live route search to check what trains can actually traverse.

## In-game sample

A private dedicated Vintage Story server started with zero built sites and processed 12 requested jobs. The [first run](results/demand.json) placed seven rail sites, four sections and Piešťany Airport. The [restart](results/demand-restart.json) read all 171 rail nodes from disk with none missing, retained the airport placement and queued no duplicate work. All three routes passed in both directions before and after restart.

| Built section | Median distance to guide in blocks | Maximum in blocks |
| --- | ---: | ---: |
| Falkensee – Seegefeld | 7.77 | 15.02 |
| Zeleneč – Mstětice | 16.22 | 21.08 |
| Rovinka – Nové Košariská | 12.69 | 19.87 |
| Nové Košariská – Miloslavov | 21.36 | 43.27 |

The Slovak route used both sections in one request. The measurements cover the four track interiors, sampled at intervals of at most four blocks. The test used server commands and native train routing. It did not cover manually driving a train, flying a plane or testing every site.

## Coverage

| Country | Named rail sites | Connected to Rīga in plan | Airfields | Mapped main track within 20 blocks of a guide |
| --- | ---: | ---: | ---: | ---: |
| Germany | 7,995 | 7,564 | 880 | 96.89% |
| Czechia | 2,774 | 2,757 | 278 | 98.58% |
| Slovakia | 978 | 918 | 118 | 98.59% |
| Poland | 3,512 | 3,347 | 335 | 97.97% |

All seven countries together have 15,778 named sites, 7,655 intermediate or border sites, 24,194 rail sections and 1,771 airfields. Every listed station has a link. The 139 components include separate narrow-gauge and heritage operations as well as possible source gaps. All 44 new frontier links are on the main network. The [unmatched records](results/unmatched.csv) include 542 source objects across Poland, Germany, Czechia and Slovakia. Multiple objects can refer to one station. This is national coverage of the selected railway and fixed-wing categories, with omissions.

The [independent audit](results/catalog.json) compares the projected plan to mapped ways in both directions. Within Germany, Czechia and Slovakia, 95% of guide samples are within 0.77, 0.82 and 0.78 blocks respectively of mapped rail. The median named station shift is zero in all three. The 95th percentile station shifts are 115, 63 and 66 blocks respectively. Clearance constraints in dense yards account for large displacements. The audit flags 3,613 station shifts over 25 blocks, 199 endpoint offsets over 25 blocks and 52 mixed-gauge references. Native construction can add detours for grades, terrain, switches and reservations.

[Depot screening](data/screening.csv) uses bulk map evidence first and branching geometry and siding length as secondary evidence. Of 118 candidates, 54 have mapped evidence and 64 are inferred turning triangles. The native terrain survey determines which can actually be installed.

Railways, facilities, boundaries and supplementary airport geometry © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). See the [German archive](germany/README.md), [Central sources](../central/sources.md), [OurAirports](https://ourairports.com/data/), [Latvian public data](https://data.gov.lv/dati/dataset/dezlcela-stacijas-un-pieturas-punkti) and [pilot build](../europe/Build.md).
