# DeskBot · Character Shell Workbench

**English** · [简体中文](README.zh-CN.md)

Design swappable magnetic shells for the **DeskBot S17** desktop companion. Each set pairs four 3D-printable pieces with a story, a voice brief and expression cues. The idea is to give the same companion a new role each time it changes clothes.

<p align="center">
  <img src="drawing/16/art/sprig.png" width="32%" alt="A moth cradles a sleeping star">
  <img src="drawing/17/volume/calf-b/intent.png" width="32%" alt="Ember holds a warm croissant">
  <img src="drawing/16/art/dew.png" width="32%" alt="A tiny snail rides in the moth’s hair">
</p>

<p align="center"><em>Three concepts for the same core · First Light / Threefold Croissant / Hitchhiker</em></p>

> On opening day at the bakery, Ember baked a croissant with three folds. One for the postman, one for you. She’s still holding the biggest one, waiting for you to finish work.

[**Explore eight designs** · 1.09 GB](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-wishlab-1/DeskBot-S17-Workbench.zip)　·　[Ember’s A1 mini kit · 53 MB](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-wishlab-1/ember-crest-A1mini.zip)　·　[Blender assembly](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-wishlab-1/ember-crest-assembly.blend)　·　[All files](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/tag/s17-wishlab-1)

Extract the full archive and open `index.html` in a browser. The offline gallery is in Chinese. Drag the slider to compare the drawing, generated mesh and assembled parts.

## Can you recognize the croissant in one color?

| Drawing | Hunyuan3D | Assembled STL | Color preview |
| :---: | :---: | :---: | :---: |
| ![Drawing](drawing/17/media/ember-crest/input-front.png) | ![Hunyuan mesh](drawing/17/media/ember-crest/raw-front.png) | ![STL assembly](drawing/17/media/ember-crest/clay-front.png) | ![Color study](drawing/17/media/ember-crest/front.png) |

In an early version, color alone defined one of the grooves. Raising the middle fold in the drawing gave the mesh two distinct grooves. The horns needed a different fix. Shortening the seam transition at their roots reduced the median local depth error from **1.61 to 0.13 mm** relative to the original mesh.

[Exploded view](drawing/17/media/ember-crest/explode.png) · [Original mesh](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-wishlab-1/ember-crest.glb) · [Seam measurements](drawing/17/media/ember-crest/selection.json)

## From a wish to four pieces

1. **Start with the core.** Draw over a [45° projection](drawing/15/S17-window-45.png). The display, rim and microphones share one dark window. Leave the head free to turn.
2. **Check the drawing.** Use the [four-view template](drawing/17/guide/S17-four.png). The workbench checks scale, screen tilt, clearance and fastener space before 3D generation.
3. **Check the mesh.** Generate with Hunyuan3D-2mv or import a GLB. Compare its silhouette with all four views and the original 45° drawing. Large differences go back to the drawing with a marked reference.
4. **Build the shell.** Scripts cut the cavity and ports, split the head and body, place magnets and pins, then check motion, wall thickness and fit before slicing.

## First print

Start with the [fit coupon](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-wishlab-1/00-calibration.3mf). For Ember’s three single-color plates, Bambu Studio estimates **85.29 g** and **6 h 5 min** on an A1 mini with a 0.4 mm nozzle, 0.12 mm layers and PLA Matte.

**Digital prototype.** The next bench tests cover physical fit, head load, touch, audio and recognition using the two hidden ID magnets. Recognition tests so far use simulated readings.

[Build a character](docs/QUICKSTART.md) · [Experiment log](drawing/17/README.md) · [Checksums](docs/S17-WishLab-SHA256SUMS.txt) · [Earlier work](docs/PROGRESS.md)

[MIT](LICENSE) · [Three.js](web/vendor/THREE-LICENSE.txt) · [Hunyuan3D license](models/Hunyuan3D-2mv/LICENSE) and [notice](models/Hunyuan3D-2mv/NOTICE)
