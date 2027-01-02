# ESP32-resident game

## Script and cache follow-up

The current binary SHA-256 is recorded in firmware.sha256. It is 380896 bytes. The previous communications profile dates from adbc27d. Its measured rates belong to that revision. The additional scenes, commands and remaining gaps are described in [PARITY.md](PARITY.md).

Use the setup environment with all three verified devices and the native decoder installed. `python check_scripts.py` opens six additional scenes and tests simulation-only fixtures and commands. It compares scan and cached images, palettes and state digests over 13 matched checkpoints. These include edit, deletion, a page transition and a distant move. An initial destination hit a canopy. It remains a rejection test. We added an ascent to ensure travel passed the page threshold. `python check_parity.py`, `python check_input.py`, `python check_resident.py` and `python test_broker.py` exercise the prior behavior. None requires new save writes.

### Same-firmware experiment

Run `python cache_trial.py`. The setup byte uses mask 4 to force a descending vertical scan and mask 8 to fix simulation time at 33 ms. The latter makes the game state, HUD and palette deterministic. Normal launch uses measured time and enables the cache. Local x and z select one of 4096 bytes by their low six bits. A valid bit, two quadrant tags and a five-bit height plus one encode the result. Dynamic actors are drawn separately. The affected column is invalidated on edit and the table is cleared on page rebuild. No game state, frames or map layers are cached on the PC during normal play.

The [raw run](runs/20270102T190836869392Z-cache/cache.csv) uses the new executable, three renderers, HUD on, 240 MHz and 921600 baud. Ten pairs per route use balanced, shuffled period order with seed 261020. All 1400 frames (including 200 warmups) were checked as 700 pairs of SHA-256 palette plus image digests and state checksums. The update timer includes USB simulation requests, state checks and palette synchronization. Total time includes image delivery and decoding, excluding verification hashing and display. Cache counters cover setup and warmups too. Run `python runs/20270102T190836869392Z-cache/cache_analysis.py` for pooled throughput, order-stratified 20000-draw paired intervals, all 252 balanced period reassignments per route and the post hoc influence analysis.

| Route | Scan FPS | Cached FPS | Mean update saving in ms (95% interval) | Median paired saving in ms |
|---|---:|---:|---:|---:|
| Wildlands | 23.34 | 27.69 | 2.81 (0.76 to 5.17) | 1.15 |
| Room | 29.27 | 30.89 | 2.15 (0.68 to 3.38) | 2.13 |

The primary comparison is update time. The Wildlands total difference was influenced by pairs 8 and 9. The Room total interval includes zero. A fixed simulated clock, a single host, serial latency and two stationary turns limit generalization. CPU isolation and a real-time moving-camera replication are still open. The positive update results support retaining the identical-output cache. There is no claim of a universal frame-rate gain.
## Desktop parity revision and link measurements

[PARITY.md](PARITY.md) records the source comparison and open gaps. The original d2e0cf7 binary and current build are different. The adbc27d digest is in that revision of firmware.sha256. It was built with the same PlatformIO environment, 240 MHz, -O3 and -ffast-math. All three applications were verified after hard reset. Their 24 KiB NVS regions were byte-identical to their pre-update snapshots. The retained slot 3 loaded one edit and four planks, world checksum 199717013. Two preflight reads on B stopped before any firmware writes, first during a digest transfer and then during RAM stub loading. A complete new audit passed before deployment.

Run `python check_parity.py` for the distant 15-position fixture and map, inventory, outline, placement and text commands. It passed both on A alone during rollout and on the full cluster, with world checksum 3271540711. `python check_input.py` injects Pygame events into the real terminal and checks all boards. `python check_resident.py` also covers glass and water. Run `python test_broker.py` with the optional dependencies below for independent A and B sessions, including an aimed lamp and a nearer off-axis lamp. The fixture verifies the MQTT command rather than actuating physical equipment.

Use `python cluster_profile.py` for the [raw cluster profile](runs/20270101T200200394112Z-cluster/wire.csv). Run the analysis beside a copy of wire.csv with `python profile_analysis.py`. The table pools 90 observations per cell. All boards simulated even with only one active renderer. Host monotonic timers bracket each input update and each image request through decoding. The gap for reading byte counters and the display refresh are excluded. The profile includes serial instrumentation. The HUD includes the minimap. A full input transaction costs 240 serial bytes across three replicas in this steady offline run. Each renderer takes 48 outbound bytes including the empty fence request. The mean largest reply is computed per frame before averaging.

