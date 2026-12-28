# DeskBot · 桌宠角色外壳工作台

[English](README.md) · **简体中文**

你在桌前工作，桌角的伙伴也在另一个世界过着自己的日子。等它许下一个愿望，你就能把新角色打印出来，穿到同一台 **S17** 上。今天它从面包店回来，想要一对小角、一件围裙，还有两只抱得住可颂的手。

[**打开单文件试衣间**](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-ember-18/Ember-S17.html) · [**A1 mini 试制包**](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-ember-18/Ember-S17-A1-mini.zip) · [制作新角色](docs/QUICKSTART.zh-CN.md)

<p align="center">
  <img src="drawing/18/media/portrait.png" width="48%" alt="烤霞抱着可颂，屏幕亮起">
  <img src="drawing/18/media/matte.png" width="48%" alt="同一套打印网格的熄屏单色装配渲染">
</p>

*烤霞 · 第一只可颂*　/　两张图都从同一套装配网格渲染。左图预演涂装和屏幕表情，右图看单色打印形体。

> 「左边那瓣给了邮差，右边这瓣留给你。最厚的这一瓣，等你收工，我们分着吃好不好？」

下载 **Ember-S17.html**，用桌面浏览器打开。转动头部，拉开四片磁吸外壳，切到四色看分色。给烤霞留一句话，换上另一套角色，再把她换回来。她还记得那句话。

准备动手时，解压试制包并打开 **index.html**。里面有试衣间、可编辑的拓竹工程、八件 STL、Blender 装配和整套角色档案。

## 看看耳朵底下的两绺卷毛

| 右侧原稿 | 上轮本地白模 | 混元网页白模 | 四片装配 |
| :---: | :---: | :---: | :---: |
| ![右侧画稿](drawing/18/inputs/web18-ember/02-right.png) | ![本地原模](drawing/17/media/ember-crest/raw-left.png) | ![混元网页原模](drawing/18/media/raw-left.png) | ![装配白模](drawing/18/media/clay-left.png) |

关掉贴图，网页原模上的两绺卷毛和牛角浅纹依然可见。装上内核后，卷毛和围领的起伏变浅。四面平均轮廓重合度从本地版的 **93.93%** 提高到网页版的 **95.42%**，制壳后为 **94.32%**。单独保留的 45° 意向图，三轮重合度都在 84% 左右，纵深仍有差异。[查看五个角度的记录](drawing/18/README.md)

## 一个愿望怎样穿到桌宠身上

1. **画在内核的投影上。** [45° 底图](drawing/15/S17-window-45.png)把屏幕、边框和麦克风并成一整块黑窗。头和身体之间留出转动空间。
2. **先查四张画稿。** 对照意向核对左右侧，检查屏幕角度和固定件余量，再将[四张单图](drawing/18/inputs/web18-ember)交给[混元 3D 网页版](https://3d.hunyuan.tencent.com/)。45° 意向图单独留作对照。
3. **把网页原模投回画稿。** 导入 GLB，合并纹理接缝处重合的顶点。如果卷毛在这一步就消失了，先回查画稿。
4. **用程序做装配。** 挖内腔、留接口、分成前后四片、安排磁铁和定位销。再从实际打印网格回看单色效果。

<p align="center"><img src="drawing/18/media/split.png" width="90%" alt="头套和衣身前后分离，中间为原 S17 内核"></p>

## 第一次打样

先打[配合试片](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-ember-18/00-calibration.3mf)。短条试头套，长条试衣身，保留原排盘方向。缺口那端是闭合磁铁位。确认销和磁铁的配合后，整套按 100% 比例试印。

| A1 mini · 0.4 mm 喷嘴 · PLA Matte · 0.12 mm 层高 | 估算用料 | 试切估时 |
| --- | ---: | ---: |
| 单独的配合试片 | 5.62 g | 38 分钟 |
| 单色三盘 | 84.48 g | 6 小时 13 分钟 |
| [四色合盘](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-ember-18/Ember-S17-4color.3mf) · 需自动换色设备 | 251.98 g | 25 小时 54 分钟 |

两种方案共用四片外壳和四枚定位销，选一种即可。四色估算含支撑、换色和清料塔。试衣间从拓竹工程读取全部 310,854 个壳面的颜色。[查看分色核对记录](drawing/18/evidence/inks.json)

| 后片对准接口 | 衣身转反 180° |
| :---: | :---: |
| ![绿色直插头通过后片缺口](drawing/18/media/port.png) | ![装反后前片挡住红色插头](drawing/18/media/reverse.png) |

**衣身反过来也可能吸合。** 断电后取下原外置滑块（如有），内核磁铁留在原位。后片 U 形缺口对准底座 USB 和开关，再合上抱可颂的前片。最后装头套。[查看磁铁与定位销图](drawing/18/media/map.svg)

[内核 18 个部件](drawing/18/source-check.json)保留原位。[数字试装](drawing/18/evidence/seating.json)中，[壁厚采样](drawing/18/evidence/assembly/manifest.json)最小值为 1.48 mm，衣身上移 0.38 mm 时，垂直净距下界为 1.25 mm。另将衣身抬高 1 mm，离头部内核只剩 0.63 mm。搬动时托住内核。头部预计增重 39.51 g。装配手感、电机负载、音频、触控、插线和磁场复装稳定性还需要实机验证。

## 下次穿上，她还记得面包店

两枚识别磁铁藏在衣身前片里。第一次穿上时，整套独立复装三次并记录稳定读数。下次识别出衣身，确认配套头套，就能调回[角色、音色和表情设定](drawing/18/evidence/set.json)。浏览器演练在本次会话中保留一条共用留言，识别使用[模拟读数](drawing/18/evidence/recognition-simulation.json)。

[Blender 装配](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-ember-18/Ember-S17.blend) · [无贴图 GLB](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-ember-18/Ember-S17-geometry.glb) · [版本说明](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/tag/s17-ember-18) · [文件校验](docs/S17-Ember-SHA256SUMS.txt)

[制作新角色](docs/QUICKSTART.zh-CN.md) · [本轮试验](drawing/18/README.md) · [以往收藏](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/tag/s17-wishlab-1) · [项目历程](docs/PROGRESS.md)

[MIT](LICENSE) · [Three.js](web/vendor/THREE-LICENSE.txt) · [本地混元模型许可](models/Hunyuan3D-2mv/LICENSE)和[声明](models/Hunyuan3D-2mv/NOTICE)
