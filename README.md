# Primal Instinct • Lost Territory

Survive a dinosaur hunt across a stormy quarry, jungle roads and flooded outposts. Steer the jeep with **W A S D**, hold **Q** to look back and tap **G** to throw a flare. Use **Play T. rex chase** to get straight into the action or press **Enter** for Island Run. Press **F1** for the on-foot controls or **F3** for the campaigns.

[Player guide](Guide.md) · [How we built it](BUILD-NOTES.md) · [Selected prompts](PROMPTS.md) · [Credits](CREDITS.md)

The game runs from the included assets and WebAssembly runtime. The browser edition lives in this separate project. It uses the original engine sources in `crossfire` with the Lost Territory extensions. See Guide.md for the controls.

## Build locally

From the project root, run the following commands with Python 3. The basic build uses the standard library and the prepared assets.

```sh
python3 web/bake/inline.py Lost-Territory.html
python3 web/serve.py --no-open
```

Open the HTML directly, or use the local server address printed by the second command. The server binds to loopback. The complete contents of web/site can also be served as static files with index.html at the root. Files under lib must retain their names and the server must serve .wasm as application/wasm.

## Smoke tests

With the local test dependencies in web/package.json and Chrome available, run the following after building. The array check also needs NumPy.

```sh
python3 web/tests/array-roundtrip.py
node web/tests/premiere.js Lost-Territory.html
node web/tests/creature-poses.js Lost-Territory.html
node web/tests/survivor-contact.js Lost-Territory.html
```

For a network recovery test, pass the local server URL to `node web/tests/network.js`. The test deliberately returns a 503 error on the first island request. It checks the message, retries the load and drives the jeep. Keep `?qa` for local tests only. The ordinary play URL does not expose the test console.

## Train, difficulty, wildlife and crossings

Use Difficulty on the title or pause screen, or press D on either screen. F3 → Launch also includes custom options. For a railway drive, start Expedition and open Fleet → Rail convoy. Controls and migration details are in Guide.md.

The browser regression tests launch.js, pause-difficulty.js, balance.js, solid-props.js, surface-damage.js, field-restore.js, fleet-clearance.js, habitat.js, intelligence.js, flood.js and railway.js take a local HTML path, for example `node web/tests/railway.js /absolute/path/to/game.html`. Field rules and save migration live in web/src/fieldrules.py. Railway assets are generated with web/bake/railstock.py and kit/railfx.py. The packaged assets are included for offline builds.

## Extinction

Use F3, select Genesis II for the 20-chapter campaign, or start Expedition to visit the eight new regions. See Guide.md for the field controls and limits of the local multiplayer mode. The new campaign uses a separate checkpoint and three optional local world slots.

The new systems live under web/src. The main files are extinction.py, lastsignal.py, frontiers.py, research.py, expedition_fleet.py, outposts.py, chronicle.py and teamplay.py. Keep the original mode indices and vehicle IDs stable for older saves and replays.

With the existing Chrome and Playwright setup, run `node web/tests/signal.js /absolute/path/to/game.html` for a deterministic route through the 20 chapters. Use the same arguments with operations.js, survival-modes.js, exploration.js, world-restore.js, extinction.js, expedition-fleet.js and extinct-wildlife.js. Supply a second path as a scratch screenshot directory when desired. Tests use a clean browser profile and an offline file. The campaign test uses Explorer controls. The other tests use targeted setups, including setting the simulation clock for the long challenge.

## Genesis expansion

Open **F3 Extinction** and select **Genesis**. The field desk is in web/site/genesis.js. The Python entry point is web/src/genesis.py. The browser loads the outer terrain and habitat buffers once, on demand. web/src/arch.py places towns, terrain and tagged collision. web/src/aviation.py and huntpack.py handle the fleet and new creatures. The additional WebGL pass is in web/src/forward.inc.

The three aircraft meshes are included in web/baked/flight.npz. To rebuild them with the optional local Blender Python environment, run `local-blender web/bake/flight.py web/baked` from the project root. Rebuild the standalone page after any edits.

### Replaying Genesis

Use the locally installed Playwright Core and Chrome. Run the following commands from the project root, with a fresh destination for evidence.

```sh
node web/tests/genesis-playthrough.js Lost-Territory.html /tmp/genesis-evidence
python3 web/tests/contact.py
python3 web/tests/survival-supplies.py
```

