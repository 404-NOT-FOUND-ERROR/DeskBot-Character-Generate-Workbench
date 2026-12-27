# 为 DeskBot S17 制作一套角色外壳

[项目首页](../README.zh-CN.md) · [English](QUICKSTART.md) · **简体中文**

## 先看样件

克隆仓库后打开根目录的 `index.html`，即可浏览对照图。要离线查看八款造型和九个工程包，完整解压[离线工作台](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-wishlab-1/DeskBot-S17-Workbench.zip)，双击其中的 `index.html`。

| 入口 | 可以看到什么 |
| --- | --- |
| 画稿 | 斜侧意向、四视原图及实际交给混元的四张图 |
| 回投 | 原模和装配实形在五个视角的轮廓 |
| 装配 | 拆装顺序、接口、分缝和内嵌磁铁 |
| 试制文件 | 可编辑的拓竹工程、八个 STL、Blender 场景和角色档案 |
| 实验记录 | 原始提示、被退回的画稿和重绘原因 |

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

在 `config/local.json` 填好 `blender` 和 `bambu` 的程序路径。外部生成的 GLB 可直接导入。本机推理需另配[独立混元环境](本机引擎.md)、[推理代码](https://github.com/Tencent-Hunyuan/Hunyuan3D-2)和 [2mv 权重](https://huggingface.co/tencent/Hunyuan3D-2mv)。

用 `& $py workshop.py` 启动桌面程序，或按下方示例逐步执行。用户负责选择和导入图片，程序负责检查、生成反馈、加工外壳和试切片。

## 跟着烤霞走一遍

```powershell
& $py produce.py new bakery-01 --title '烤霞' --wish '想把最胖的那一瓣留给你。' --rounded --folds
```

1. 把 `jobs/bakery-01/intent/45/brief.txt` 与同目录的 `S17-window-45.png` 交给图像模型。将生成的 PNG 保存为 `jobs/bakery-01/oblique.png`，执行 `& $py produce.py oblique bakery-01`。
2. 通过后按 `views-brief.txt` 的提示，附上合格意向和[四面底图](../drawing/17/guide/S17-four.png)。四格按阅读顺序放正面、角色右侧、背面、角色左侧。保存为 `jobs/bakery-01/sheet.png`，执行 `& $py produce.py check bakery-01`。
3. 用通过检查的四张视图生成模型。外部生成时把 GLB 放在仓库根目录并命名为 `bakery.glb`。本机混元推理时省略 `--import-glb ./bakery.glb`。模型回投通过后执行制壳命令。

```powershell
& $py flow17.py model bakery-01 --import-glb ./bakery.glb
& $py flow17.py build bakery-01
```

在 `jobs/bakery-01/result.json` 中查看交付包名称。解压后先试印 `trial/00-calibration.3mf`，再在 Blender 里播放 `assembly.blend` 的第 1 至 230 帧核对装拆路径。

画稿或模型被退回时，执行 `& $py produce.py revise bakery-01 --as-code bakery-02`。新任务保留已通过的意向和需要修改的位置。`--rounded` 适用于圆润坐姿，`--folds` 适用于胸前三瓣抱物，常规角色可以省略这两个选项。

## 复核

```powershell
npm test
& $py tests/turn17.py
& $py qa.py
```

如需复核全部试制包，把下面的变量改成离线工作台的解压目录。最后一项会用包中的 GLB 重新制壳，调用本机切片程序。

```powershell
$env:DESKBOT_REVIEW_ROOT = 'D:/DeskBot-S17-Workbench'
& $py tests/turn17-packages.py
& $py tests/turn17-full.py
```

[检查标准](../drawing/17/README.md) · [下载校验](S17-WishLab-SHA256SUMS.txt) · [公开副本记录](../drawing/17/publication.json)
