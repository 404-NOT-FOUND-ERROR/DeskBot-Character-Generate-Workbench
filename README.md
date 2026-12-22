# DeskBot 角色外壳生成工作台

**S17 愿望工坊** · 让同一个桌面伙伴换上可以收藏、拆装和再次识别的整套角色外壳。

[下载听雨完整评审包](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-rain-17/S17-Rain-17-Full.zip)　·　[观看装配视频](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-rain-17/S17-Rain-17-Assembly.mp4)　·　[项目进度与历史](docs/PROGRESS.md)　·　[全部发布文件](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/tag/s17-rain-17)

| 听雨 · 初夏第一滴 | 单色装配 | 分件与连接 |
| :---: | :---: | :---: |
| ![听雨第十七稿的配色预览](jobs/rain-09/review/hero.png) | ![实际分件装配的单色正视图](jobs/rain-09/review/clay-front.png) | ![前后壳与原机的拆解图](jobs/rain-09/review/explode.png) |

> “我想变成一只守着荷塘的青蛙，把第一滴夏雨接在帽子上。”

**当前进度为数字试制。** 本轮保存了 18 稿原图、11 次四视图三维生成结果和 9 次制壳试验。选用第 17 稿，第 18 稿存在断开的实体。彩色图为 Blender 材质预览，三盘试制件为单色。尚未实机打印、试装、测量声学效果或登记磁场。

## 从哪里开始

| 想做的事 | 入口 |
| --- | --- |
| 直接看完整案例 | 下载[完整评审包](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-rain-17/S17-Rain-17-Full.zip)，解压后双击 `index.html`。可以离线看四面对照、各稿提示词和模型改动 |
| 已克隆仓库 | 打开根目录 `index.html` 进入总览，或打开 `jobs/rain-09/workbench.html` 逐稿检查 |
| 检查模型 | [Blender 装配场景](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-rain-17/S17-Rain-17-Assembly.blend) · [原始 GLB](jobs/rain-09/review/hunyuan-original.glb) · [几何核验](jobs/rain-09/review/report.json) |
| 准备试制 | 阅读[试制说明](jobs/rain-09/READ-ME.md)，下载 [A1 mini 试制包](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-rain-17/rain-09-A1mini.zip)，先打印配合片，再核对三盘 3MF |
| 做一个新角色 | 按下方配置环境，再看[四面起稿及制壳](drawing/07/README.md)和[本机引擎](docs/本机引擎.md) |

GitHub 代码页展示 HTML 源码。请解压或克隆后在浏览器打开本地页面，保留相对目录结构。离线评审不需要安装 Python、Node.js、Blender 或模型权重。

## 一张画如何变成四片壳

1. **愿望与意向。** 从名称、经历和愿望生成提示词。以定型内核的正交投影约束第一张图，角色、姿态和装饰可以变化。
2. **四面重绘。** 正面保留屏幕与含双麦的窄边框，四面都要留出头身缝。侧后壳可自由包裹。屏幕表情不进入打印件。此次 ImageGen 使用图片参考，未使用独立蒙版通道。
3. **先检查原稿。** 检查尺寸、位置、头身分离和可见的屏面斜率。保留原图和失败信息，偏差明显时回到重绘。
4. **生成与制壳。** 使用本地腾讯 Hunyuan3D-2mv，或导入相同输入生成的 GLB。脚本负责对位、内腔、分片、通道、磁位、运动避让、壁厚抽检与切片。
5. **安装与收藏。** 每套绑定四片壳与四根定位销。识别磁铁位于壳内，首次安装后需要真实传感器读数和确认。现阶段只完成合成数据回归，角色卡保留语气与表情设定。

生成图片与三维模型、人工选稿和实物确认都有明确边界。预检及几何加工由程序执行，运行时不需要 Agent。详见[完整核对记录](jobs/rain-09/READ-ME.md)。

## 开发与复核

以下命令从 Windows PowerShell 执行。使用 Python 3.11 和 Node.js 20 或更高版本。只看成品可跳过本节。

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

```powershell
& $py tools/package_sample.py
& $py qa.py
& $py drawing/07/test_entry.py
npm test
npm run test:archive
& $py drawing/07/plate_check.py
```

- 双击 `启动愿望工坊.cmd` 或执行 `& $py workshop.py`。制壳及试切需要在 `config/local.json` 指定 Blender 与 Bambu Studio。已有外部 GLB 时可以跳过本机混元推理。
- 执行 `& $py tools/package_sample.py --build`，将按 235 项输入清单重建评审包，在临时目录解压并校验页面、视频摘要、试制包和 3MF。输出位于 `release/`。
- 如已配置 Blender 5.3，可在项目根目录复核 18 个内核对象、四片壳、定位销、磁铁和七个动画位置。`tools/check_scene.py` 对归档案例只读。

```powershell
$blender = (Get-Content ./config/local.json -Raw -Encoding utf8 | ConvertFrom-Json).blender
& $blender -b --factory-startup --disable-autoexec ./jobs/rain-09/review/assembly.blend --python-exit-code 1 -P ./tools/check_scene.py
```

## 数据与许可

- [开发进度](docs/PROGRESS.md)记录选稿原因、验收边界、历史工作台与可下载数据。`jobs/rain-09` 是当前完整案例，其他任务及 `runs` 只保留精选输入与证据。额外运行数据可在[发布页](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/tag/s17-rain-17)下载。
- 提供 S17 的几何导出和[来源摘要](assets/core.json)。原始整机设计文件、实际用户档案、设备读数、程序安装包、缓存和模型权重未提交。持有原始设计文件时可设置 `DESKBOT_CORE_BLEND`，让测试同时验证原始文件。
- 项目使用仓库原有的 [MIT 许可](LICENSE)。第三方材料保留各自声明，见 [Three.js](web/vendor/THREE-LICENSE.txt)、腾讯混元 [LICENSE](models/Hunyuan3D-2mv/LICENSE) 与 [NOTICE](models/Hunyuan3D-2mv/NOTICE)。
