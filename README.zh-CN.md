# DeskBot · 角色外壳生成工作台

[English](README.md) · **简体中文**

为 **DeskBot S17** 桌面伙伴设计可磁吸、可收藏的角色外壳。每套包含四片可 3D 打印的壳体，以及角色故事、语气和表情设定。换一身新装，你们的故事接着往下讲。

<p align="center">
  <img src="drawing/16/art/sprig.png" width="32%" alt="眠梭怀抱熟睡的星星">
  <img src="drawing/17/volume/calf-b/intent.png" width="32%" alt="烤霞抱着刚出炉的可颂">
  <img src="drawing/16/art/dew.png" width="32%" alt="小蜗牛搭上了眠梭的顺风车">
</p>

<p align="center"><em>同一个内核，三张意向图 · 初醒 ／ 三瓣酥 ／ 搭便车</em></p>

> 面包铺开张那天，烤霞烤出了一只三瓣可颂。一瓣分给早起的邮差，一瓣留给你。最胖的那一瓣，它还抱在怀里，等你收工后一块儿吃。

[**八款离线对照** · 1.09 GB](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-wishlab-1/DeskBot-S17-Workbench.zip)　·　[三瓣酥 A1 mini 试制包 · 53 MB](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-wishlab-1/ember-crest-A1mini.zip)　·　[Blender 装配工程](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-wishlab-1/ember-crest-assembly.blend)　·　[全部文件](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/tag/s17-wishlab-1)

完整解压后，用浏览器打开 `index.html`。拖动分隔线，在同一视角下比较画稿、混元原模和装配后的实形。

## 只用一种颜色，还能认出它怀里的可颂吗？

| 正面画稿 | 混元原模 | 单色 STL 装配 | 涂装预演 |
| :---: | :---: | :---: | :---: |
| ![正面画稿](drawing/17/media/ember-crest/input-front.png) | ![混元原模](drawing/17/media/ember-crest/raw-front.png) | ![单色分件装配](drawing/17/media/ember-crest/clay-front.png) | ![涂装预演](drawing/17/media/ember-crest/front.png) |

早期模型去掉颜色后，酥皮少了一道分界。重画时把中瓣抬高、两道沟槽画深，单色模型里终于能看清三瓣。牛角的细纹则在制壳时被接缝遮住。缩短角根两侧的过渡后，这一带相对原模的深度误差中位数从 **1.61 mm 降到 0.13 mm**。

[四片拆装图](drawing/17/media/ember-crest/explode.png) · [三维原模](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-wishlab-1/ember-crest.glb) · [接缝对照数据](drawing/17/media/ember-crest/selection.json)

## 从一个愿望到四片外壳

1. **从内核起稿。** 在真实内核的 [45° 投影](drawing/15/S17-window-45.png)上画角色。屏幕、窄框和双麦合成一块深色空窗，头身之间留出旋转间隙。
2. **先验画稿。** 依据[四面底图](drawing/17/guide/S17-four.png)重绘。程序检查比例、屏幕斜率、包裹空间和固定件余量，通过后再生成三维。
3. **原模回投。** 用混元 Hunyuan3D-2mv 生成或导入 GLB，逐面比对四视图，再用最初的 45° 意向复核。偏差过大时，工作台标出问题，退回重绘。
4. **分件试切。** 程序挖内腔、开功能孔，将头套和衣身各分前后两片，布置磁铁与定位销。通过旋转、壁厚和装配检查后试切片。

## 第一次试印

先打印[配合试片](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-wishlab-1/00-calibration.3mf)。三瓣酥角纹版按 A1 mini、0.4 mm 喷嘴、0.12 mm 层高和哑光 PLA 试切，三盘单色工程预计合计 **85.29 g，约 6 小时 5 分钟**。

**目前为数字试制。** 下一步实测装配手感、转头负载、触控和收音，并标定衣身内两枚识别磁铁。当前识别流程已用模拟读数验证。

[制作新角色](docs/QUICKSTART.zh-CN.md) · [实验记录](drawing/17/README.md) · [下载校验](docs/S17-WishLab-SHA256SUMS.txt) · [早期探索](docs/PROGRESS.md)

[MIT 许可](LICENSE) · [Three.js](web/vendor/THREE-LICENSE.txt) · [混元许可](models/Hunyuan3D-2mv/LICENSE)与[声明](models/Hunyuan3D-2mv/NOTICE)
