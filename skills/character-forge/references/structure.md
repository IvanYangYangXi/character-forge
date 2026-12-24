# 结构独立复测

适用于重开后的几何回归检查。局部返修可单独运行，完整重建在 [阶段账本](anatomy.md#时间联合检查和回退) 的协议 2 或 3 上增加 `structure` 字段。未配置此字段的历史计划沿用旧规则。检查只覆盖列入计划的对象、姿态和采样范围，不自动识别解剖语义。

## 如何选检查

先决定要保护什么。改手势时，保护掌部，允许手指弯曲就按指节分别取样。对转动的小臂用有对应关系的连续截面。改腕掌连接时联合启用 rigid、limb 和 pivot。仅测手形会放过整只手脱腕。改衣袖时同时查上臂、肘腕及周围的衣身、腰封和头发。按 [服装风格](garment-fit.md) 选择复核依据。高写实布料核对解算结果，直接建模的衣片核对设计轮廓和关键褶线，两者都要合体检查接缝、层次和穿插。重建头发时按 [发束](head-groom.md) 做受力实验与合体复测。对写实新角色，从已验证的绑定基模建立参考。首次建模没有对应拓扑时先做白模检查，未建立对应关系前不能宣称已验证手形。

| kind | 采样方法 | limits 的完整字段 |
|---|---|---|
| rigid | 同一刚性块至少 4 个分散、不共线的对应点。只消除整体旋转和平移 | p95_mm、peak_mm |
| limb | 从近端到远端至少 3 圈，每圈至少 3 个点，数量相同。首点对准同一解剖侧，绕序一致，覆盖前后与左右 | length_change_pct、width_change_pct、center_shift_mm、twist_step_deg |
| pivot | 引用同侧 limb 和 block 两项的检查名，分别指前臂截面与刚性手掌。前臂末圈中心需对准实际关节旋转中心 | separation_mm |
| free_span | 同姿态、同支点、按根到梢排列的至少 3 个点，分别选自由悬段。不要跨支撑或把盘发回折判成错误 | length_change_pct、root_shift_mm、rise_mm、kink_deg |
| hem | 至少 3 个裙脚采样点，覆盖圆周，另设 floor_z_mm。只对预期接地的区段量悬空 | penetration_mm、float_p95_mm |
| contacts | 相互不应相交的网格名称列表 objects。至少两个，穷举所有无序对。独立拆出允许缝合的边界，记录排除理由 | intersecting_pairs 固定为 0 |

limb 比较两端截面中心连线的长度、每圈两个主方向的相对尺度、中心横向及沿轴偏移变化（纵向按新骨长换算）及相邻截面相对转角。转角为度，百分数按 100 倍比例差记录。只适用于一根近似直的骨段。pivot 用手掌刚体变换预测腕心，再测它与候选末圈中心之间的距离。若表面截面不能代表骨骼关节中心，改用绑定辅助点或记录无法验证。另用 `arm_guard.arm_axis` 看肘腕和腕掌两个方向，`section_width` 量手指宽度。free_span 计算弧长变化、起点漂移、沿路径相对之前最低点的最大回升和最大折角。保持采样间距可比。hem 同时报告最大穿地和离地量的第 95 百分位。contacts 使用求值网格三角面 BVH 重叠，不能排除完全包裹、同一网格自交、未检查的发丝半径或运动穿插。

## 改形前的两种试算

从 `scripts/constrained_fit.py` 导入。使用毫米世界坐标，Z 向上。拟合数据与复核点分开保存。

```python
from constrained_fit import pose_block, gravity_guide
M, t, residual = pose_block(source, target, wrist, new_wrist,
                             limit_deg=angle_budget, weights=confidence)
trial = palm_vertices @ M + t
settled, diagnostics = gravity_guide(free_points, bend_length_mm=bend_scale)
```

- `source` 和 `target` 为至少三个分散的三维标志点，置信权重为正。先定前臂和腕心，利用多视图对应点估计目标。旋转保持刚性且腕心精确对齐。把结果转换到绑定空间驱动骨骼，手指甲等附件跟随。不能硬切手腕顶点。总角预算由绑定和当前姿态决定，另查各关节轴限位。超限或残差过大先查相机和目标冲突。
- `free_points` 从最后支撑处起，保留第一段切向。按不可伸长、无预卷曲、均匀线重的弹性杆最小化重力势能与弯曲能。弯曲尺度为弯曲刚度与单位长度重量之比的立方根。数值越大越保持根部方向。无实测物性时试多组尺度与采样密度，按留出视图选择，记录迭代和段长误差。结果是引导线。保留各束原有差异，另查插值、发径与衣面。接触、风、动态和盘发另行处理。

## 独立运行

以下为 `review_plan.json` 的结构部分。示例数值用于演示，按当前项目尺度、基准的重复采样波动与用户上限决定。`ids` 用重开后依赖图求值的顶点编号，不能直接用原始控制网格编号。独立运行时仅需这一段。

```json
{
  "structure": {
    "base_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
    "checks": {
      "palm": {"kind":"rigid","object":"Body","ids":[2,5,12,19,31],"limits":{"p95_mm":1,"peak_mm":2}},
      "forearm": {"kind":"limb","object":"Body","ids":[[1,2,3,4],[11,12,13,14],[21,22,23,24]],"limits":{"length_change_pct":2,"width_change_pct":8,"center_shift_mm":4,"twist_step_deg":20}},
      "wrist": {"kind":"pivot","limb":"forearm","block":"palm","limits":{"separation_mm":2}},
      "cloth": {"kind":"contacts","objects":["Sleeve","Belt","Bodice"],"limits":{"intersecting_pairs":0}},
      "ground": {"kind":"hem","object":"Skirt","ids":[0,7,14,21],"floor_z_mm":0,"limits":{"penetration_mm":1,"float_p95_mm":6}},
      "lock": {"kind":"free_span","object":"Guides","ids":[7,8,9,10],"limits":{"length_change_pct":2,"root_shift_mm":1,"rise_mm":1,"kink_deg":20}}
    }
  }
}
```

保留适用项，冻结检查名、取样和阈值。S 是本技能路径。由助手执行，输出用新路径。

1. 确认 Blender 场景单位、当前视图层、帧、变形器、缓存和视口与渲染细分。选同一姿态比较垂发与衣摆，骨段可整体改姿。采样使用世界毫米、Z 向上。引用的可见对象及隐藏检查对象都必须处于依赖图，必要时在审查副本中恢复内层。实例先实现。曲线只支持 CURVES 的单条开放引导线控制点。网格拓扑摘要能检出索引连接变化，但无法证明对应点有相同语义。
2. 用占位哈希导出基准。将命令输出的 SHA256 写入 `base_sha256` 后冻结计划。基准和候选来自不同文件。不要为通过结果放宽限制。
3. 导出候选，直接复测。退出码 0 表示列入的数值通过，2 表示超限。采样与配置错误会报错，先排除证据问题。

```sh
blender -b --factory-startup --disable-autoexec base.blend --python-exit-code 1 -P S/scripts/structure_extract.py -- review_plan.json base.json
blender -b --factory-startup --disable-autoexec next.blend --python-exit-code 1 -P S/scripts/structure_extract.py -- review_plan.json sample.json
python S/scripts/structure_review.py review_plan.json base.json sample.json next.blend
```

Maya 或其他 DCC 可按相同格式导出。JSON 使用 `unit="mm_Zup"`、`model_sha256`、`selection`、`topology`、`samples`。selection 由 `structure_review.selection(checks)` 计算。topology 按采点对象名给出连接与编号摘要。pivot 由其他两项推导，省略其原始样本。samples 以检查名为键，按 ids 顺序存三维坐标，截面按圈嵌套。contacts 以 `[名称A,名称B,相交计数]` 逐对记录，零命中也要写入。缺对或重复均报错。文件绑定可防误用旧记录，不能鉴别伪造的原始数据。

## 接入晋级与回退

把 `structure` 与 `stage`、`rules`、`camera_set` 并列，初始化新账本。`camera_set` 用相机文件 SHA-256。候选的 `evidence` 增加 `camera`、`structure_base` 和 `structure_sample`，指向各自文件，`model` 指向采样的工程。脚本从原始采样重新计算，不读取候选自报的通过结论。真实拟合视角和留出视角不得重名。正式结构复核至少需要两个不同的实测或留出视角，AI 补图不计作真实观测。缺少时单独复测结构并说明局限。不要伪造留出数据。

单项 `rules` 可加 `"hard": true`，例如用户规定的关键区域最大像素误差。使用实际最大值而非平均值。设计推断项不能作为硬上限。结构超限或硬上限失败会记录失败部位并保留 active。文件缺失、冻结基准改变或模型不匹配将中止该次登记。一般拟合项尚未达标的候选可以作为迭代起点，不能据此宣布达标。若关节、层次或审美仍有问题，在 checks 中将对应项显式设为 JSON 布尔值 false（例如 `"hands": false`），即使数值全部通过也要返修。
