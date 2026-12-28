# DeskBot · Character Shell Workbench

**English** · [简体中文](README.zh-CN.md)

While you work, your DeskBot lives a little life of its own. One morning it comes home from the bakery with a wish. Could you print it a pair of horns, a warm apron and two paws to hold its first croissant?

[**Try the offline fitting room**](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-ember-18/Ember-S17.html) · [**A1 mini trial kit**](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-ember-18/Ember-S17-A1-mini.zip) · [Make a new character](docs/QUICKSTART.md)

<p align="center">
  <img src="drawing/18/media/portrait.png" width="48%" alt="Ember holds the croissant with a smile on the display">
  <img src="drawing/18/media/matte.png" width="48%" alt="The same fitted print meshes with one color and the screen off">
</p>

*Ember · The First Croissant*　/　Two renders of the same fitted shell. The left adds paint and a screen expression. The right shows the print geometry in one color.

> “I gave the postman one end and saved you the other. Can we split the middle when you finish?”

Open **Ember-S17.html** in a desktop browser and choose **English**. Turn the head, separate the magnetic panels and try the four spool colors. Write Ember a note, try another outfit, then bring her back. The same companion keeps the note.

Ready to make it? Extract the ZIP and open **index.html**. It includes the fitting room, the editable Bambu Studio projects, eight STLs, a Blender assembly and a character profile.

## Look under the ear

| Original drawing | Local model · earlier trial | Hunyuan web export | Four fitted panels |
| :---: | :---: | :---: | :---: |
| ![Profile drawing](drawing/18/inputs/web18-ember/02-right.png) | ![Earlier local mesh](drawing/17/media/ember-crest/raw-left.png) | ![Imported web mesh](drawing/18/media/raw-left.png) | ![Fitted STL profile](drawing/18/media/clay-left.png) |

The second curl is easy to lose. Compare the profiles with the textures off. The web mesh preserves both tips and the shallow bands on the horns. Fitting the shell softens the curls and the collar. The four-view silhouette overlap rose from **93.93%** for the local mesh to **95.42%** for the web mesh. The assembled shell scores **94.32%**. The separate 45° check stayed close to 84% throughout. That view still shows a difference in depth. [See all five checks](drawing/18/README.md).

## From the wish to the desk

1. **Sketch over the core.** The [45° guide](drawing/15/S17-window-45.png) combines screen, rim and microphones in one dark window. The head and body need room to move independently.
2. **Check the four views.** Compare both sides against the approved concept. Check the screen angle and room for the fasteners. Hand the [four individual images](drawing/18/inputs/web18-ember) to [Hunyuan 3D](https://3d.hunyuan.tencent.com/). Keep the original 45° image for comparison.
3. **Inspect the GLB.** Import the web export, join coincident texture seams and project the surface back onto the drawings. If a curl disappeared here, revisit the views before cutting plastic.
4. **Fit the shell.** Scripts carve the cavity, preserve the ports, cut four panels and locate the magnets and pins. Inspect the assembled print geometry in one color.

<p align="center"><img src="drawing/18/media/split.png" width="90%" alt="The head and body shells separated along their mounting directions around the S17"></p>

## First print

Start with the [Fit coupon](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-ember-18/00-calibration.3mf). Test the short pair for the head and the long pair for the body. Keep the supplied orientations. The notch marks the end with the closure magnet. Check pin fit before printing the outfit at 100% scale.

| A1 mini · 0.4 mm nozzle · PLA Matte · 0.12 mm layers | Material | Slicer estimate |
| --- | ---: | ---: |
| Fit coupon, separate | 5.62 g | 38 min |
| Plain · three plates | 84.48 g | 6 h 13 min |
| [Four-color plate](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-ember-18/Ember-S17-4color.3mf) · one plate with automatic filament switching | 251.98 g | 25 h 54 min |

Both choices make the same four panels and four pins. Pick one. The four-color estimate includes supports, purging and the prime tower. The interactive view reads the color of each of the 310,854 panel triangles from the editable 3MF. [See the plate check](drawing/18/evidence/inks.json).

| Rear opening aligned | Turned 180° |
| :---: | :---: |
| ![Straight plug with room through the rear cutout](drawing/18/media/port.png) | ![The reversed front panel covers the plug path](drawing/18/media/reverse.png) |

**The body can close backwards.** Power off. Keep the core magnets in place and remove the original outer slider if fitted. Align the U-shaped opening with the base USB port and switch. Close the croissant panel, then fit the head. [Magnet and pin map](drawing/18/media/map-en.svg)

The [18 original components](drawing/18/source-check.json) keep their positions. The digital trial found a [1.48 mm minimum wall sample](drawing/18/evidence/assembly/manifest.json) and a [1.25 mm lower bound](drawing/18/evidence/seating.json) on vertical clearance with 0.38 mm of body lift. A separate 1 mm lift leaves just 0.63 mm below the head. Support the core when moving it. The head gains an estimated 39.51 g. Physical fit, motor load, sound, touch, cables and repeatable recognition still need a device trial.

## She remembers the bakery

Two small magnets hide inside the front body panel. A device can learn a new set from three independent fittings. Confirm its matching head to recall the [role, voice and expression notes](drawing/18/evidence/set.json). The browser rehearsal keeps one shared note for the session and uses [simulated signals](drawing/18/evidence/recognition-simulation.json).

[Blender assembly](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-ember-18/Ember-S17.blend) · [Geometry GLB](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-ember-18/Ember-S17-geometry.glb) · [Release notes](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/tag/s17-ember-18) · [Checksums](docs/S17-Ember-SHA256SUMS.txt)

[Build another character](docs/QUICKSTART.md) · [Trial log](drawing/18/README.md) · [Earlier collection](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/tag/s17-wishlab-1) · [Project history](docs/PROGRESS.md)

[MIT](LICENSE) · [Three.js](web/vendor/THREE-LICENSE.txt) · [Local Hunyuan3D model license](models/Hunyuan3D-2mv/LICENSE) and [notice](models/Hunyuan3D-2mv/NOTICE)