| HUD | Renderers | FPS | Tick ms | Image ms | Mean largest reply B |
|---|---:|---:|---:|---:|---:|
| Off | 1 | 19.31 | 9.12 | 42.67 | 1776 |
| Off | 2 | 30.56 | 8.66 | 24.06 | 930 |
| Off | 3 | 38.06 | 8.04 | 18.23 | 648 |
| On | 1 | 16.08 | 13.88 | 48.30 | 3050 |
| On | 2 | 25.34 | 12.98 | 26.48 | 1589 |
| On | 3 | 29.18 | 13.79 | 20.47 | 1096 |

The extended input body reserves held bits 8, 9 and 10 for the console toggle, Backspace and recall. Bit 11 adds a byte length and ASCII input before any broker bytes. A maximum of 70 characters is retained on each ESP32. Profile timings are descriptive, with three rotations, one host and one route. Historical results cannot isolate the cost of the new features.

## Physical acceptance

The resident build is identified by the SHA-256 in `firmware.sha256`. This is the tested binary digest. Rebuilding with different paths, tool versions or timestamps can change it. The hardware run used three ESP32-D0WD-V3 boards at 240 MHz, PlatformIO 6.2.0, espressif32 9.0.0, GCC 15.2, Arduino, -O3 and -ffast-math. Each USB link runs at 921600 baud. A linker wrapper intercepts the two NVS init errors that normally trigger the Arduino automatic reformat path. The game uses Preferences and has no partition erase command.

On these custom-layout boards, private backups, identity, security flags, partition and preimage checks preceded serialized application-only writes. Each changed 64 KiB region was verified. The protected 512 KiB application prefix was checked three times. Reset verification compared the complete application binary byte for byte, the boot prefix and partition table against the prior backup, and the remaining flash beyond the application prefix by digest. NVS changes were deliberate. The adjacent 4 KiB sector was separately compared. The private deployment tooling and device captures are excluded from the fork.

Run the following inside `esp32-usb-client` with the setup environment activated. The scripts assume three connected boards. They reset volatile gameplay state.

- `python check_resident.py` compares identical-tick frame bytes at all three renderer counts. It sends ordinary game inputs to mine one log and craft four planks, opens five scenes and crosses the original terrain volume in flight. ESP32 diagnostics expose a slot mask and counters. The test stops on disagreement.
- `python check_resident.py --save-empty-third` also writes the fixture to slot 3 after checking that slot is empty across the replicas. It is intentionally opt-in. After resetting all devices use `python check_resident.py --load-third` to validate the saved world. No save payload passes through the play terminal.
- `python -m pip install amqtt==0.11.3 paho-mqtt==2.1.0` installs optional test dependencies. `python test_broker.py` runs an isolated localhost broker and a simulated lamp. A and B run independent game sessions. A hosts seed 42, B starts from 43. The test checks seed convergence, reciprocal poses, a replicated removal, the lamp announcement and a command. Incoming data is passed to the ESP32s in chunks of at most 173 bytes. This tests the USB protocol peers, not a desktop client or physical IoT actuator.
- `python play.py --frames 10` and `python native_client.py --quick --frames 10` exercise the two window paths. The frame limit is for automated smoke tests.

## Measurement protocol

Run `python resident_benchmark.py --native` or omit the option for the Python decoder. The default experiment uses seed 42 in Wildlands. Each renderer count appears once in each ordinal position over three rotations. All three boards simulate every tick. F6 changes only the number of USB renderers. HUD is hidden to avoid timer-dependent compression. Each cell has five warmups with negative frame indices followed by 30 measured frames. Identical scripted mouse deltas move the view. Frame time starts before the input transaction and ends after the 192 Ãƒâ€” 108 indices are assembled. It includes serial traffic, board work, per-tick consensus checks and decoding. Window conversion, display refresh and input polling are excluded. Aggregate throughput equals total measured frames divided by summed elapsed seconds per renderer count. These short runs characterize this scene on this setup. They do not measure display latency or generalize to all gameplay.

## Earlier resident hardware results at d2e0cf7

The earlier [native run](runs/20270101T150415506861Z-resident/frames.csv) contains 315 observations including 45 warmups. The physical checks used the installed application with SHA-256 `efbd12bd0c476432f8dfd3630668a2adec5afc4b85df5cbae63c58408c62acc9` (366,576 bytes).

| Renderers | Timed frames | Aggregate FPS | 95th percentile frame ms | Relative throughput |
|---:|---:|---:|---:|---:|
| 1 | 90 | 21.29 | 48.68 | 1.00 |
| 2 | 90 | 35.14 | 29.29 | 1.65 |
| 3 | 90 | 44.60 | 23.05 | 2.09 |

The percentile uses the nearest rank, observation 86 of 90. All nine cells completed. The three-board pipeline reached 2.09 times the throughput of one renderer under the same replicated simulation. The historical benchmark used different scenes, host work and frame boundaries. Its rate cannot establish a regression or gain on this workload.

