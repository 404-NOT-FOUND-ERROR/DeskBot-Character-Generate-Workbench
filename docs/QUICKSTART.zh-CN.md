# 为 DeskBot S17 制作一套角色外壳

[项目首页](../README.zh-CN.md) · [English](QUICKSTART.md) · **简体中文**

## 先看样件

[**打开单文件试衣间**](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-ember-18/Ember-S17.html)，下载后用桌面浏览器打开。转动头部，查看四色分界和后部插头。在「再次相遇」给烤霞留句话，换上另一套再换回来。网页使用模拟读数，留言在当前浏览器会话中保留。

打印时解压[**A1 mini 试制包**](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-ember-18/Ember-S17-A1-mini.zip)，打开 `index.html`，先用 `trial/00-calibration.3mf` 试配。单色用 `plates/` 三盘，配有自动换色设备也可选 `optional/` 的四色合盘。保持原方向，按 100% 比例在 Bambu Studio 切片。先试装销和磁铁，底座 USB 和开关对准后片 U 形缺口，再合上抱可颂的前片。装反也可能合住。

[往期八款与九套试制包](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/tag/s17-wishlab-1) · [本轮下载校验](S17-Ember-SHA256SUMS.txt)

## 配置工作台

使用 Windows、Python 3.11 和 Node.js 20 或更高版本。画稿检查直接使用 `assets/` 中的定型几何。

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

在 `config/local.json` 填好 `blender` 和 `bambu` 路径。本轮使用 Blender 5.3.0 和 Bambu Studio 02.08.02.61。用 `& $py workshop.py` 启动桌面程序，或按下方命令执行。用户选择和导入图片、提交网页任务、带回 GLB，程序负责其余检查、制壳与试切。

## 复现烤霞，无需再次生成

把试制 ZIP 和[无贴图 GLB](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-ember-18/Ember-S17-geometry.glb)放在仓库根目录。第一条命令核对单色、四色、STL 和预览逐面分色。第二条沿用已通过的画稿和两枚识别磁铁的位置，从头制作八件标准零件并与试制版逐件核对。每次复跑选用新编号。

~~~powershell
& $py drawing/18/verify_kit.py ./Ember-S17-A1-mini.zip --geometry
& $py drawing/18/replay.py ./Ember-S17-geometry.glb --code ember-trial
~~~

标准输出含打印形体、定位与装配。烤霞的四色分色和故事页面是这次单独制作的内容。[查看两次复跑](../drawing/18/evidence/replay.json)

## 从新的愿望开始

```powershell
& $py produce.py new bakery-01 --title '烤霞' --wish '想把最胖的那一瓣留给你。' --rounded --folds
```

1. 把 `jobs/bakery-01/intent/45/brief.txt` 与同目录的 `S17-window-45.png` 交给图像模型。将生成的 PNG 保存为 `jobs/bakery-01/oblique.png`，执行 `& $py produce.py oblique bakery-01`。
2. 通过后按 `views-brief.txt` 的提示，附上合格意向和[四面底图](../drawing/17/guide/S17-four.png)。四格按阅读顺序放正面、角色右侧、背面、角色左侧。保存为 `jobs/bakery-01/sheet.png`，执行 `& $py produce.py check bakery-01`。
3. 通过桌面程序打开 `jobs/bakery-01/precheck/ready/` 下本轮通过的目录，把四张 PNG 分别交给[混元 3D 网页版](https://3d.hunyuan.tencent.com/studio/creation/model/high)。左右以角色自身为准，`02-right.png` 是它的右侧，`04-left.png` 是它的左侧。单独保留 45° 意向作对照。将网页导出的自包含 GLB 保存到仓库根目录，命名为 `bakery.glb`。先运行 model，查看 `jobs/bakery-01/precheck/projection-review.html`，通过后再执行 build。

```powershell
& $py flow17.py model bakery-01 --import-glb ./bakery.glb
& $py flow17.py build bakery-01
```

默认流程会等待导入 GLB。复现上轮[本地对照](本机引擎.md)需要另配推理环境、新开编号，在 model 步骤显式加 `--local`。

在 `jobs/bakery-01/result.json` 中查看交付包名称。解压后先试印 `trial/00-calibration.3mf`，再在 Blender 里播放 `assembly.blend` 的第 1 至 230 帧核对装拆路径。

画稿或模型被退回时，执行 `& $py produce.py revise bakery-01 --as-code bakery-02`。新任务保留已通过的意向和需要修改的位置。`--rounded` 适用于圆润坐姿，`--folds` 适用于胸前三瓣抱物，常规角色可以省略这两个选项。

## 登记整套角色

由设备提供记录，传感器、静止姿态、电机状态和环境保持一致。CSV 表头为 `device,sensor,ms,x,y,z,idle`。建议每次以 10 至 20 Hz 采集 60 行，毫秒数递增，三轴为带符号的原始整数，静止时 `idle=1`。同一套数据使用相同的设备和传感器编号。工作台提供 CSV 读取和本地登记，实时采集、传感器标定、音色和表情播放需要设备端配合。

新设备先录一份裸机基准。独立拆装三次，每次存一份读数。选择对应套装的 `set.json`。目视确认头套与衣身相符后再用 `--confirm-pair`。另录一段复装样本验证识别。

~~~powershell
$profileFile = './drawing/18/evidence/set.json'
& $py wardrobe.py zero ./bare.csv
& $py wardrobe.py register ./first.csv ./second.csv ./third.csv --profile $profileFile --confirm-pair
& $py wardrobe.py read ./return.csv
& $py wardrobe.py read ./return.csv --confirm-pair
& $py wardrobe.py note ./return.csv --confirm-pair --text '最厚的那一瓣，留给我们。'
~~~

两枚内嵌磁铁用来识别衣身，确认头套后加载整套。留言可以改写，跟着同一台设备。遇到读数不稳定或与另一套过于接近，先检查磁铁与采样环境再登记。

### 已有 S17 记录

如果使用的底座固件支持导出带时间戳的 `Handle: cmd=06` 回调，桌面收藏可以直接读取短 **.log**。兼容 BMM150 和 QMC6309 三轴读数。单轴数据和登记时段重叠的样本会提示重新采集。每行依次放带时区的时间戳、制表符和回调。下面是模拟的一行。

~~~text
2026-01-01T00:00:00.000Z	Handle: cmd=06, 02 00 54 FF F2 00 15
~~~

每份日志只记录一次装配，至少 36 个连续样本。回调里缺少设备编号和电机状态，需要选定本地设备编号并确认整段静止。命令行在使用日志的命令后加 `--device desk-01 --confirm-still`。收藏档案只保留登记所需特征，不复制整段日志。

## 复核

```powershell
npm test
& $py tests/turn17.py
& $py tests/turn18.py
& $py tests/captures18.py
& $py drawing/18/test_round.py
& $py qa.py
```

如需复核上一轮全部试制包，把下面的变量改成[往期工作台](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-wishlab-1/DeskBot-S17-Workbench.zip)的解压目录。最后一项会用包中的 GLB 重新制壳，调用本机切片程序。

```powershell
$env:DESKBOT_REVIEW_ROOT = 'D:/DeskBot-S17-Workbench'
& $py tests/turn17-packages.py
& $py tests/turn17-full.py
```

[检查标准](../drawing/17/README.md) · [下载校验](S17-WishLab-SHA256SUMS.txt) · [公开副本记录](../drawing/17/publication.json)
