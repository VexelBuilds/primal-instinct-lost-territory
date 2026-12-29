# How we built Primal Instinct • Lost Territory

Start **Play T. rex chase** and hold **W**. Look back with **Q**, throw a flare with **G**, then try **2** from the menu. In the first encounter the dinosaur tracks a moving vehicle. In the second, a raptor can grab the vehicle, putting the player, weapon and animal in the same moving frame. These short encounters exercise many of the same systems as the campaigns.

## Building with Astra in Codex

We developed the game iteratively in Codex. The project thread records GPT-6.3 Astra. The human creator chose the fantasy, tested the controls and reported examples such as walking through supplies, relentless vehicle attacks and a river that felt like a wall. We turned those observations into smaller requests for movement, animation, collision, world design and regression tests. The [prompt selection](PROMPTS.md) shows how the design evolved.

For this release, parallel Codex agents worked on the opening, creature animation and survivor rendering in separate parts of the code. The integration pass handled asset compression, cold-load tests, campaign replay and release packaging. The project also uses existing libraries and an attributed T. rex model. See [credits](CREDITS.md).

## What runs in the browser

- **Simulation.** The desktop Python game runs locally in Pyodide. Browser adapters in `web/src` connect its input and rendering interfaces to JavaScript. The game steps movement and attacks in small increments so a long frame cannot resolve an entire chase in a single jump. The ordinary site has no remote inference dependency.
- **Pursuit.** See `crossfire/awareness.py` for perception, pack coordination and interception. The wall sweeps in `crossfire/wallguard.py` check the travel path against nearby geometry. Destruction changes what can block the next approach.
- **Animation.** The survivor and wildlife use weighted meshes. Bone transforms combine locomotion with aiming, turning, grabs and recoil. A sharp raptor pivot once made the body almost flat. The regression in `web/tests/creature-poses.js` measures the root transform through the turn. The companion survivor check measures actual skinned soles against the deck.
- **Rendering.** WebGL 2 draws the island from prepared terrain and vegetation buffers. Shaders add wet highlights, canopy shade, cloud lighting and water reflections. A small WebAssembly module built from `web/bake/speed.c` helps with vegetation visibility and wildlife transforms. The quality presets and resolution controls let the same simulation run with different rendering costs.
- **Water and transport.** Surface swimming, diving, breath, weapon use and marine attacks share the player state. Air, water, land and rail vehicles have different movement rules. See `web/src/aviation.py`, `railway.py` and `expedition_fleet.py` for deployment and vehicle systems.
- **Campaigns and saves.** Genesis and Genesis II share the field desk. Story choices, objectives, local saves and the survival modes use the same island. The standalone file and each website origin keep separate browser storage. The game ships with its audio bank and runtime.

## Getting to the first frame

The browser package includes large arrays for geometry, plant placement and surface detail. Neighboring vertex records interleave unrelated values. The packer separates their byte positions, stores differences for large 8-bit textures and compresses the streams. A lazy decoder reconstructs the original arrays as they are requested. The build uses the Python standard library. The original authoring files stay in their normal NumPy format.

The island archive went from 68,200,920 to 51,188,534 bytes. The round-trip test compared 324 arrays in 22 files, including types, shapes and 140,735,614 bytes of content. This measures lossless packaging. The visual improvements come separately from the shaders and animation code.

## How to examine the work

1. Build with the commands in [README](README.md). Run the smoke tests there.
2. Run `node web/tests/genesis-playthrough.js Lost-Territory.html run-dawn dawn` in a fresh evidence directory. The driver uses keyboard and mouse input and reads telemetry. Verify the log with `python3 web/tests/verify-playthrough.py run-dawn/inputs.jsonl`.
3. Use `node web/tests/signal.js Lost-Territory.html` for the scripted 20-chapter route and ending rules. This test uses controlled simulation states. It serves a different purpose from a real-time player replay.
4. Run `node web/tests/speed.js Lost-Territory.html samples` on a quiet machine. Record the resolution, preset and frame intervals alongside the browser version. High refresh rates, the graphics driver and thermal conditions affect results.
