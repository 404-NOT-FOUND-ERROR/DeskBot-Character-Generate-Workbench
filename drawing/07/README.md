# S17 · 四面重绘与试制

[听雨完整评审](../../jobs/rain-09/index.html) · [第十七稿](../../jobs/rain-09/workbench.html#v17) · [改动分布](../../jobs/rain-09/changes.html) · [试制说明](../../jobs/rain-09/READ-ME.md)

## 日常使用

从项目根目录运行 [启动愿望工坊.cmd](../../启动愿望工坊.cmd)。新建整套角色，填名称、愿望和经历。选「S17 四面起稿」检查底图和保留区域。输入文件与生成结果都保存在各自的 jobs 子目录。旧版案例和用户档案继续保留。

1. 先以角色意向和内核投影生成意向图。允许刘海或帽檐适度前探，保留屏幕的实际斜率、位置和声学开口。此时无需先建角色几何。
2. 以意向图、S17.png、S17-keep.png 为参考请求四面重绘。透明蒙版只能在支持独立蒙版且输入尺寸匹配时使用。当前的标准参考图片接口不会自动按 Alpha 锁定区域。保留未经后修的原始四格 PNG。
3. 导入四视图并预检。显示的偏差来自原稿，原图未拉正或填缝。若预检失败，复制修图建议，附当前四面图和内核原投影重绘。避免通过擦除或位移伪造检查结果。
4. 预检通过后，调用本地腾讯 Hunyuan3D-2mv，或用同一套图生成的外部 GLB。自动完成原模校准、成壳、开口、分片、装配验证和试切。若生成模型需要改变大的形体或分件失败，在原任务复制修图建议，再用「复制愿望」另开一套。原任务的画稿、检查记录和问题都可追溯。
5. 试制前用配合片核对实际公差。磁场在实机上标定，逐套确认，避免把几何候选磁铁位直接写入识别库。

角色想法、图片生成和最后的造型选择仍需设计判断。程序负责量化检查、指出回改方向和加工。程序不会自动提交生图网站、给打印机发指令或登记实机读数。

## 保留区与检查

定型源为 DeskBot-定型头部与弧面侧锁底座.blend。投影路径、资源指纹和比例见 [record.json](plates/record.json)。全图 1824 × 1824，每格 912 × 912，比例为 6 像素/毫米。玻璃投影直径基准 55.152 毫米，后仰 20°。原前框轮廓来自 [rim.json](../06/rim.json)。

| 单格 | 保留区域 | 其余处理 |
| --- | --- | --- |
| 左上正面 | 屏幕、窄框与双麦，头身缝 | 帽子、脸颊与衣身都可外扩 |
| 右上朝右 | 头身缝 | 侧边可以重画，斜率和前后位置作诊断 |
| 左下背面 | 头身缝 | 声孔、按键和接口交给后续布尔加工 |
| 右下朝左 | 头身缝 | 与另一侧独立重绘，不用镜像替代 |

透明蒙版 Alpha 0 为重绘，255 为保留。每格头身缝在纵坐标 [589, 594)，正面共 92,757 个保留像素，其余各 4,560 个。原屏外沿与转缝仅在底图中固定，缩放后的画稿按等效 152 毫米画幅测量。没有白缝、白缝过宽或明显偏位、屏幕无法定位或尺寸偏差过大都会停止进入混元。预检仅针对画稿，不能保证三维一定装得上。

- [inspect.js](inspect.js) 是工作台与生产预检共用的图像测量模块，白缝宽度上限 2.1 毫米，中心偏差上限 1.5 毫米，屏心偏差上限 1.2 毫米，玻璃直径偏差上限 1.5 毫米。以上为本项目预检设置。
- [paper07.py](../../paper07.py) 按工作流区分背面图案与物理声道。原始深色图案检测保存在 rear_processing。旧规则曾把第十七稿的 6 个暗点当作孔，原记录留在 v17/check/legacy-measure.json。制壳后的真实通道和间隙仍按完整标准验证。
- [revision07.py](../../revision07.py) 将断件、壁厚、屏面和轮廓结果转成下一稿建议。检查记录写入 precheck/geometry-review.json，建议合并到 precheck/revision-brief.txt。投影无法单独证明某一具体装饰导致断件，因此建议只指向有证据的分件和需要留意的造型。
- [changes.py](changes.py) 计算三组轮廓差与同视线首交点进退。[surface.py](surface.py) 单独计算可比壳面到对位原模最近三角面的单向距离。两种测量按同一视角排除露出的内核。
- [crest_finish.py](../../crest_finish.py) 根据原图色块与实际 STL 表面给成对圆形顶饰配色。未检测到特征时回退通用配色。此步骤只供 Blender 预览，制造包内的 STL 与 3MF 为单色。

## 命令行

以下在原项目根目录的 PowerShell 执行，复用现有 Python 虚拟环境、Node.js 依赖、Blender 和 Bambu Studio。config/local.json 记录本机路径。无需把模型权重复制到案例目录。

```powershell
$py = './.venv/Scripts/python.exe'
$env:PYTHONUTF8 = '1'
$env:TEMP = (Resolve-Path -LiteralPath './.cache/tmp').Path
$env:TMP = $env:TEMP
$code = 'wish-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
& $py produce.py new $code --title '小荷' --wish '今晚想做一盏会唱歌的荷灯'
```

画稿由图片模型生成后，把 PNG 放入对应项目的 concept.png 和 sheet.png。先检查，再进入三维。每套使用独立编号，已发布结果保留不覆盖。

```powershell
& $py produce.py check $code
if ($LASTEXITCODE -eq 0) { & $py produce.py build $code --mode plain }
```

如选择已有外部 GLB，在 build 时加 --import-glb 和对应文件路径。本次听雨走的是本地混元四图生成以及独立的单图对照。对应生成参数和文件指纹位于评审包 review/four-raw.inference.json 和 review/one-raw.inference.json。

## 回归与重放

本次 18 稿保留在 v1 至 v18。每稿的 sheet.png、reference.json、prompt.txt 对应原图、输入来源和生图请求。筛选后共 11 稿有混元投影数据，其中 9 稿进入制壳试验。v17/test-fit 与最终 rain-09 的所有 STL 摘要相同。冻结的工程约束和原内核保持不变。

```powershell
node drawing/07/projection.cjs
& $py drawing/07/section.py
node drawing/07/pose.cjs
& $py revision07.py
node drawing/build.cjs rain-09
node drawing/test.cjs rain-09
& $py drawing/07/test_entry.py
node drawing/07/test_review.cjs rain-09
```

前面三条仅重建底图和辅助参考。section.py 读取既有通用装配外形，用于对照，不会先建角色。重新预检单稿可运行 `& $py drawing/07/make.py measure v17`。新稿使用独立的 v 编号和文件夹，依次运行 make.py probe、test_fit.py、changes.py --trial。可在试验不合格时检查对应目录的 feedback.json。通过后用 make.py build 加稿号、--job 新任务编号和 --mode plain 进入正式试制。使用新的任务编号不会改写已完成的案例。

本次案例的重放依赖现有工程文件，以下为本地复核及发布顺序。raw 渲染只取对位后的混元三角形。视频续渲时 Blender 文件摘要、尺寸、帧率与采样设置必须一致。发布脚本只核对并打包本次所选稿件。

```powershell
& $py render_raw.py runs/rain-09-fit
& $py drawing/07/reslice_kit.py rain-09
& $py drawing/07/changes.py rain-09
& ./drawing/07/render-motion.ps1
& $py drawing/07/deliver.py --final
& $py drawing/07/check_bundle.py
```

[plate_check.py](plate_check.py) 检查试制包内的 3MF 与 STL，每个三角形的有序顶点都须对应。独立复切直接读取交付的 3MF，保留切片器命令差异与外墙几何差异的分别统计。离线页使用内存 DOM 回归控件、深链接与改动图计数。交付前完整解码视频，抽检 8 帧，并回读压缩包所有文件及摘要。上述验证不代替实体试装。
