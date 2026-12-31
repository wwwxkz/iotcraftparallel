# IoTCraft USB creative client

On a new machine [set up the boards](#setup-on-another-windows-pc) first. Double-click **Play.cmd** and click inside the game window. All three ESP32s should stay connected. Use **Q** to close it before benchmarking, restoring or opening any serial monitor. Press **Esc** to release the mouse without closing. The window starts with the mouse released.

![Physical three-worker frame](runs/20261231T170137851448Z/game.png)

| Input | Action |
|---|---|
| WASD and mouse | Move and look |
| Space / left Ctrl / left Shift | Fly up / down / faster |
| Left / right click | Remove / place within 12 blocks |
| 1–7 or wheel | Select material |
| F1 / F3 / M | Help / HUD / map |
| F5 / F9 | Save a new JSON snapshot / load newest |
| F6 | Cycle active workers 3 → 1 → 2 → 3 |
| Esc / Q | Release mouse / exit |

Run `Play.cmd modern`, `Play.cmd default`, `Play.cmd creative` or `Play.cmd medieval`. A path to a compatible desktop JSON world also works. Drag a JSON file onto Play.cmd. F5 snapshots go into saves. Unsaved edits disappear on exit or reload.

## What runs where

This is a creative-mode port in the IoTCraft clone at upstream c987559ee3f5e7e86d3b2049a60a169fd703717e. It reads the original desktop-client/scripts/world_templates text files, implements wall, place, tp and look, and uses the BlockType names and WorldSaveData fields in desktop-client/src. All seven materials are unlimited so give commands have no effect. The volume is x,z from −44 to 43 and y from 0 to 15. Out-of-range saves are rejected. It uses flight and a simple point collision test. Glass and water are opaque. The Bevy runtime, multiplayer, MQTT device management, and full desktop physics and inventory are outside the USB port.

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
