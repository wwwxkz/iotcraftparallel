# IoTCraft USB Edition

Use **Play-Native.cmd** in the repository root for compiled unpacking, or **Play.cmd** for Python unpacking. Both open the same game. On a new machine [set up the boards](#setup-on-another-windows-pc) first. Leave all three boards connected even when cycling the active count.

## Start a survival world

Choose **Survival**, leave **Wildlands** selected and press **Enter**. You start walking, facing a tree. Use the arrows to choose an original template or click **New seed** for another landscape.

1. Hold the left mouse button on a tree until the progress bar completes. Collect three logs for a workbench and wooden pick.
2. Press **E** and click **Planks** three times. Click **Workbench** once and **Sticks** once. Each recipe consumes the ingredients shown. Either stick recipe works if you have the ingredients.
3. Click the workbench stack and press a number from 1 to 9 to equip it. Press **E** again. Aim at clear ground two blocks away and right-click.
4. Right-click the workbench or press **E** within four blocks. Craft a **Wood pick** with three planks and two sticks. Equip it. Mine stone for better tools.
5. Forage grass or leaves for berries. Press **R** to eat. At high food levels, health slowly recovers. Falling or starving can kill you. Respawn retains inventory.

![Crafting a wooden pick on the three-board client](docs/crafting.png)

The seven desktop materials are preserved on the original templates. Those maps supply starting stacks through their give commands. Use four stone for a workbench and two grass for sticks there. Wildlands uses the quartz, glass and cyan wire codes for logs, leaves and planks. A placed workbench shares the plank or cyan material and has a separate stored location. Its identity appears when targeted and on the minimap. Glass and water remain opaque solid blocks.

## Controls

| Input | Action |
|---|---|
| WASD, mouse, Shift | Move, look, sprint |
| Space | Jump while grounded |
| F4 or double Space | Switch walking and flying. Space and left Ctrl move up and down in flight |
| Hold left click / right click | Mine and collect / place, use bench or eat selected food |
| 1–9 or wheel | Select a hotbar slot |
| E or Tab | Backpack and crafting. Click a stack then a destination to move or swap. Right-click the destination to split. Delete discards a selected survival stack |
| R | Eat a ration |
| M / F3 / G / F1 | Map, HUD, debug values, help |
| F5 / F9 | Save snapshot / load latest |
| L in main menu | Browse saved snapshots |
| F6 | Cycle 3, 1 and 2 active boards |
| Esc / Q | Close inventory or pause and release mouse / quit |

Use **F5 before quitting, reloading or returning to the main menu**. Snapshots are written to saves. Open a specific JSON file by dragging it onto Play.cmd. Saves store time, position, mode, inventory, tool wear, health, food and workbenches. Compatible desktop JSON files import their block inventory. Extra USB gameplay data is preserved by this client. Desktop round-trips may drop those fields and show the original seven block types.

Direct launch examples from the root

    Play-Native.cmd wildlands --mode survival --seed 314159
    Play.cmd medieval --mode creative
    Play.cmd modern --boards 2

The template named creative and the game mode are separate. Use --mode creative for unlimited building. Saved games restore their own mode.

## What runs where

The USB game uses the desktop templates and JSON block conventions from IoTCraft c987559. The bounded volume supports x and z from -44 to 43 and y from 0 to 15. It implements the local walking, flight and inventory controls with its own collision and gameplay logic. The day cycle, survival stats, tools, crafting and Wildlands generation are USB additions. The client does not run Bevy, multiplayer or MQTT device management. The PC runs simulation and controls lighting through palette changes.

Each board holds the same voxel volume. A worker traces every p-th row of a 192 × 108 image and splits those rows across both cores. Each link returns shaded palette indices as nine streamed bands using raw bytes or lossless run lengths. The PC handles input, targeting, edits, persistence, sky color, palette, nearest-neighbor enlargement to 960 × 540 and the HUD. It never substitutes a software renderer. F6 controls the number of active renderers while all three links remain open.

## Benchmark

Close the game, double-click **Benchmark.cmd** and leave the window running through nine passes. Each run writes a fresh UTC folder in runs. `.venv\Scripts\python.exe verify.py` checks the original seals, rows, image hashes and timing calculations without hardware. `.venv\Scripts\python.exe smoke.py` checks the connected hardware and templates. See [methods](METHODS.md) and [raw journals](runs/). The last column of rates pools two sessions, including a hardware reset between them. This gives 540 timed frames per worker count with the final code.

| Workers | Original | Streamed | Tiles | Paired | Batched FPS | Final p95 |
|---|---:|---:|---:|---:|---:|---:|
| A | 5.48 | 21.26 | 30.46 | 31.17 | 31.29 | 38.65 ms |
| AB | 10.24 | 36.47 | 52.09 | 49.17 | 52.45 | 22.96 ms |
| ABC | 14.43 | 45.84 | 64.76 | 59.19 | 66.82 | 18.26 ms |

Three workers delivered 2.14 times the rate of one with the final code. The [first final session](runs/20261231T170015295691Z/summary.csv) and [reset repeat](runs/20261231T170137851448Z/summary.csv) had zero retries. Each indexed image matched the original. Of 540 three-board frames, 441 were within the 16.67 ms budget. Results vary by view and machine.

## Setup on another Windows PC

Clone this fork, install 64-bit Python 3.12 with the Windows py launcher and a working USB serial driver, then open esp32-usb-client. Connect three classic dual-core ESP32 DevKit boards. Run **Install.cmd** on blank boards to install the dependencies and PlatformIO, build and upload the firmware. Check the selected ports before typing FLASH. This overwrites existing firmware. For boards already running this firmware use **Setup.cmd** to install the host and check all three connections without flashing.

The default is exactly three CP210x bridges. To specify the order use `Install.cmd --ports PORT_A PORT_B PORT_C` or `Setup.cmd --ports PORT_A PORT_B PORT_C` with the actual Windows port names. Play.cmd also bootstraps host setup. The game uses the repository's desktop-client templates, so keep the clone together. Port names, local builds, environments and game saves are ignored. Benchmark.cmd repeats the physical test. All three boards stay connected even for the single-worker case. The original lab restore is unavailable without its private backups.

## Original workspace

The game is already installed on these boards. Play and Benchmark use the local Python 3.12 environment in .venv. To recreate the host environment, use `py -3.12 -m venv .venv` and `.venv\Scripts\python.exe -m pip install -r requirements.txt`. The local port map is private. Keep this clone in the current workspace.

**Restore-V1.cmd** reinstalls the prior app and verifies the original bytes after hardware reset. **Install.cmd** switches back to the pinned game firmware. Both require the existing study environment, archived images, physical identity map and backups. The guard refuses unexpected images. Do not run older study flash tools while the game is installed. The guard uses the shared board markers and a separate game extent history. Restore V1 before another study campaign. Build sources with the study Python and `-m platformio run -j 4` here. Rebuilding alone does not change the archived pinned image or deploy it.

## Optional native decoder on Windows

Run **Play-Native.cmd** at the repository root with the usual three provisioned boards. It uses the same game firmware as Play.cmd. It builds the decoder locally with Zig 0.13.0 on first launch, so allow time and network access for the compiler package. Regular Play.cmd keeps the Python decoder. Neither launcher requests a firmware upload.

- Play-Native.cmd medieval --boards 3 starts the game.
- Play-Native.cmd --benchmark runs the same rotating 1/2/3-board benchmark.
- Play-Native.cmd --smoke and Play-Native.cmd --compare exercise gameplay and independent views.

The separate experimental PlatformIO project in experimental/ contains the six-band study firmware. It is not installed by the normal setup. Only use --experimental with that firmware already verified on all boards. This sends configuration 911 with six bands. Do not mix the two firmware versions. The native decoder uses the matching fixed codebook in native/codes.json. Generated binaries and serial mappings stay local.