The browser test begins at the menu in an offline profile. By default it follows the Medium route to Second dawn through all twelve chapters, drives the convoy and boat, defends both objectives, tranquilises Subject 17 and flies out. It uses keyboard and mouse input. Read-only telemetry guides movement and records the chapter sequence, health, inventory and WebGL status alongside the screenshots. Animal positions and timing can vary. The Python checks cover the attack transition into smoke cover, limited pack space, camp access, radio beacon power, altitude, roof gun targeting, flight contacts, engine failure, repairs and fuel upgrades.

Append `lone`, `rescue`, `whistle`, `containment` or `dawn` to the Node command to choose the corresponding route. The test checks the actual ending and all five choices. Give each run its own output directory.

Check a completed run with `python3 web/tests/verify-playthrough.py /tmp/genesis-evidence/inputs.jsonl`. The reader checks ordered chapter or day coverage, the Medium difficulty progression, clock continuity, WebGL status and the victory conditions. It reports gaps of five game seconds or more as incomplete evidence. It only reads local records and does not run or modify the game.

For isolated scenario checks, `node web/tests/genesis.js Lost-Territory.html` and `node web/tests/genesis-boundaries.js Lost-Territory.html` set up mission states directly in temporary profiles. Keep those results separate from full playthroughs.

## Source layout

- crossfire contains the simulation, species, collision, field equipment, vehicles, scene assembly, shaders, geometry and stereo effects. field.py and ruins.py implement the new game systems. districts2.py connects tagged scene parts to navigation.
- web/src contains the input, map, inventory, checkpoint, Canvas and WebGL adapters. Files here override shared modules of the same name at packaging time.
- web/baked contains generated WebGL renderer code and precomputed scene arrays. The bundle overlays these on the shared files before applying web/src.
- web/site contains the browser host, local runtime, wheels and licenses. The packaging script creates island.zip and the audio bank from the project.
- kit contains the extra equipment and foley generators. crossfire/wildkit contains the wildlife generator. The generated assets are included.

After editing the shared renderer or static scene generators, regenerate the baked files with **python3 web/bake/renderer_bake.py** and **python3 web/bake/hudbake.py** before bundling. A changed district mesh also needs the province step below. Run each optional generator into a fresh temporary directory, inspect the archives, then copy the matching files into web/baked before bundling. Prebuilt overrides in web/baked take precedence over files with the same names in crossfire.

```sh
dest=$(mktemp -d)
local-blender kit/detail.py "$dest"
local-blender kit/understory.py "$dest"
(cd crossfire && python3 -c 'import bake_province,sys,pathlib; bake_province.bake(pathlib.Path(sys.argv[1]))' "$dest")
```

The first two scripts use the local Blender Python module with automatic script execution disabled. They generate detail.npz, relief.npz and botany.npz. The final step generates province.npz. These optional generation steps use NumPy, Pillow and pygame-ce. The specialized model and foley scripts have further dependencies such as SciPy, embreex and imageio-ffmpeg. None of them is required to run the prepared game.

## Local checks

Run **python3 checks.py** with NumPy available. From crossfire, **PYTHONPATH=. python3 wildkit/check.py** tests wildlife behavior. The optional kit/inspect_models.py checks Blender meshes from plain NumPy data.

Use a local installation of playwright-core matching web/package.json and a desktop Chrome installation for the browser checks. From web, use **node tests/territory.js 'http://127.0.0.1:8787/?qa'** or **node tests/inputs.js 'http://127.0.0.1:8787/?qa'** with the actual loopback address. Both also accept an absolute file URL ending in ?qa and set the browser offline for that test. The QA flag exposes the running simulator to the test page. Use the plain URL for normal play. tests/access.js additionally uses a local axe-core installation and requires loopback. tests/impact.js accepts an absolute offline QA URL and a label for a deterministic scene check.

From the project root, run `node web/tests/mouse-look.js Lost-Territory.html` to check vertical aim, edge turning, direction changes, vehicle views and flight recentering in offline Chrome. The test uses an uncaptured mouse and separately simulates captured mouse movement.

Run `node web/tests/road-trip.js Lost-Territory.html` from the project root for an offline check of both sides of the 50 doors, garage openings, vehicle impacts, helicopter deployment and a seeded 24-second Survivor drive. It sets up starting positions and steps the browser simulation at fixed intervals.

Run `node web/tests/marine.js Lost-Territory.html` to check all four aquatic hunters, attack cues, avoidance, boat strikes, ejection and reboarding. Append a screenshot directory to capture key frames. Run `node web/tests/water-fire.js Lost-Territory.html` for real browser controls and firing while swimming.

