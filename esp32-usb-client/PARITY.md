# Desktop parity audit

The comparator is the native Rust client at desktop source revision `31195cd` in this fork. The earlier comparison covered `d2e0cf7` through `adbc27d`. This follow-up compares the next application with that baseline. Paths in the second column are relative to `desktop-client/src`. The functional unit is an observable action or subsystem. This is a source comparison and a set of hardware tests on the USB port. There is no paired desktop execution trace, so no row certifies full equivalence. The categories have different scope and must not be averaged into a percentage.

| Capability | Desktop reference | ESP32 implementation and remaining difference | Evidence |
|---|---|---|---|
| Startup and routing | main.rs, ui/main_menu.rs | Local menu, world choice, creative or survival, pause and three saves. Desktop configuration screens, account and online discovery flows remain missing. | Launch smoke |
| Input and walking | player_controller.rs | WASD, sprint, 5 and 12 unit/s nominal rates, jump, 250 ms double tap and F4. Collision uses a sampled box. Ground tolerances and jump trajectories have no differential trace. | Source, flight test |
| Hotbar | inventory/inventory_commands.rs | Number keys and signed wheel direction with 9-slot wrap, including multi-notch events. | check_parity.py |
| Stacking | inventory/inventory_types.rs | 36 stacks, up to 64 blocks each. Nonstackable survival tools are additional. Pack overflow has rollback for give and craft. | Source, rejection test |
| Block types | environment, shared_materials.rs | Seven base materials plus a bench marker. Wildlands reuses three IDs and cannot preserve both meanings at once. | Source, template test |
| Target feedback | interaction/interaction_systems.rs | Projected twelve-edge outline generated on the ESP32. Opaque indexed color, short near clip, distinct voxel traversal and player-overlap rule. | Outline pixel assertion |
| Placement | interaction/interaction_systems.rs | Prefer the free top face then the previous empty cell. Range is eight units. DDA and the desktop 0.1-step ray with minimum range two may select different cells. | Two directional placements |
| Breaking | interaction/interaction_systems.rs | Creative click and survival hold, with additional wear and collection rules. No desktop event-by-event inventory comparison. | Mining and crafting regression |
| Minimap | minimap.rs | Player-oriented, north-up and hidden states on M. The 37 by 37 map now has height bands, lamp/door/sensor state and peer markers. Desktop styling and scale differ. | Mode transitions, source |
| Lighting and transparency | rendering, environment | Sky palette, face shading and foreground tint over an encoded background. No general alpha stack, mesh, texture, shadow or shader equivalence. | Water and glass center-ray checks |
| Templates | ../scripts/world_templates | Four template files and six additional bundled scripts compiled into firmware operations with documented adaptations. No arbitrary file loading. | embed_worlds.py and eleven scene starts across both suites |
| World geometry | world/world_types.rs, environment | Paged 88 by 16 by 88 cache, absolute journal and deterministic terrain. Only 512 changed positions. Templates finite. No unlimited persistent geometry. | Distant teleport and page test |
| Commands | console/command_parser.rs | Local help, clear, give, place, remove, wall, tp/teleport, look, list, status and save/load by slot. Decimal player/view and device coordinates, 70 characters, four-line recall. Local simulation commands only for spawning. Wall offline only. Desktop file, publishing, script and admin command coverage incomplete. | check_parity.py exercises subset |
| Scripting | script | Build-time template and scene compiler plus interactive commands. No general desktop script runtime or remote automation. | Source only |
| Storage | world/world_systems.rs, profile.rs | Three versioned NVS blobs per board. File interoperability, named saves, profiles, migration and distributed atomic commits absent. | Prior reset load, new readback |
| Shared edits | multiplayer/shared_world.rs, multiplayer/remote_block_sync.rs | MQTT pose and placement/removal payload subset, seed and replay extension for USB peers. No causal ordering, multiwriter reconciliation or proven desktop interoperability. | Isolated broker test |
| Session discovery | discovery.rs, multiplayer | Explicit broker, name, room and host flags. No public catalog, account flow, automatic discovery or reconnect. | Source only |
| Avatars | player_avatar.rs | Up to twelve peer markers, expiring after 5 s of simulation time. No desktop meshes, pose interpolation or animation. | Peer count test |
| Device selection | interaction/interaction_systems.rs, devices | Left click uses a 0.7-unit radius along the view ray with eight-unit depth cap. F retains the nearest-device fallback. V relocates a device. Local simulated lamps and collidable doors. No desktop pivoted door animation. | Simulated lamp and source |
| Device integration | mqtt/core_service.rs | ESP32 parses MQTT 3.1.1 and JSON over a transparent socket relay. Limited subscriptions and bounded buffers, no TLS, credentials or complete desktop service. | Local broker only |
| Localization and fonts | localization, fonts | English ASCII bitmap text. No language packs, Unicode layout or scalable desktop fonts. | Source only |
| Debug and automation | debug, mcp | HUD coordinates and USB diagnostics only. No desktop MCP server or full diagnostics suite. | Source only |
| Platform variants | web_menu.rs, multiplayer_web.rs | Browser and WASM clients outside the comparison. The USB terminal targets Windows. | Scope exclusion |

## Test boundaries

`check_parity.py` and `check_resident.py` exercise physical devices. `test_broker.py` uses real ESP32 clients and a synthetic lamp with an isolated broker. Only the diagnostic tools read gameplay counters. Neither launcher interprets world edits or MQTT payloads. The survival recipes, food, hunger, tools and wear extend the fork. They do not count as evidence for matching the desktop program.

The next acceptance step for exact behavioral equivalence is a versioned desktop trace with synchronized input, tick and initial world. Compare action results, inventories, transforms and ordered messages before comparing pixels. Independent tests are needed for desktop peer compatibility, packet loss, abrupt power interruption and journal capacity. No untested row is marked complete.

## Command coverage

These are dispatch names in `console/command_parser.rs`. Dispatch in the Rust source alone does not demonstrate that a command works on every build or feature set.

| Reference names | Board behavior |
|---|---|
| `place`, `remove`, `wall`, `give`, `tp` / `teleport`, `look` | Supported for the bounded syntax in the client guide. Fractional positions and view angles accepted for tp and look. Block coordinates and counts remain integer. The template compiler and interactive parser are separate paths. |
| `help`, `clear`, `list`, `get_multiplayer_status` | Condensed local feedback. List and status report peer and device counts. |
| `save`, `load` | Slots 1 to 3 replace named files. No shared file format. |
| `history`, `move`, `player_move` | Up recalls up to four lines. History shows the previous command in the status area. Move relocates a simulated device and player_move accepts absolute fractional coordinates with a collision check. |
| `blink`, `mqtt`, `spawn`, `spawn_door` | Simulated blink start/stop, mqtt status, named local lamp and door creation. No external hardware provisioning or general MQTT console. |
| `publish_world`, `unpublish_world`, `join_world`, `leave_world`, `list_online_worlds` | No matching commands. Explicit connection flags only. |
| `test_error`, `wait_for_condition`, `create_world`, `load_world`, `set_game_state` | No matching commands. Tests drive real menu and input events. |
