# Make a shell for the DeskBot S17

[Project](../README.md) · **English** · [简体中文](QUICKSTART.zh-CN.md)

## Explore the examples

Open `index.html` in a checkout for the visual comparisons. To take all eight designs and nine trial kits offline, extract the [review bundle](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-wishlab-1/DeskBot-S17-Workbench.zip) and open its `index.html`. The gallery and desktop app use Chinese.

| Gallery control | What to inspect |
| --- | --- |
| 画稿 · Artwork | Original concept, four-view sheet, calibrated inputs |
| 回投 · Reprojection | Silhouettes from the raw mesh and the assembled shell in five views |
| 装配 · Assembly | Port access, split lines, magnet positions and an exploded view |
| 试制文件 · Trial kit | Editable Bambu Studio projects, eight STLs, Blender scene and character profile |
| 实验记录 · Experiments | Rejected drawings, prompts and reasons for a redraw |

## Set up a workstation

Use Windows, Python 3.11 and Node.js 20 or later. The sample geometry in `assets/` is enough for the drawing checks.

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

Set `blender` and `bambu` in `config/local.json` to your executable paths. For an external GLB, the modeling step runs without local weights. For local inference, configure a [separate Hunyuan3D environment](本机引擎.md) with [the engine](https://github.com/Tencent-Hunyuan/Hunyuan3D-2) and [2mv weights](https://huggingface.co/tencent/Hunyuan3D-2mv).

Start the desktop app with `& $py workshop.py` or use the commands below. The image handoff is manual. Geometry checks, feedback, shell construction and slicing run as local scripts.

## Follow one wish

```powershell
& $py produce.py new bakery-01 --title Ember --wish 'Save the biggest piece for you.' --rounded --folds
```

1. Send `jobs/bakery-01/intent/45/brief.txt` and its sibling `S17-window-45.png` to your image model. Save the resulting PNG as `jobs/bakery-01/oblique.png` and run `& $py produce.py oblique bakery-01`.
2. After approval, follow `views-brief.txt` with the approved concept and [four-view template](../drawing/17/guide/S17-four.png). Arrange front, character’s right, back and character’s left in reading order. Save the square sheet as `jobs/bakery-01/sheet.png`. Run `& $py produce.py check bakery-01`.
3. When the drawing passes, generate a GLB from the four approved views. For an external mesh, save it as `bakery.glb` in the repo root. For local inference, omit `--import-glb ./bakery.glb`. Run the build after the model passes.

```powershell
& $py flow17.py model bakery-01 --import-glb ./bakery.glb
& $py flow17.py build bakery-01
```

Inspect `jobs/bakery-01/result.json` and the ZIP it names. Start with `trial/00-calibration.3mf`. Play frames 1–230 of `assembly.blend` to review the assembly path.

If a drawing or mesh needs revision, use `& $py produce.py revise bakery-01 --as-code bakery-02`. The new job keeps the accepted concept and marks the problem areas. Use `--rounded` for a rounded seated body and `--folds` for a three-part object held at chest level. Omit both for a general character.

## Verify

```powershell
npm test
& $py tests/turn17.py
& $py qa.py
```

For the full kit check, point the variable below at the extracted bundle. The last test rebuilds a shell from the bundled GLB and runs the local slicing tools.

```powershell
$env:DESKBOT_REVIEW_ROOT = 'D:/DeskBot-S17-Workbench'
& $py tests/turn17-packages.py
& $py tests/turn17-full.py
```

[Checks and thresholds](../drawing/17/README.md) · [Download hashes](S17-WishLab-SHA256SUMS.txt) · [Publication record](../drawing/17/publication.json)