The fixed-tick comparisons matched over 20,736 indices for all three counts. On the Default map the center index changed from 32 (grass) to 164 through glass and 228 through water, preserving the background material in each case. The NVS test recovered one edit and four planks with the same world checksum on all three devices after hardware reset. Their 24 KiB NVS readbacks matched byte for byte. The original partitions were empty, so this test does not establish behavior on populated or damaged partitions.

Two initial allocation attempts on A failed before any save. Allocating terrain after the UI and shrinking the journal, together with two reusable band buffers, allowed the final build to boot on all devices. The first broker test stalled on a 192-byte CP210x response. Two additional read-only USB responses now follow network ticks and diagnostic requests, with an extra flush on a short read. The final two-peer run converged to the same world checksum after a simulated lamp state update. Both Windows launchers passed bounded frame smoke tests.

## Architecture and constraints

Opcode 5 configures the session. For opcode 6 the first board derives a time increment from its clock, capped at 160 ms. The terminal relays it alongside the same input to the other boards. Duplicate tick numbers return cached responses. Acknowledgements include a checksum derived from terrain, edits, player state and overlay plus a palette CRC. This detects many divergences but does not check every internal variable. Opcode 7 supplies RGB values, opcode 8 reports diagnostics. An 8-byte opcode 3 payload chooses rank and count. The camera comes from each board's simulation. Two alternating buffers allow rendering to overlap UART transmission without keeping another full frame. Encoded bands and the state fence have independent CRC checks.

NVS records use a version tag, IEEE CRC-32, an ESP32-native state structure and 16 bytes per sparse edit. The record stores positions and inventory, excluding remote avatars, devices, transient UI and network state. The structure is specific to this firmware ABI. There is no cross-version migration guarantee. Individual writes are read back before success is reported. Device commits are independent. Using different board sets, low space or interrupting a write may prevent a consistent load. Wear, maximum capacity under fragmentation and power-failure recovery have not been characterized.

---

# Historical measurements before resident simulation

The material below documents earlier firmware and PC-side simulation. Its FPS, controls, paths and persistence descriptions apply only to those versions. Use the procedures above for current play.

# USB voxel rendering experiment
Before timing, test the hypothesis that partitioning equal camera frames over independent USB links and dual-core ESP32 workers improves delivered FPS. Screening uses a short functional trace and is excluded. Confirmation uses the medieval template, 192 by 108 rays, 960 by 540 display, one board (A), two (AB), three (ABC), in rotating order 1-2-3, 2-3-1, 3-1-2. Five warm-up frames then 90 identical camera poses per cell. No frame cap. Measure wall time including command, rendering, transfer, decoding, HUD and display flip. Record completed frames, failures and per-board render times. Require identical indexed images at every pose. Report pooled FPS, median and p95 frame latency. These repetitions describe one physical setup.

## Execution
Run Benchmark.cmd with the game closed. The camera path in benchmark.py is a deterministic orbit over the original Medieval map. The same scene is uploaded before timing and remains resident. The first p workers receive commands concurrently, the other links remain open and idle. Both cores per active board render alternating local scanlines. The PC uses perf_counter_ns from command dispatch to return from pygame.display.flip. Warm-up, event pumping, path generation, journal writes, checks against prior pixels and PNG capture are outside that interval. This measures delivered software frames, not monitor scan-out or input-to-photon latency. Replay checks every indexed frame after display. The baseline computed the checksum of the entire current world after each frame. Its transfer included 384-byte pacing at 921600 baud and a checksum fence on each active link. Speedup is the ratio of pooled FPS. Results describe the selected template and camera path.

The first firmware did not answer the startup handshake. The second answered with reduced world height, but long USB transfers stalled. The third revision paced the data and used fixed-point traversal. Run 20261231T161551542857Z stopped at warm-up pose Ã¢Ë†â€™1 after four short reads. A subsequent reply released the pending 384 bytes with the correct checksum. The final client queues a second reply for every frame. Run 20261231T161727396529Z delivered all 855 frames with one AB warm-up retry, 45 warm-ups and 810 measured. Source hashes, driver, versions and per-board free heap are in manifest.json. The firmware pin is the SHA256 of the exact deployed image. Raw SHA256SUMS use whitespace separation. Hardware smoke tests exercised all templates, programmatic motion and aim, material placement, removal, JSON roundtrip and cross-worker equivalence.

## Optimized repeat

The ray direction, shading, render resolution, 240 MHz clocks, two cores per worker, 921600 baud, path, nine passes, presentation and timing boundaries remained fixed. The ESP32 now calculates conservative depth intervals for each occupied layer and rejects empty intervals before traversal. Integer crossing order is retained at boundaries. Incremental addressing in padded layers removes repeated bounds checks. Removing blocks can leave bounds conservatively large until the next map upload. The unchanged desktop compositor receives complete indexed pixels.

