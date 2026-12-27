# 眠梭与烤霞 · 额发和打印细节

[打开同角度比较](index.html) · [初醒](art/sprig.png) · [搭便车](art/dew.png) · [出炉](art/ember.png)

切换「初醒对比」「蜗牛对比」「小牛对比」，可以并排查看上一版、细节首稿和修订稿。放大位置在切换时保持不变。

## 可以做多细

本轮以 A1 mini、标配 0.4 毫米喷嘴和 Bambu PLA Matte 为设计基准。尚未确认实机当前喷嘴、线材与多色附件。A1 mini 标配 0.4 毫米，另有 0.2 毫米喷嘴可选。拓竹的哑光 PLA 技术表列出这两种口径。[A1 mini 中文说明](https://cdn1.bambulab.com/documentation/quick-start-f507128172bdf/Quick%20start%20guide%20-%20A1%20mini-%E4%B8%AD%E6%96%87.pdf#page=14) · [PLA Matte 技术表](https://store.bblcdn.eu/s8/default/82bab351a9494e318ab485f7c31a01b3/Bambu_PLA_Matte_Technical_Data_Sheet.pdf#page=1)

| 喷嘴和层高（毫米） | 预设外墙线宽（毫米） | 这批角色的建议用途 |
|---|---|---|
| 0.4 / 0.12 | 0.42 | 优先试整体、发束、围兜、翅片 |
| 0.4 / 0.08 | 0.42 | 放缓头顶、牛角和弧面上的阶梯变化 |
| 0.2 / 0.08 | 0.22 | 对比蜗牛壳与星星闭眼的窄槽 |
| 0.2 / 0.06 | 0.22 | 只在细节确有收益时试小件 |

数值来自本机安装的 Bambu Studio 高质量预设，已展开继承关系并核对机型。[读取结果](profiles.json) · [0.12 毫米高质量预设](https://raw.githubusercontent.com/bambulab/BambuStudio/master/resources/profiles/BBL/process/0.12mm%20High%20Quality%20%40BBL%20A1M.json) · [0.08 毫米高质量预设](https://raw.githubusercontent.com/bambulab/BambuStudio/master/resources/profiles/BBL/process/0.08mm%20High%20Quality%20%40BBL%20A1M.json) · [0.2 喷嘴的 0.06 毫米预设](https://raw.githubusercontent.com/bambulab/BambuStudio/master/resources/profiles/BBL/process/0.06mm%20High%20Quality%20%40BBL%20A1M%200.2%20nozzle.json)

换小层高主要改善沿成型高度变化的台阶。0.4 喷嘴的两档外墙线宽都为 0.42 毫米。细窄的平面纹样应先在切片预览里检查线条是否连续。试样可比较 1.0、1.2、1.4 毫米的凸纹宽度，以及 0.48、0.60、0.72 毫米的正向起伏。正向指与打印机 Z 轴平行。宽度与起伏为本项目拟定的起点，实际表现取决于模型曲率、摆放、切片和支撑，不能据此承诺最小打印特征。

拓竹展示了不同层高下微缩模型的应用。[官方微缩指南](https://blog.bambulab.com/best-3d-printer-for-miniatures/) 用户发布的哑光 PLA 成品能看到盔甲叠层与凹槽，放大后仍能看出局部层纹。未经后处理的 A1 mini 案例也能帮助判断哪类悬空细节需要修整。[0.2 毫米喷嘴与哑光 PLA 实拍](https://forum.bambulab.com/t/resin2fdm-a1-mini-0-2-nozzle-looking-for-feedback-quality-settings/257353/23) · [A1 mini 实物讨论，第 7 楼](https://forum.bambulab.com/t/a1m-best-printer-for-2mm-nozzle/261993)

## 三款的手感和取舍

- **初醒**把整片叶帽收成奶白卷，和羽角之间留出头顶。星星移至睡袋里。把眼线做成凹槽，在手里转动时仍能看见明暗。
- **搭便车**把蜗牛托在鬓发里。壳与蜗牛身体可同用杏黄，通过螺旋起伏区分。若触角在侧向容易折，改成连着头部的两颗圆芽。检查翅膀末端的支撑面和转动范围。
- **出炉**保留一撮上翘毛，牛角和可颂用同方向的弧槽呼应。围兜边缘和口袋用同色浮雕，减少额外色块。审查时留意底部落地高度与可颂下缘。

## 自动核对

两轮共六张单图，全都只用[同一张底图](../15/S17-window-45.png)和文字。三张修订原稿均通过既有空窗检查，再按原有程序统一空窗材质。深色空窗沿真实前框最外缘闭合，包含整块玻璃和双麦位置。未向图像模型发送实物渲染、蒙版或第二张参考图。

程序在原机接缝投影附近提取暗色连通区域，比较最长区域的水平跨度与参考带宽。阈值为 72、96、120，评审页展示 96 档。在三档中的最小跨度不足 95% 或暗部覆盖过多时建议复看。不会用算法直接抹除跨缝的手或道具。读数仅为二维提示，物理间隙、遮挡深度和声路仍需独立验证。[完整记录](audit.json)

仓库内可运行 `python drawing/16/profiles.py` 重读本机预设，运行 `python drawing/16/review.py` 重查归档图并生成页面，再运行 `node drawing/16/test.cjs` 核对页面。离线包只供查看。未生成四视图或角色三维模型，未发送至混元，未切片、试印或更改打印机设置。
