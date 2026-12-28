# 18 · The second curl / 耳下的第二绺卷毛

[English overview](../../README.md) · [中文首页](../../README.zh-CN.md) · [Trial kit](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-ember-18/Ember-S17-A1-mini.zip) · [Earlier work](../17/README.md) · [**打开单文件试衣间**](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-ember-18/Ember-S17.html)

烤霞的第一只可颂有三瓣，关掉颜色也该摸到两道分界。耳朵底下有两绺短毛，转到侧面才看得清。这一轮用同一套画稿看三个阶段，画稿、从混元网页版导出的模型、按 S17 做过装配的单色网格。

| 右前意向 | 导入贴图 | 原始几何 | 装配几何 |
| :---: | :---: | :---: | :---: |
| ![意向](inputs/web18-ember/intent.png) | ![原色](media/albedo-intent45.png) | ![原模](media/raw-intent45.png) | ![白模](media/clay-intent45.png) |

## 网页模型改善了哪里

四张单图与上轮的本地对照稿逐张同源。[交接包](inputs/web18-ember/handoff.json)按角色自身的左右标记。正面、角色右侧（脸朝图右）、背面、角色左侧（脸朝图左）。45° 的意向图单独保存。网页任务由操作者提交，下载文件就是这次测量的起点。

| 轮廓交并比 | 四面平均 | 右前意向 |
| --- | ---: | ---: |
| 上轮本地 2mv | 93.93% | 83.82% |
| 本轮网页原模 | 95.42% | 83.78% |
| 选中外壳 | 94.32% | 83.94% |

四面平均有提升，斜侧原模低了 0.04 个百分点。实际差别更容易从耳下的卷毛和牛角浅纹看出来。这个分数只衡量轮廓覆盖，不能判断局部雕刻或实际装配。

- **导入**　原文件有 1,996,744 个三角面。沿贴图接缝合并 25,842 个完全同坐标的顶点，去掉 6 个退化面。剩余三角面的坐标与绕序逐面一致。[核对记录](evidence/model.json)
## 一次试装改变了选择

**第一次选择。** 固定内腔、开口、磁铁和销，围绕领口、额发、耳根、分缝比较了 48 组方案。初选的 `butter` 轮廓更贴原稿。独立复核把问题推进了一步。外壳靠磁铁合住、落到桌面之后，头部还有多少活动余量？

**第二次选择。** 从 STL 重读两组候选，计入闭合、横移、上下沉降和桌面的限制。第一组垂直净距下界只有 **0.8281 mm**，低于这次设定的 1 mm。重新调整肩颈和下缘后，`biscuit` 达到 **1.2492 mm**。这轮选用后者。这里的上抬量按 0.38 mm 计算。另将衣身沿转轴上抬到 1 mm 时，距离头部内核只剩 0.6292 mm。衣身还有滑动空间，搬动时托住内核。两组的对照记录里，`passed` 是原有检查，`seat_passed` 是单独增加的落座检查。[48 组试验](evidence/selection.json) · [两组落座复核](evidence/seating.json)

| 耳下卷毛 | 单色看合缝 | 怀里的三瓣酥 |
| :---: | :---: | :---: |
| ![局部一](media/detail.png) | ![局部二](media/grain.png) | ![局部三](media/bake.png) |

- **装配**　18 个内核部件的 465,461 个顶点通过比对。壁厚采样最小值 1.4785 mm。名义位置的上下壳垂直间距 2.4787 mm。头部估算增加 39.51 g。另对静止姿态计算刚体偏差。各片按设定闭合后，整组平移最多 0.12 mm，绕指定中心偏转最多 0.1°，壳体和安装件到同侧内核的保守余量最小为 0.0501 mm。这个数值没有扣除打印误差。[坐标与动画](evidence/alignment.json) · [活动范围](evidence/assembly/report.json) · [屏幕和通道](evidence/assembly/sight.json) · [负载](evidence/assembly/load.json)
- **试切**　可编辑的三盘单色工程都经 Bambu Studio 重开验证。后脑和衣身试切时有进程退出，保持输入和设置不变，分别在第三次和第二次运行通过。[试切](evidence/assembly/slice.json) · [重试记录](evidence/assembly/native-retry.json)
- **复跑**　从带贴图的下载文件开始一次，再在干净目录里从[无贴图 GLB](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-ember-18/Ember-S17-geometry.glb)开始一次。两次共用同一组画稿和识别位。每件 STL 的 SHA-256 均一致。两次试切估算相差 0.01 g、3 秒。[复现记录](evidence/replay.json) · [场景公开副本](evidence/public-scene.json)

