# S17 · 设计与试制记录

[项目首页](../README.zh-CN.md) · [制作新角色](QUICKSTART.zh-CN.md) · [八款评审](../drawing/17/README.md) · [新版发布](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/tag/s17-ember-18)

## 18 · 耳下的第二绺毛

从同一套四图追踪两次生成。混元网页模型的四面平均轮廓重合度为 95.42%，装到 S17 后为 94.32%。额发和两绺卷毛依然能分辨，45° 纵深和围领起伏还留有差距。[五个角度与原始记录](../drawing/18/README.md)

独立复核发现两件事。衣身反过来也可能吸合，后片缺口必须朝向底座 USB。外壳落座后的第一组垂直净距下界为 0.8281 mm。重新调整肩颈和衣身下缘，第二组在相同 0.38 mm 上抬测试中达到 1.2492 mm。新版保留正反插头对照、四片拆装和四色逐面预览。[试装](../drawing/18/evidence/seating.json) · [复跑](../drawing/18/evidence/replay.json) · [下载校验](S17-Ember-SHA256SUMS.txt)

## 从听雨到烤霞

听雨把夏天的第一滴雨接在帽檐上。我们为它画了十八稿，也发现正面画得像，侧面和装进去的效果仍会差得很远。烤霞抱着一只三瓣可颂，让我们有机会追踪每一道分界在什么时候消失。