Run `node web/tests/dive.js Lost-Territory.html` in offline Chrome to check keyboard and mouse diving, depth control, the flashlight, shooting and reloading against a Tylosaurus, surfacing and reboarding. It also advances the breathing model through a full reserve, drowning damage and recovery. Pass a screenshot directory as a second argument to inspect the lamp, fight and low-air warning. The marine test covers predator tracking at depth, shooting all four species, vertical evasion and ascent restrictions under a hull.

The browser streams the nearby riverbed from the movement height grid. Its underwater models are included in `crossfire/benthos.npz`. To regenerate them separately, run `local-blender kit/benthos.py NEW_FILE.npz` with Blender's bpy and NumPy, inspect the result, then replace the model archive before bundling. No Blender installation is required to play or package the existing build.

Run `node web/tests/habitat.js Lost-Territory.html` for a fixed-step browser check of the lodge hearths, wildlife counts, a swim across the east river, the road bridge and the passage beneath it, boat launches, Delta crossings and the Red tide checkpoint. Add an empty output directory as the last argument to save inspection frames.

Run **node tests/fleet.js** with the same QA URL to drive all eleven vehicles, fire while moving, throw flares, land and disembark. **node tests/field.js** checks cover, weapons, travel and a campaign reload in a temporary browser profile. **node tests/trails.js** accepts the QA URL and an output directory for matching views of the motorcycle and quad. Use a fresh directory for each run. The Blender check in **kit/check_steering.py** verifies contact between the frame and the rotating controls in the baked models.

Campaign checkpoint data is stored only in the active browser profile. No game server, external API, account, telemetry service or CDN is needed.

## Graphics checks

From crossfire, run `PYTHONPATH=. python3 ../kit/check_detail.py --full` with the original geometry dependencies and ModernGL for the skinned wall sweep. From the project root, `local-blender kit/check_steering.py` checks steering at both limits.

From web, use `node tests/graphics.js 'http://127.0.0.1:8788/?qa'` with the local server running on the matching port. This checks switching presets, saving display preferences and sampling the animation frame rate. Use `node tests/visuals.js URL_WITH_QA EXISTING_DIRECTORY` for fixed views, and `node tests/playshots.js URL EXISTING_DIRECTORY` for the live quarry encounter. The fixed views use scene setup and camera control. The live test uses the standard menu and player inputs.

## Performance and image comparison

The included `web/baked/speed.wasm` handles plant visibility and joint transforms for wildlife. It uses a separate, growable buffer for plant data and temporary space for each pose. The renderer falls back to the original numerical path if the module is unavailable. Regenerate it after editing `web/bake/speed.c` with `python3 web/bake/speed.py` from the project root, then rebuild the HTML. This optional step requires local Node and Clang with the wasm32 target. The script checks that the object runs without a linker, relocation processing or additional browser imports.

From web, compare two standalone files with the same local Chrome, power settings and display. Leave other workloads idle. The following examples assume BEFORE and AFTER are absolute paths to the two HTML files. The live run starts Ambush through the keyboard and records animation frame intervals over 6.5 seconds, following a short warmup. The deterministic replay holds High at 1600 × 900 with fixed time steps. Each replay measures game update and draw submission on the main thread, excluding the first 25 steps and the frames immediately following screenshot readback. WebGL query durations are separate and can overlap CPU work. The capture contains the game scene, excluding the separate HUD.

```sh
dir=$(mktemp -d)
for version in before after after before before after after before
do
    file="$BEFORE"
    if [ "$version" = after ]; then file="$AFTER"; fi
    node tests/live-speed.js "$version" "$file" "$dir/live.jsonl"
done
for version in before after after before before after after before
do
    file="$BEFORE"
    if [ "$version" = after ]; then file="$AFTER"; fi
    run=$(mktemp -d "$dir/$version.XXXXXX")
    node tests/speed.js "$file" "$run"
done
node tests/parity.js "$BEFORE" "$dir/ref"
REQUIRE_FAST=1 node tests/parity.js "$AFTER" "$dir/check"
```

Compare the median FPS across runs and median frame costs per scene from the stats.jsonl files. The parity test records two views per island region and varying time steps for four scenarios. Compare corresponding PNGs and JSON states in ref and check. It also checks the compiled poses against the reference implementation when the kernels are active. Set REQUIRE_FAST=1 when testing a build that must use the compiled kernels. Keep each run in a fresh directory.
