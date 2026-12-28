# Make a shell for the DeskBot S17

[Project](../README.md) · **English** · [简体中文](QUICKSTART.zh-CN.md)

## Take a first look

Download the [**Download the offline fitting room**](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-ember-18/Ember-S17.html) and open the HTML file in a desktop browser. Switch to English at the top. From **Assembly**, compare the original mesh, the four-color plan and the rear connector. In **Collection**, leave Ember a note and switch outfits. This rehearsal uses synthetic sensor readings and lasts for this browser session.

To print, extract the [**A1 mini trial kit**](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-ember-18/Ember-S17-A1-mini.zip) and open `index.html`. Start with `trial/00-calibration.3mf`. Choose either the three single-color projects in `plates/` or the single four-color project in `optional/`. The four-color option needs automatic filament switching. Keep the supplied orientations and slice at 100% in Bambu Studio. Test magnets and pins before assembly. Align the U-shaped rear cutout to the base USB and switch, then close the croissant panel. A reversed body can still close.

[Earlier designs and nine trial projects](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/tag/s17-wishlab-1) · [Current file hashes](S17-Ember-SHA256SUMS.txt)

## Set up a workstation

For new builds, use Windows, Python 3.11 and Node.js 20 or later. The sample geometry in `assets/` is enough for the drawing checks.

```powershell
git clone https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench.git
Set-Location DeskBot-Character-Generate-Workbench
py -3.11 -m venv .venv
$py = './.venv/Scripts/python.exe'
$env:PYTHONUTF8 = '1'
& $py -m pip install -r requirements.txt
npm ci --ignore-scripts
if (!(Test-Path ./config/local.json)) { Copy-Item ./config/local.example.json ./config/local.json }
```

Set `blender` and `bambu` in `config/local.json` to the installed executables. This run used Blender 5.3.0 and Bambu Studio 02.08.02.61. Start the Chinese desktop app with `& $py workshop.py` or follow the commands below. The image and 3D services are handoffs. The checks, shell geometry and slicing run on the workstation.

## Repeat Ember without another web job

Save the trial ZIP and [Geometry GLB](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-ember-18/Ember-S17-geometry.glb) in the checkout root. The first command compares the STL triangles with both plate layouts and checks the viewer colors. The second uses the archived drawings and ID pocket locations, then rebuilds the eight standard parts in a fresh job. It compares their hashes with the published set. Supply an unused job name on each repeat.

~~~powershell
& $py drawing/18/verify_kit.py ./Ember-S17-A1-mini.zip --geometry
& $py drawing/18/replay.py ./Ember-S17-geometry.glb --code ember-trial
~~~

The standard output includes the printable shape, placement and assembly. Ember’s four-color painting and story page are separate release work. [Compare the two replays](../drawing/18/evidence/replay.json).

## Follow a new wish

```powershell
& $py produce.py new bakery-01 --title Ember --wish 'Save the biggest piece for you.' --rounded --folds
```

1. Send `jobs/bakery-01/intent/45/brief.txt` and its sibling `S17-window-45.png` to your image model. Save the resulting PNG as `jobs/bakery-01/oblique.png` and run `& $py produce.py oblique bakery-01`.
2. After approval, follow `views-brief.txt` with the approved concept and [four-view template](../drawing/17/guide/S17-four.png). Arrange front, character’s right, back and character’s left in reading order. Save the square sheet as `jobs/bakery-01/sheet.png`. Run `& $py produce.py check bakery-01`.
3. Open the approved folder under `jobs/bakery-01/precheck/ready/` from the desktop app. Upload its four PNGs to [Hunyuan 3D](https://3d.hunyuan.tencent.com/studio/creation/model/high). Match the **character’s** right to `02-right.png` and left to `04-left.png`. Keep 45° for comparison. Save the corresponding self-contained GLB as `bakery.glb` in the checkout root. Run the model step and inspect `jobs/bakery-01/precheck/projection-review.html` before the build.

```powershell
& $py flow17.py model bakery-01 --import-glb ./bakery.glb
& $py flow17.py build bakery-01
```

The default flow waits for a GLB. The earlier [local comparison](本机引擎.md) needs a separate environment, a fresh job and an explicit `--local` on the model step.

Inspect `jobs/bakery-01/result.json` and the ZIP it names. Start with `trial/00-calibration.3mf`. Play frames 1–230 of `assembly.blend` to review the assembly path.

If a drawing or mesh needs revision, use `& $py produce.py revise bakery-01 --as-code bakery-02`. The new job keeps the accepted concept and marks the problem areas. Use `--rounded` for a rounded seated body and `--folds` for a three-part object held at chest level. Omit both for a general character.

## Register a whole outfit

The device supplies the recordings. Keep the sensor, resting pose, surroundings and motor state consistent. Use CSV header `device,sensor,ms,x,y,z,idle`. A useful starting sample is 60 rows at 10–20 Hz, monotonic milliseconds, signed raw integer axes, and `idle=1` while still. The device and sensor names must be the same throughout. The CSV reader and local registry are included. The device still needs live sampling, real field calibration, speech and expression playback.

Take one bare reference on a fresh device. Refit the complete outfit three times and record separate samples. Use the matching kit’s `set.json`. Only add `--confirm-pair` after checking the actual head. Use a fourth recording for the return test.

~~~powershell
$profileFile = './drawing/18/evidence/set.json'
& $py wardrobe.py zero ./bare.csv
& $py wardrobe.py register ./first.csv ./second.csv ./third.csv --profile $profileFile --confirm-pair
& $py wardrobe.py read ./return.csv
& $py wardrobe.py read ./return.csv --confirm-pair
& $py wardrobe.py note ./return.csv --confirm-pair --text 'Save the middle for us.'
~~~

The two hidden magnets identify the body. The pairing step confirms the head. The local journal keeps one editable note across outfits. Review readings that are noisy or too close to an existing set before registering.

### Existing S17 recordings

The desktop collection also reads a short **.log** with time-stamped `Handle: cmd=06` callbacks, if the matching base firmware exports this optional format. It accepts BMM150 and QMC6309 three-axis readings. Single-axis readings and overlapping registration windows are rejected. Each line needs an ISO timestamp with time zone, a tab and the body callback. For example, the following synthetic sample represents a single reading.

~~~text
2026-01-01T00:00:00.000Z	Handle: cmd=06, 02 00 54 FF F2 00 15
~~~

Each file must cover a single mounting with the motor stopped. Choose a local device alias and confirm that condition. Logs omit the device ID and motor state. The CLI accepts these same files with `--device desk-01 --confirm-still` on each command. Use at least 36 consecutive samples. No raw logs are copied into the registry.

## Verify

```powershell
npm test
& $py tests/turn17.py
& $py tests/turn18.py
& $py tests/captures18.py
& $py drawing/18/test_round.py
& $py qa.py
```

For the previous collection, point the variable below at the extracted [archive](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-wishlab-1/DeskBot-S17-Workbench.zip). The last test rebuilds a shell from the bundled GLB and runs the local slicing tools.

```powershell
$env:DESKBOT_REVIEW_ROOT = 'D:/DeskBot-S17-Workbench'
& $py tests/turn17-packages.py
& $py tests/turn17-full.py
```

[Checks and thresholds](../drawing/17/README.md) · [Download hashes](S17-WishLab-SHA256SUMS.txt) · [Publication record](../drawing/17/publication.json)