| 阶段 | 做出的改变 | 对照 |
| --- | --- | --- |
| 角色设计 | 从故事里选一个动作，让单色轮廓也能表达它 | [造型研究](character-study/README.md) · [旧样件分片实验](character-study/fit-test/README.md) |
| 正侧意向 | 用实际内核投影核对屏幕和头身比例 | [额前研究](../drawing/09/README.md) · [正侧校准](../drawing/11/README.md) |
| 斜侧意向 | 用 45° 观察前后厚度。屏幕、边框及麦位合在同一块暗窗中 | [投影](../drawing/15/README.md) · [打印细节](../drawing/16/README.md) |
| 四面与原模 | 留出 45° 作对照，回到最早产生误差的环节重画或改工艺 | [31 份四视原稿与 13 组原模记录](../drawing/17/index.html#archive) |
| 数字试制 | 八款样件、九套工程。三瓣酥提供原接缝和角纹版，衣身与识别磁位相同 | [装配图](../drawing/17/media/ember-crest/explode.png) · [发布校验](S17-WishLab-SHA256SUMS.txt) |

本轮采用 A1 mini、0.4 mm 喷嘴、0.12 mm 层高、3 道墙和 12% 填充。三瓣酥角纹版头部增加约 39.4 g，三盘耗材合计约 85.29 g。重量与时间为试切估算。

## 归档 · 听雨第十七稿

[第十七稿评审说明](../jobs/rain-09/READ-ME.md) · [当时的发布文件](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/tag/s17-rain-17) · [听雨校验表](SHA256SUMS.txt)

下文记录听雨的输入、工艺和测量数据。

| 阶段 | 已经保存的工作 | 怎样检查 |
| --- | --- | --- |
| 产品与内核 | 角色愿望、整套换装、旧壳复用、S17 固定几何 | [最初讨论](history/DeskBot-角色外壳工作流讨论稿.md) · [开发计划](history/DeskBot-角色外壳开发计划-v0.1.md) · [体验走查](history/S17-伙伴体验走查.md) |
| 头部与底座 | 已选内核的 20° 屏面、双麦、转动分界、底座磁位和零部件导出 | [头部核验](history/柔弧边框双麦核验.json) · [底座核验](history/弧面侧锁底座核验.json) · [原始投影](../drawing/07/plates/original.png) |
| 早期角色 | 曦绒与听雨，单图和多图的差异，整套磁场回认 | [曦绒角色卡](../jobs/independent/role.json) · [早期工作台](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-rain-17/S17-WishLab-offline.zip) · [旧版输入与源码](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-rain-17/S17-WishLab-intent-source.zip) |
| 二维方法 | 从自由意向到以现有几何限制重绘。已归档不同阶段的底图、提示词与预检 | 本地打开 `jobs/rain-02` 到 `jobs/rain-06` 各自的 `index.html` |
| 四面重绘 | 18 稿输入、参考来源、原始提示词、纸面检查、失败记录 | [四面方法](../drawing/07/README.md) · [各稿目录](../jobs/rain-09/drawings) · [第十七稿原图](../jobs/rain-09/sheet.png) |
| 原模和试穿 | 11 稿留下混元四面结果，9 稿进入制壳试验。第 8、11、17 稿另有单图对照 | [14 个输入原模](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-rain-17/S17-Shape-Trials.zip) · [第十一稿评审](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-rain-17/S17-Rain-Four-Views.zip) |
| 听雨交付 | 第 17 稿，任务 `rain-09`，工程选项 `plain`，四片壳、四根定位销、三盘项目和一盘配合片 | [第十七稿整包](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-rain-17/S17-Rain-17-Full.zip) · [试制包](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-rain-17/rain-09-A1mini.zip) · [运行数据](https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-rain-17/S17-Rain-17-Run.zip) |
| 设备识别 | 16 个合壳磁位、2 个内嵌识别磁位。合成读数验证安装、切换、穿回旧壳和运动过滤 | [磁位图](../jobs/rain-09/review/map.svg) · [整套档案](../jobs/rain-09/set.json) · [回认模拟](../jobs/rain-09/review/recall-simulated.json) |

## 听雨为什么选第十七稿

第 11 和 12 稿的屏幕下沿有缺口。第 17 稿把开窗下沿连起来，顶饰的两眼与雨滴也能分辨。第 18 稿在几何加工后出现断开的实体，保留[失败记录](../drawing/07/v18/feedback.json)。序号从 `rain-07`、`rain-08` 到 `rain-09` 对应第 8、11、17 稿的正式任务，和 `drawing/07/v1` 至 `v18` 的画稿编号分开。

| 数字检查 | 第 17 稿结果 | 证据 |
| --- | --- | --- |
| 原机几何 | 18 个对象、465,461 个顶点，最大坐标变化 0 mm | [Blender 重新打开核对](../jobs/rain-09/review/scene_check.json) |
| 画稿到原模 | 四面平均轮廓交并比，单图 88.6%，四图 93.3% | [原模投影](../jobs/rain-09/review/comparison.json) |
| 画稿到装配 | 四面平均 92.5%，最弱为朝左侧约 87.1%。装配与四图原模为 94.6% | [形体改动](../jobs/rain-09/review/change.json) · [表面距离](../jobs/rain-09/review/surface-distance.json) |
| 玻璃与双麦 | 原模代用屏面约 20.15°，沿前后偏约 8.25 mm，开窗前局部退回 6.30 mm。原机保持 20° | [屏面拟合](../jobs/rain-09/review/optical-fit.json) · [功能通道](../jobs/rain-09/review/sight.json) |
| 净距与厚度 | 头身竖向净距约 1.65 mm，抽样最薄处约 1.44 mm。抽样不能排除更薄的局部 | [装配报告](../jobs/rain-09/review/report.json) · [薄壁检查](../jobs/rain-09/review/stress.json) |
| 切片核对 | 8 个部件、326,238 个三角形。3MF 与 STL 逐面比对通过 | [逐面核对](../jobs/rain-09/review/plate-check.json) · [独立复切](../jobs/rain-09/review/reslice.json) |
| 试切估算 | A1 mini，0.4 mm 喷嘴、通用 PLA、0.20 mm 层高、3 道墙、8% 填充。三盘共约 141.21 g、5 小时 15 分 26 秒，另计配合片 | [切片结果](../jobs/rain-09/review/slice.json) · [头部质量估算](../jobs/rain-09/review/load.json) |

轮廓交并比只比较同视角下外轮廓重合程度。表面起伏、音质、可安装性和实物质量要分别验证。配色预览中的表情来自屏幕，打印项目为单色。

## 如何读仓库与发布包

- `assets/` 和 `guides/` 保存内核几何、内部元件及通用装配参考。公开版未附原始整机 CAD。`drawing/source-hashes.cjs` 在没有 CAD 的设备上核对导出与源记录，提供 `DESKBOT_CORE_BLEND` 后还会核对原文件的 SHA-256。
- `drawing/07/` 保存四面起稿逻辑、参考、原画和试验记录。`produce.py` 与 `workshop.py` 负责任务，`studio/`、`pipeline_v*.py`、`tools/` 和 `audit/` 处理加工与核验。`tests/rain-09/` 为 Blender 对照数据。
- `jobs/rain-09/` 是可离线打开的当前样例。其余 `jobs/`、`runs/` 为历史输入和回归样本。`release/` 仅跟踪早期模板和必要图片。旧版 `web/` 的完整数据在早期工作台下载包内。
- `S17-Shape-Trials.zip` 收录 11 个四图和 3 个单图原模、对应输入记录及第 8 稿旧试制包。`S17-Rain-17-Run.zip` 补足最终任务的对位、投影、加工和切片数据。两包用于研究。若要展开，请另建同一标签的干净副本，按包中说明放置。无需把它们叠加到个人工作目录。
- [发布摘要](SHA256SUMS.txt)用于逐包检查。`jobs/rain-09/SHA256SUMS.txt` 对应评审包的 235 个输入，重建时先逐文件验证。Blender 公开副本只重置文件浏览器本机目录，旧渲染证据保留当时摘要，[发布核对表](../jobs/rain-09/review/publication.json)连接两份记录。
- 本地的 `config/local.json`、`local/`、推理权重、程序、缓存、调试日志和 G-code 不参与发布。新任务按默认忽略规则保存到本地。发布新角色前应明确选择文件并检查是否含设备或个人信息。

## 听雨的实物验证清单

1. 按使用的喷嘴和耗材复核配置，先打配合片，记录定位销和磁铁的实际配合，再决定是否调整局部公差。
2. 核对四片装拆、屏幕可视范围、双麦、扬声器、按键和插拔路径，检查转动时的间隙、线束、温升及新增约 78.9 g 头部质量对电机的影响。
3. 在实机上记录空机基线和多次复装的静止段。对相近磁场保留确认步骤，检验误识别与重复性。完成这些验证后再接入角色表现和持续记忆。
