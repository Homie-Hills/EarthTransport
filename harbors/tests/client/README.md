# Client charter trial

Use a disposable single-player profile with Vintage Story 1.22.8, Ships 0.1.7 and Sea 0.6.4. Work from the Earth Transport repository root in PowerShell 7. Copy the VS Lab controller and bridge into a private folder such as `harbors/.work/harborcam`. Stage the helper **before** launching the copied controller. It compiles the bridge during startup.

```powershell
$cam="$PWD/harbors/.work/harborcam"
./harbors/tests/client/Stage.ps1 -LabDirectory $cam
```

Open a copy of the tested save using the copied lab's normal startup procedure and the player preview with its dependencies. Leave the window unminimized. Select the matching berth coordinates for that exact save. This example assumes the name of the live isolated lab is in `$profileName` and its matching exported docks are in `$portsPath`.

```powershell
$ports=Get-Content -LiteralPath $portsPath -Raw | ConvertFrom-Json
$dock=$ports | Where-Object id -eq 'riga'
./harbors/tests/client/Invoke-Charter.ps1 -Profile $profileName -LabDirectory $cam -Dock $dock
```

The script teleports the lab player to the launch plank in spectator mode and sets survival mode, supplies one charter to an empty hotbar slot, and aims across the deck. Use `-Slot` to choose a different empty slot. The trial leaves a successfully launched ship in the world and restores spectator mode for inspection. Shut down the copied lab after use.

## What the trial covers

The engine reconstructs raw mouse clicks using the platform cursor. If the cursor is hovering over a hotbar slot, synthetic raw mouse clicks can end up in the inventory. The private bridge holds `IInputAPI.InWorldMouseButton.Right` at the world-input stage for 2.2 seconds. It leaves the desktop pointer untouched. This exercises normal client item handling and server validation after HUD routing. It does not exercise physical mouse input, UI routing, manual boarding or helm operation.

A pass requires a real birch marker on both sides, the correct heading, charter consumption with an empty cursor, exactly one new live server caravel within 0.25 blocks horizontally of the expected berth, and replication of the same entity to the client. No Ships callbacks or spawn methods are called directly. Keep this test bridge out of the player ZIP.