One core can finish alternate rows ahead of the other. The board sends nine losslessly encoded bands through a buffered UART during rendering. The host expands runs, including a compact tone toggle, and validates a chained CRC over headers, data and worker duration. The checksum fence now returns the cached world digest computed after each edit or sync. It does not detect later memory corruption on its own. The separate image oracle checks every displayed frame. Worker timing includes most queue submission time and can overlap serial transmission. Use the wall times for FPS.

Hardware screening on worker A used 95 distinct trace positions including warm-ups. A padded traversal took 82.79 ms per frame including communication before display. The first streamed version stalled near the end of an image, so the next version drained UART before the fence and allowed the second core to advance independently. This took 55.13 ms. Adding the conservative layer test took 44.65 ms. These are selection measurements and exclude the display. The final A image also matched the original B and C images on 80 other views across four templates, including edits. Run `compare.py` to compare full-frame renders across the connected devices.

Run 20261231T163821046165Z delivered 855 frames. It had zero warm-up retries and one measured retry in the third round on ABC at frame 1. The 233.496 ms for that frame includes recovery. All 855 SHA256 values matched the reference at the same camera position. The two runs were sequential, so the comparison does not isolate time-varying host conditions. The pinned image identifies this lab build. Rebuilding under a different environment can produce a different SHA256.

### Rebuild check
A clean Windows checkout installed the host requirements, attached to all three flashed boards via Setup.cmd and passed smoke.py and verify.py. PlatformIO Core 6.2.0 rebuilt the application from that checkout. Both 302,160-byte builds had identical executable segments. The differences were in the build time, embedded ELF digest and trailing image checksums. The benchmark manifest records the SHA256 of the flashed build.

## Follow-up hardware runs

The tile experiment (165522 UTC) groups horizontal occupancy runs into at most 24 rectangles per layer. A full-layer box bounds any more complex map. The ESP32 projects each box with 0.10 voxel slack and checks eight-column groups. It casts individual rays at all potential intersections. The idle loop waits for the first byte. The fence follows a UART drain and a 280 microsecond delay.

The paired experiment (165857) streams bottom bands first, precomputes the tone bit at map update and packs two successive short tone changes into one byte. The PC reuses its SDL palette and surface. Reduced volume coincided with worse ABC performance. The final receiver batches reads through guaranteed subsequent fields without changing the device image. Runs 170015 and 170137 shared this code, with a guarded reset and new host process before the second. All indexed frames matched the original by position. Divide total frames by total timed seconds for FPS. Compute p95 over the combined latency samples.

For development diagnostics only, run profile_worker.py with a new CSV filename. It checks full frames and rank-zero stripes on A without a display. The normal benchmark requires three connected boards.

## Native execution

The native path keeps both CRC checks and expands the paired stream directly into the rank buffer. Run Play-Native.cmd --benchmark from the repository root and use verify.py on the resulting run. The manifest includes the DLL digest and decoder sources. The two archived 170015 and 170137 sessions are pinned by the SHA-256 of their original file inventories since they predate this change. New sessions compare current source hashes.

The separate experimental target implements layer-distance skipping, a lateral coordinate table, static prefix coding, a compact verified fence, tunable tile width, band count and UART timeout. Its selected mode uses flags 911 and six bands. An experimental benchmark records the configuration and the experimental sources. Verify device identity and image separately before attributing a run to any firmware build.

## Survival validation

Use the client interpreter from this folder. Run python -m unittest test_adventure for the deterministic offline checks. Run python check_game.py and python check_game.py --native with the three provisioned game boards for physical testing. These sessions use temporary save directories, harvest a log, craft and place a workbench, provide five extra planks for a controlled pick test, equip and use the pick, jump, toggle flight, reload a snapshot, test respawn and check equality of the assembled rank images.

Run python survival_benchmark.py --native for the separate Wildlands workload. Seed 314159, fixed simulation step 1/60 s, turn 4 degrees per frame and jump at frame 10. Reset the pose at each pass. Each board count has three passes in rotated order, five warm-ups then 90 timed frames. Time game simulation through the display flip including daytime palette, full HUD and any retries. Check identical raw rank-assembled indices for every pose. The untracked private/survival-runs folder keeps timestamps, source seals, raw frame times and hashes. The 2027-01-01 run at 14:26 UTC measured 22.67, 41.07 and 54.45 FPS for A, AB and ABC with zero retries. The display is 960 by 540 and all visibility remains on the workers at 192 by 108. Different scenes and timing boundaries prevent a direct comparison with the historical Medieval benchmark.
