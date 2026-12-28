# Build Earth Transport 0.9.0

Run the commands in one PowerShell 7.4 or newer session from the **EarthTransport** directory. For a package from the supplied catalogue, go straight to [Package the mod](#package-the-mod). To reproduce the catalogue, use a separate working copy. The scripts replace generated files in `central/data`, `central/results` and `central/dist`. Keep [ids.json](data/ids.json) so existing sites retain their permanent IDs.

## Inputs and storage

Keep the [0.8.0 pilot](../europe/Build.md), its archived results and the earlier regional and Baltic data in their original project directories. The compiler imports the Baltic airfield rules, reads the pilot catalogue and preserves all 1,254 pilot sections. The atlas reads the pilot audit CSVs and review. No running game or world save is needed for these steps.

The five dated [Geofabrik sources](sources.md) occupy 4.01 GB. Allow another 148 MB for the compact PBFs and JSONs, 29 MB for depot caches and space for temporary files. A 5 GB working budget covers this stage. On a slow disk, copy just the five `*-transport.osm.pbf` files and their five matching `PL.json`, `CZ.json`, `SK.json`, `SN.json` and `BB.json` files to an SSD after extraction. Set `$cache` to that directory for the later commands.

The reference environment uses Python 3.12 with NumPy 2.5.5, SciPy 1.18.1, NetworkX 3.7, Shapely 2.2.0, osmium 4.4.0 and requests 2.34.2. The setup below uses `uv` only when creating an environment.

```powershell
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$env:PYTHONUTF8 = '1'
$lv = "$env:LOCALAPPDATA/EarthTransport/BuildLV"
$py = "$lv/env/Scripts/python.exe"
$cache = 'D:/VintageModding/EarthTransport/central'
if (!(Test-Path -LiteralPath $py)) {
    uv venv --python 3.12 "$lv/env"
    uv pip install --python $py numpy==2.5.5 scipy==1.18.1 networkx==3.7 shapely==2.2.0 osmium==4.4.0 requests==2.34.2
}
```

Put the archived [OurAirports](https://ourairports.com/data/) files `airports.csv` and `runways.csv` directly in `$lv`. The compiler always reads them from this location, even with a different `--cache`. A newer CSV export can change the airfield inventory. Verify both against the [original checksums](../latvia/inputs.sha256).

```powershell
foreach ($line in Get-Content latvia/inputs.sha256) {
    $digest, $file = $line -split '\s+', 2
    if ($file -in 'airports.csv','runways.csv') {
        if ((Get-FileHash -LiteralPath "$lv/$file" -Algorithm SHA256).Hash -ne $digest) {
            throw "Different OurAirports snapshot in $file"
        }
    }
}
& $py -B central/source.py $cache PL CZ SK SN BB
```

The extractor verifies the full PBF hashes and timestamp, then reuses matching cache entries. For a clean extraction use an empty cache directory with the five dated originals. The older `europe/PL.json` covers only Podlaskie. A national build needs the `PL` polygon in the full extract.

## Compile and audit

Use the default region order. [compile.py](compile.py) assigns station exits and airfield positions before [depots.py](depots.py) screens the remaining exits. Regenerate [groups.json](data/groups.json) after any catalogue change. Its work IDs refer to the current array indices, which can change even when the permanent IDs stay fixed.

```powershell
New-Item -ItemType Directory -Force -Path central/results | Out-Null
& $py -B central/compile.py --cache $cache
& $py -B central/depots.py --cache $cache
& $py -B central/groups.py
& $py -B central/tests_depots.py
& $py -B central/tests/catalog_test.py
& $py -B central/tests/catalog.py $cache --output central/results/catalog.json --omissions central/results/unmatched.csv
```

The full [catalogue audit](results/catalog.json) checks the pilot revision, identities, network connectivity, international crossings and geometry against the extracts. Review its warnings for station shifts, mixed gauges, endpoint offsets and separate railways. The following check compares the report and dispatch groups to the current catalogue. The revision hashes the canonical content excluding its own revision field. It differs from a file hash.

```powershell
@'
import json
from pathlib import Path
def read(name):
    return json.loads((Path("central") / name).read_bytes())
plan = read("data/network.json")
audit = read("results/catalog.json")
assert plan["revision"] == "8eb80f87ba5f1dc322e7e89fd0e1e0282c34b242d446655f9f253006a0226944"
assert plan["revision"] == audit["network"] == read("data/groups.json")["revision"]
assert audit["mode"] == "full" and audit["errors"] == 0
assert audit["sources"]["traceToRailBlocks"]["uncheckedLinks"] == 0
print(plan["revision"], {k: len(plan[k]) for k in ("stations", "links", "airports")})
'@ | & $py -B -
```

For a Poland-only experiment, pass `--out "$lv/central-pl-test" --regions` to the compiler. An empty region list disables the four extensions. Pass the resulting file via `--network` and use `--partial` for that audit only. The depot and group scripts always use `central/data`. Avoid `--pilot` for this experiment because it selects the old Podlaskie source.

## Coverage and exclusions

The reference plan contains 6,748 rail sites including loops and border points, 6,953 sections and 503 airfields. Of the 4,080 named rail sites, 3,510 are Polish. The compiler searches all Poland, including narrow-gauge lines. It excludes inactive records, crane tracks and urban transit stops, merges duplicate platforms and drops isolated single-stop lines. It retains separate multi-stop railways. A named site can therefore lack a route to the Baltic hub.

| Extract | Route selected beyond the Polish network |
| --- | --- |
| Saxony | Zgorzelec → Dresden Hbf |
| Brandenburg | Rzepin → Frankfurt (Oder) |
| Czechia | Chałupki → Ostrava hlavní nádraží |
| Slovakia | Zwardoń → Žilina |

Only these four foreign routes are selected. Berlin is present in the Brandenburg source but excluded from the plan. Eligible Polish fixed-wing sites are considered nationwide. Foreign airfields must lie within approximately 12.5 km of the corridor station line. Closed fields, heliports and seaplane bases are excluded. Compare [compiler decisions](data/omissions.csv) with [unmatched source records](results/unmatched.csv). The latter include places throughout the foreign source regions, far beyond the selected routes.

## Atlas and browser tests

[Central.html](Central.html) distinguishes the archived 0.8 checks from planned additions. The depot list contains survey candidates. Installation and locomotive servicing need separate in-game checks.

```powershell
& $py -B central/atlas.py
$browserPy = "$env:LOCALAPPDATA/Python/pythoncore-3.14-64/python.exe"
if (!(Test-Path -LiteralPath $browserPy)) {
    $browserPy = $py
    uv pip install --python $browserPy playwright==1.62.0
}
& $browserPy -m playwright install chromium
& $browserPy -B central/tests/atlas_test.py --pilot
& $browserPy -B central/tests/atlas_test.py central/Central.html
```

The reference workstation has Playwright 1.62.0 installed separately under Python 3.14. Chromium installation needs a download on first use. The tests run offline at four viewport sizes and exercise search, depot selection, route reversal, disconnected routes and the transition from inherited to planned tracks.

## Package the mod

Use Vintage Story 1.22.8, a .NET SDK with Roslyn, the matching .NET 10 runtime and the seven [pinned mod archives](../versions.json) in `.work/mods`. [Build.ps1](../latvia/Build.ps1) defaults to `%APPDATA%\Vintagestory`. Pass `-Game` for a different installation.

```powershell
$ErrorActionPreference = 'Stop'
foreach ($mod in (Get-Content versions.json -Raw | ConvertFrom-Json)) {
    $file = ".work/mods/$($mod.File)"
    if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $mod.Hash) {
        throw "Dependency mismatch in $file"
    }
}
./latvia/Build.ps1 -Central
```

The [0.9.0 ZIP](dist/earthtransport_0.9.0.zip) embeds the network, [runway survey adjustments](data/surveys.json) and facility inventory. Keep the survey file when rebuilding the atlas or ZIP. Its offsets are in game blocks relative to the projected build point. Adding `-Full` compiles the separate test probe under `latvia/.work/FullCheck`. Keep that probe out of the release ZIP.

For saved-block and bidirectional route checks follow the [lab procedure](Lab.md). The stopped pilot database alone is 16.66 GB. Budget space on D: for its copy, the Earth cache, database growth and a 12 GiB free-space reserve during runs. A successful catalogue audit or a selected lab batch cannot establish that every new section is playable.
