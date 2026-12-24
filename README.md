# Character Forge · 单图角色制作 Skill

从一张角色原画开始，让 Codex 在 Blender 中推进可编辑角色的制作、测量和返修。整理自「王室信使」V7–V40。默认目标是**静态展示角色**。

> **游戏角色流程尚未完全跑通。** 已验证单图驱动的分件初模、毛发曲线、程序材质、多角度静帧、工程重开与局部修形。生产级拓扑、骨架、蒙皮、表情、LOD、毛发转换、引擎导入和实际运行性能仍需逐项验证。当前没有一键可交付 UE 或 Unity 游戏角色的承诺。

## 使用

在已安装该 Skill 的 Codex 新对话中，附上一张角色原画，发送

```text
$character-forge 用这张原画制作可编辑的 3D 角色，自动推进到完整展示版。
```

只有头像时默认做头颈肩。全身图默认做全身和头部特写。想限定用途或风格可以再加一句。Agent 负责观察原画、标注、测量、写入三维控制参数，运行脚本并看渲染返修。用户无需先准备转台、多视图或填写表格。

**谁负责哪一步**　原画的语义识别、身份判断、遮挡推断和专项雕刻由具备视觉和本地执行能力的 Agent 完成。随附程序提供可重复的计算和初模搭建。原画视角以外的结构需要推断。命令行只传图片会完成测量，仍需 Agent 生成该图的重建计划。首轮截面初模仅用于检查比例，单图全自动达到王室信使 V40 的写实程度尚未验证。

## 安装

先准备 Blender 5.1 与 Python 3.10+。若命令行找不到 Blender，请将 BLENDER 环境变量设为可执行文件路径。使用有访问权的账户克隆仓库。

```sh
git clone https://github.com/IvanYangYangXi/character-forge.git
cd character-forge
python -m pip install -r requirements.txt
python install.py
```

安装器仅复制 [skills/character-forge](skills/character-forge) 到当前用户的 Codex 技能目录，已有同名目录时停止。也可手动复制整个子文件夹。重新打开 Codex 或新建对话后使用。技能运行时不依赖此仓库的位置，不需要外部生成服务。项目使用的 Blender 资产和第三方插件如有需要另行准备。

## 制作流程

| 阶段 | 动作 | 判断依据 |
| --- | --- | --- |
| 识别与校准 | 锁定角色特征、画幅、姿态、尺度，剔除阴影与底座 | 分开记录可见与推断 |
| 结构重建 | 分件截面、三维控制线、低密度控制面、五官与关节布线 | 正脸定身份，侧面定深度，斜面和扫光查曲率 |
| 毛发 | 主发量、关键束、碎发分别拟合 | 检查扭转、负空间、遮挡和穿插 |
| [服装](skills/character-forge/references/garment-fit.md) | 高写实布料优先物理解算，非写实服装优先直接建模，混合风格按部件选择 | 多角度检查轮廓、层叠、接缝和穿插 |
| 材质 | 分离底色、妆容、粗糙度、微法线和灯光 | 白模与同机位单变量对照 |
| 返修与交付 | 小范围形态键、渲染、测量、保留回退点 | 在新角度验证，重开交付工程 |

## 人体和物理检查

从已认可的基模开始，先记录骨点、支撑、接触、可调整区域和留出视角。用 [约束拟合工具](skills/character-forge/scripts/constrained_fit.py) 尝试绕关节旋转或自由发束静力下垂。保存工程后按 [结构独立复测](skills/character-forge/references/structure.md) 重开并测量。手形保持、前臂扭转和腕心连接分开判断，另查衣层穿插、裙脚接地与垂发折返。

完整重建把 `structure` 加入阶段计划。超限保留旧基线，显式复核失败也会阻止晋级。局部试验可单独执行，无需为一次试验重跑完整重建。旧计划不会自动增加结构采样。工具依赖有效的选点、参照和工程单位，不能自动证明人体或布料正确。核心依赖见 requirements.txt，完整测试与专项分析建议 Python 3.11+，另安装 scipy、opencv-python。

## 脚本与资料

- [Skill 入口](skills/character-forge/SKILL.md) · [制作手册](skills/character-forge/references/workflow.md) · [参数与命令](skills/character-forge/references/plan.md)
- [可执行或可导入的 Python 模块](skills/character-forge/scripts) 涵盖入口、像素测量、拟合与发束、Blender 建模、多视图去光照、可逆修形和工程检查。另有独立的仓库安装器。
- [历史算法索引](skills/character-forge/references/history.md) 对应 34 份历史脚本源代码，按版本保存在 references/courier。它们带有旧物体名、路径、拓扑和数据依赖，保留为 .py.txt 查阅。通用入口不执行其中任何文件。
- [全身示例参数](skills/character-forge/assets/example.json) 记录一张 1080×1920 全身图的初模控制点。新角色重测，不要复用该角色的身份数据。[检查表](skills/character-forge/assets/review.csv) 会自动复制到项目。
- 仓库只收录工具、手册、示例配置和部分数值测试数据。没有上传角色原画、完整 Blender 资产、MetaHuman 模板、视频、权重或访问凭据。不能仅凭本仓库还原原项目的全部历史工程。

## 本地复验

```sh
python -m unittest discover -s tests
python skills/character-forge/scripts/forge.py drawing.png measure01
python skills/character-forge/scripts/forge.py drawing.png V001 --plan plan.json
```

后两行使用自备的原画和按该图标注的计划。每轮使用新输出目录。结果包括 character.blend、可独立检查的发型与服装、白模、各角度 PNG、标注、误差和资产检查报告。需要整圈静帧序列可加 --turn 36。

测试覆盖几何约束、结构失效与回退、原始数值复算、源码完整性、三维点估计、曲线与发束、皮肤拟合和输入检查。Blender 烟雾测试另在本地使用一张王室信使全身参考帧，生成 5 个角度和正面白模，重新打开 69 个对象、21 个网格的初模并在副本试验局部形态键。这些检查不评价最终艺术质量。


## 游戏低模插片头发

已有高模时可直接调用 `$character-forge 只重建插片头发，保留正面刘海和分缝，按我的三角面预算分层，检查双侧穿插和外层透光，交付同机位转台与逐片清单。` 参看 [三层制作与校验](skills/character-forge/references/hair-cards.md)。王室信使已完成静态转换与导出回读。动态、LOD 和引擎性能仍需验证。

## 可选 GNM 辅助校对

[适配说明](skills/character-forge/references/gnm.md) 包含 GLR v4 本地人脸定位、裁切稳定性、睑缘及唇部接触差值和高转低分部预算。新增两个独立工具，运行 python tests/test_gnm.py 验证。GLR 需另备官方模型与 LiteRT。未集成完整 GMR、Fitter 或 Body 驱动。游戏流程仍在验证中。

## 头部测量与回退

可辨识人脸的新计划使用 protocol_version=3。分区检查下颌内部转折和前后发流，保留俯视、白模、反侧和遮挡层证据，区域缺失或退步超限会阻止候选晋级。详见 [头部与毛发测量](skills/character-forge/references/head-groom.md#分区证据与回退)。方向比较需要 NumPy，自动提取内部转折和相机兼容性检查另需 SciPy。保留旧协议用于历史结果复现。