用同一版本的 Blender 直接比对 S17 定型源文件与本轮公开装配第 1 帧。18 个部件共 930,213 个三角面，逐面顶点对应一致，最高顶点偏差 0.000004 mm。显示玻璃沿用渲染时的法线翻转。对比基于同一坐标系的数字模型，打印公差要用实物检验。[源文件比对](source-check.json)

## 单色和四色怎样选

| 单色试装 | Bambu Studio 四色排盘 |
| :---: | :---: |
| ![装在内核上的单色壳](media/matte.png) | ![四色 3MF 内嵌的顶视预览](media/plate.png) |

单色三盘估算 84.48 g、6 小时 13 分。手工上色可以参照亮屏渲染。多色试验先分三盘，合计约 354.90 g、37 小时 4 分。改为四色一盘后，估算降至 251.98 g、25 小时 54 分，605 次换色。用同样的四片壳和四枚销，试片另计。[四色记录](evidence/inks.json)

交互预览的「四色」直接读回 3MF 的面片编号。重排后先用三角面的三个顶点与绕序做匹配，再逐面核对 310,854 个颜色。解码参照 Bambu Studio 的[工程读取代码](https://github.com/bambulab/BambuStudio/blob/master/src/libslic3r/Format/bbs_3mf.cpp)和[三角面标记代码](https://github.com/bambulab/BambuStudio/blob/master/src/libslic3r/TriangleSelector.cpp)。最终色差、支撑面和细纹需要用实际耗材打样。

## 先打一对试条

按试片原排盘，短条模拟头套，长条模拟衣身。同长的两条配对。从缺口起依次是 Ø4 × 2 mm 磁铁、Ø2.6 销和 Ø3.0 销。长条多一个 Ø3 × 1 mm 识别磁铁浅孔。试条用的是正式壳体的闭合磁铁和定位销孔刀具。[试片记录](evidence/calibration.json)

| 头套与衣身 | 磁铁和定位销 |
| :---: | :---: |
| ![拆开](media/split.png) | ![配对](media/map.svg) |

正式壳体需要 Ø4 × 2 mm 闭合磁铁 16 枚，按编号配成 8 对，异极相向。两枚 Ø3 × 1 mm 识别磁铁装在衣身前片内侧。头套与衣身各用一粗一细两枚长 4.80 mm 的销。干配后只在后片固定，留约 2.3 mm 伸出。前片销孔保持干净，壳片分开等胶固化。

| 衣身后片对准 USB | 衣身装反 180° |
| :---: | :---: |
| ![正确方向](media/port.png) | ![前片遮挡插头](media/reverse.png) |

**后片 U 形缺口朝接口。** 底座接近对称，装反也可能合住，示例直插头会撞上前片。断电后取下原外置滑块（如有），保留内核磁铁。先合衣身，再合头套。检查线缆和转动间隙后，实测双麦、扬声器、触屏滑动、USB、卡槽和电机负载。

## 她还记得你的那句话

19 项模拟检查覆盖了戴错头套、设备移动、陌生读数和重启。换上另一件衣身，先读到匹配的磁场，再确认头套。确认前保持当前身份。换回烤霞，读取同一条留言。离线网页在当前会话里演练，桌面版把登记保存在设备对应的本地档案。首次装上时需要为每件衣身采三段独立复装的读数。磁场过于接近的套装要重新调整磁铁位置并复测。[模拟记录](evidence/recognition-simulation.json) · [角色设定](evidence/set.json)

## 重看或复核

从仓库下载后，在本地浏览器打开 `drawing/18/index.html`。对照台在 `drawing/18/compare.html`，包含烤霞、眠梭和搭便车。后两套仅到四图预检。搭便车的叶毯加宽后，衣身固定区的最小投影余量由 −4.13 mm 变为 +2.34 mm，仍需核对纵深。

~~~powershell
$py = './.venv/Scripts/python.exe'
& $py drawing/18/verify_kit.py ./Ember-S17-A1-mini.zip --geometry
node drawing/18/test_user.cjs
node drawing/18/test_view.cjs
~~~

`verify_kit.py` 默认只用 Python 标准库。加 `--geometry` 后用 NumPy 与 SciPy 比对单色三盘、四色合盘、八件 STL 和交互预览的逐面分色。页面检查另需 Playwright 与 Chrome。打包工具 `release_files.py` 读取已经校验的烤霞 ZIP 与无贴图 GLB，输出独立试衣间和校验清单。

[制作新角色](../../docs/QUICKSTART.zh-CN.md) · [Raw mesh checks](evidence/raw/projection-audit.json) · [Fitted surface checks](evidence/assembly/projection-audit.json)
