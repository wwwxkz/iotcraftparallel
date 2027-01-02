# IoTCraft USB Edition

Use **Play.cmd** or **Play-Native.cmd** in the repository root. Both launch the ESP32 game. The second uses a compiled USB decoder. Leave all three boards connected. On a new machine follow the [setup instructions](#setup-on-another-windows-pc).

## Start a survival world

Press **Enter** on Wildlands. Survival is selected by default. Arrows cycle through Wildlands and four template worlds and six script scenes. Tab changes mode on the menu. R changes the seed.

1. Hold the left mouse button on the trunk ahead until a log appears in your pack. Use the mouse to aim at other sections and collect three logs.
2. Press **E**. Click the planks recipe three times, then the bench recipe and the first stick recipe once each. Hover over recipes to see costs.
3. Click the bench stack and press a number from 1 to 9. Close the pack with **E**, aim at clear ground two blocks away and right-click.
4. Open the pack within four blocks of the bench. Craft a wooden pick with three planks and two sticks. The stone pick needs three stone and two sticks.

Wildlands has trees, berries and generated terrain. The bundled Medieval, Modern, Default and Creative maps use the desktop template materials and starting inventory commands. On these maps a bench costs four stone and two grass make two sticks. Creative mode is independent of the map.

## Desktop interaction changes

When a selected stack can target a block, a green wireframe marks it. Right-click prefers an empty top face and otherwise uses the preceding free cell along the ray. Press **M** to cycle between player-oriented, fixed-north and hidden maps. A wheel event advances one slot in its direction. Aim at a device and left-click to operate it. F also works, with a fallback to the nearest device.

Press the **backquote** key during play to open the on-board console. Type a command and press Enter. Up recalls up to four prior commands, Backspace edits it and Esc cancels. The boards interpret the text. Examples include `tp 501 40 -510`, `look 0 0`, `give stone 4`, `wall grass 500 38 -514 502 38 -511`, `place stone 501 40 -514`, `remove 501 40 -514`, `list`, `save 1` and `load 1`. Saving overwrites that slot on each board. Commands work in survival too, so avoid give and direct world edits for normal progression. Walls are offline only. See [the desktop parity audit](PARITY.md) for exact scope and gaps.

## Script scenes and local devices

Use the arrow keys on the menu, or launch `Play.cmd room`. Extra choices are `room` (5), `house` (6), `new_world` (7), `background_world` (8), `test_map` (9) and `init_world` (10). Scene 7 is the standalone script version of the default world. House, Test Map and Init World have added supporting floors. Room doors occupy two cells. The test script skips desktop file export. Init World uses a local blink timer with raised, grid-aligned lamp positions. It does not open a broker connection.

In Room, left-click the door ahead to toggle it. Try these commands in the console, one line at a time.

```text
spawn desk 1 2 -2
spawn_door side 3 1 -2
move desk 2 2 1
blink start
blink stop
mqtt status
player_move 0.25 2.6 0.25
look 15.5 -7.5
history
```

Local device IDs are unique within the device table (12 total, including live ones). Simulated devices never publish physical commands. Live device interaction through a configured broker can affect real hardware. Positions for simulated devices snap to cells. Player travel and view commands accept decimals. The four-command recall list and simulated device changes are volatile. A load restores the scene fixtures, player and edited terrain. Earlier save slots retain their numbering. A prior build cannot open scenes added after it was compiled.

## Controls

| Input | Action |
|---|---|
| WASD, mouse, Shift | Move, look, sprint |
| Space | Jump or swim up |
| F4 or double Space | Toggle flight. Space ascends, left Ctrl descends |
| Left hold / right click | Mine / place, use bench or eat selected food |
| 1Ã¢â‚¬â€œ9 or wheel | Select a hotbar slot |
| E | Open or close pack. Click source and destination to move or swap. Right-click destination to split a stack |
| G / Delete | Eat / discard one item of the selected type |
| M or Tab / F1 / F2 / F3 | Map / help / HUD / position and edit count |
| F6 | Cycle the number of renderers. All three still simulate and store saves |
| Esc | Close pack or pause |
| F5 / F9 | Save / load the selected slot |
| L | From menu open saves, from pause return to menu |
| F / V | Operate pointed or nearest device / move it to the aimed surface |
| Q or close window | Quit without saving |

## Persistent saves

Press **Esc**, use **Left/Right** to select slot 1, 2 or 3 and press **F5**. Wait for **SAVED ON ESP32** before disconnecting. F5 during play writes the current slot, initially slot 1. Saving replaces that slot. To resume after a restart press **L** on the main menu, choose the same slot and press **F9**. There is no autosave.

Each board writes its own versioned, checksummed blob to the ESP32 NVS namespace `iotcraft` using keys `world0`, `world1` and `world2`. This includes the generator seed, map, position, mode, inventory, health, time, tool wear and changed blocks. The game regenerates terrain on load. The slot budget is shared with other NVS data. A large save can fail even with fewer than 512 changes. Keep the boards together and wait for confirmation. Each device commits separately. Power loss during a write or differing available space can leave different replicas. The terminal stops on detected disagreement. A restart followed by loading a known consistent slot is the recovery path. No PC save migration or automatic repair is performed.

## What runs where

All boards generate terrain, simulate identical inputs using the first board's time step, handle interactions, draw the HUD, compute lighting and generate the display palette. Both cores raycast alternating rows within each board's share of the 192 Ãƒâ€” 108 frame. The terminal checks USB packets, unpacks and interleaves rows, applies the supplied palette, enlarges to 960 Ãƒâ€” 540 and passes input. There is no desktop world stream or local game save in either play launcher.

The active volume is 88 Ãƒâ€” 16 Ãƒâ€” 88. It moves with the player in all three axes. Wildlands can generate beyond the initial volume. Desktop templates have fixed authored extents. At most 512 distinct changed locations are retained, including edits that restore a block. Water and template glass use a single foreground tint with a quantized background. This is a compact ESP32 implementation. It does not reproduce the full desktop engine, shaders, all desktop screens or unlimited persistent worlds.

## Optional network play

Use only a trusted, isolated MQTT 3.1.1 broker with anonymous plaintext TCP enabled. Network access is off by default. Example for two independent installations, each with its own board set, using an example LAN address:

```bat
Play.cmd --quick --broker 192.168.1.10:1883 --room garden --name oak --host
Play.cmd --quick --broker 192.168.1.10:1883 --room garden --name ash
```

Choose unique player names and exactly one host. Start the host first. Join from a fresh session. The PC relays opaque socket bytes. The firmware connects, subscribes, parses JSON, publishes poses and edits, and handles device announcements and commands. The host offers seed, scene and a replay of modified positions to USB joiners. Peer poses and edits use IoTCraft topics. Wildlands reuses template material IDs for wood, leaves and planks. The USB region protocol is specific to this fork. Late joins, concurrent edits, dropped packets and host save loads have no transactional reconciliation. Use coordinated restarts on disconnect. The endpoint supports up to 12 remote players and 12 devices, a 4096-byte receive buffer, 2048-byte output per tick and QoS 0 publications. No TLS or authentication is implemented. Device controls can affect real hardware on the broker.

## Setup on another Windows PC

Clone the fork and install 64-bit Python 3.12 with the Windows py launcher and USB serial drivers. Connect three classic dual-core ESP32 DevKits. From `esp32-usb-client` run **Setup.cmd** for boards already on this build. For blank, dedicated boards only, **Install.cmd** builds and uploads with PlatformIO after port confirmation. It can replace the bootloader, partition table and application. Do not use it to update custom layouts or boards with important data. Never use the historical V1 restoration workflow to install this game.

The default expects exactly three CP210x ports. Use `Setup.cmd --ports PORT_A PORT_B PORT_C` or the same options with Install.cmd to specify order. Play-Native.cmd installs Zig 0.13.0 for the decoder build on first run. The firmware includes template data. Regenerate it with `python embed_worlds.py` from this folder when editing the source templates. Use `Play.cmd --quick --scene 1 --seed 42` to skip the menu. Scenes are numbered 0Ã¢â‚¬â€œ4 in menu order. Add `--creative` for creative mode.

## Benchmark and validation

Run **Benchmark.cmd** from this folder or **Play-Native.cmd --benchmark** from the root. See [METHODS.md](METHODS.md) for the scope of the measurements and the physical regression commands. Older scripts and data are preserved for historical research only. They use a different execution model.
