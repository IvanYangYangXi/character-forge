# 计划格式与工具用法

宿主 Python 3.10+ 用 NumPy 和 Pillow。Blender 5.1 后台脚本只需内置 bpy 与 NumPy。优先已有安装，可在项目虚拟环境运行 `python -m pip install numpy Pillow`。Blender 不在 PATH 时设置 BLENDER 或给 forge.py 传 --blender 可执行文件路径。所有脚本按 UTF-8 读写。图片用 JPEG 或 PNG，按 EXIF 旋转后的尺寸。测量和建模的输出目录必须分别是新路径，失败重试也保留上次日志。

建模计划与阶段验收计划分开保存。正式复核参见 [阶段账本](anatomy.md#时间联合检查和回退) 和 [结构采样与硬上限](structure.md)。旧计划的可选字段需要按项目补齐后再初始化新账本。皮肤分析另需 OpenCV，部分拟合和测量另需 SciPy。

## 由 Agent 书写 plan.json

assets/example.json 是 1080×1920 带底座全身图的标注示例，约定正视、近似正交。下方仅为字段示范，必须逐图重测。先从 source.json 的 rows 查看 [行号,左界,右界]。对透明图优先用 alpha，纯背景图用每行边缘颜色粗估。边界包含道具时逐区剔除。背景复杂时用可信轮廓遮罩辅助标注。极端透视先校准投影，不要把画面宽度直接当人体宽度。

```json
{
  "size":[800,1000], "axis":400, "floor":930, "m_per_pixel":0.00035,
  "inferred":["仅有正面，颅后和发束深度据侧面体积推断"],
  "angles":[0,45,-45,90,-90,180], "samples":6,
  "zones":{"bridge":[350,420,450,520]},
  "materials":{
    "skin":{"swatch":[454,492,490,523],"skin":true,"roughness":0.48,"micro":0.00007},
    "dark":{"rgb":[42,26,18],"roughness":0.55}
  },
  "parts":[{"name":"Head","group":"Anatomy","mat":"skin",
    "rows":[[160,380,420,0,25],[300,200,600,0,215],[530,220,580,8,210],[700,339,461,84,75]],
    "sides":96,"smooth":0.03,"relief":[[400,505,27,60,43]]}],
  "lines":[{"name":"Brow","group":"Face","mat":"dark","points":[[444,365,208],[508,351,199],[546,366,171]],"radius":4,"taper":true}],
  "hair":[{"name":"Fringe","mat":"dark","points":[[455,206,170],[402,297,231],[303,401,216]],"width":28,"count":100,"radius":1.1}]
}
```

- 所有位置均为原图像素，左上原点。三维点 [x,y,d] 的 d 正向朝向相机，后方可负。世界坐标等于 [x−axis,−d,floor−y] 乘 m_per_pixel。以真实身高或注明的假设尺度除以角色像素高度。圆形转台围绕 axis。三角度以上可用 --turn 36 代替 angles 生成均匀转台 PNG 序列。高分辨率先使用小样图与成比例标注。
- parts 为分件截面。rows 按严格递增 y 写 [y,左x,右x,深度中心,深度半径]。宽度、半径必须为正。弯折位置多加控制段。水平或回折物体分件或改用沿空间路径扫掠。smooth 为二阶差分正则强度。sides 为环向采样数。pleats 可传 [褶数,相对幅度]。relief 各项为 [中心x,中心y,水平标准差,垂直标准差,朝前增量]，分布在前表面独立形态键。不要用它挤出眼球、鼻孔、口腔或手指。
- lines 是有半径的细线或滚边，hair 是引导线生成的锥形子束，width 为散布尺度，count 是根数。引导点不要重复或急转。生成曲线的隐藏副本用于检查路径，改 points 后重新生成，未建立实时驱动。白模渲染自动隐藏 Hair、Costume、Accessories 组。解剖和眼部用 Anatomy、Face。各分件的曲面 UV 是初始展开，最终需要检查拉伸、重排及消除跨物件的贴图重叠。
- 材质 swatch 取皮肤或布料内无遮挡的小矩形 [左,上,右开,下开]，与 rgb 的 0–255 三通道任选一种。优先 swatch。用对数亮度慢变拟合估算局部代表色。micro 控制程序凹凸距离，单位米。法线细节与粗糙度是估计。zones 使用相同矩形格式，只有左右各含一个目标暗槽的区域才解释 trough_gap_px 和 dark_centers。亮带计数不是解剖宽度。
- 多视图已标定时可选 landmarks。每个键写成 {"prior":[x,y,d],"views":[[相机矩阵,[u,v],权重],...]}。矩阵为 2×4 仿射投影，从原图三维像素坐标映射到对应视图。lines 和 hair 的 points 可填键名。measure.json 输出各视图残差。一个视图无法恢复深度。透视相机请另做光线拟合。
- 输出 source.json、plan.json、resolved.json、measure.json、review.csv、character.blend、view_角度.png、clay.png、audit.json 及两份日志。silhouette 比较有重合的行，两侧分别计算候选减参考。另查缺失行和不应计入的发饰、地台、阴影。

## 精修和工程检查

在已有工程中测定局部坐标、目标偏移、作用半径和保护区后，给 refine.py 传 JSON。anchors 每行 [局部x,y,z,偏移x,y,z,支撑半径]，单位是物体局部 Blender 单位。不要直接填图片像素。先对齐世界尺度，再用对象逆变换换算。mask 可指定顶点组。示例只解释格式。

```json
{"object":"Head","name":"Candidate 01","max_delta":0.0003,"anchors":[[0,-0.1,1.5,0,-0.00025,0,0.021]]}
```

```
blender -b --factory-startup --disable-autoexec base.blend --python-exit-code 1 -P S/scripts/refine.py -- local.json new.blend
blender -b --factory-startup --disable-autoexec new.blend --python-exit-code 1 -P S/scripts/audit.py -- audit-new.json
```

局部紧支撑核将多点位移拟合为连续场，按三角面方向和边长检查自适应缩步。脚本只支持独立本地网格和相对形态键，输出独立键、副本与同名 JSON。形变检查范围是控制网格。需要另查自交、接触、绑定与渲染。audit 的摘要只比较基础网格与 UV，不覆盖所有外链与贴图内容。

## 多视图皮肤

`python S/scripts/skin.py samples.npz skin.npz` 适合已完成相机和表面对应的项目。K 帧、N 个相同的顶点或 UV 采样点。写入 rgb [K,N,3] 的 0–255 sRGB、weights [K,N] 的可见性和视角权重、normals [K,N,3] 的相机空间单位法线、positions [K,N,3] 的相机空间相对位置（以头部半径归一化）、neutral [N] 的健康无妆皮肤置信度。遮挡填有限值并将权重置零。按相机投影并做深度测试，参考 V26/project26。输出线性 linear_base、confidence、views。无观测处禁用默认颜色，按置信度在表面补齐并烘焙至 UV，再独立加妆容。单图仅估色，不承诺恢复真实无光照扫描。

## 头部局部验收

可辨识人脸的新拟合计划使用 protocol_version=3，填写 review_hair 和 head_limits。旧计划按原协议复现，不得把旧检查结果写成新版验收。参见 [分区证据与回退](head-groom.md#分区证据与回退)。


## 复杂盘发扩展
协议 3 的新盘发计划设置 review_hair=true 和 review_updo=true。head_limits 和 head_review.regions 增加 profile_fold、profile_crossing、profile_base，按 profile 视角的 dark_tangent 角度评估，保留覆盖率、P90 和退步预算。evidence 增加 updo_top（合体俯视）、guide_paths、guide_profile、guide_oblique（侧后引导）、updo_oblique（同机位加密），各文件独立。checks 增加 guide_order、side_return、crossing_depth、frontal_variation。四项分别人工核实先后顺序、折返、内外交叉和额前束形变化。散列仅排除文件复用，无法自动判定结构。既有计划保留原协议。

协议 3 可显式选择 updo_mode=pixels，默认 guides。像素拟合必须设置 review_updo、review_hair 和非空 updo_patches。继续提交六向、lock_id、updo_top、updo_oblique 及原先的人体和发流检查。将 guide_profile、guide_oblique、guide_paths 替换成 pixel_reference（未标注原图）、pixel_regions（固定分区）、id_oblique（对应侧后分色图）、actual_paths（实际三维曲线抽样）和 fit_log（迭代记录）。各证据独立。checks 用 pixel_alignment 代替 guide_order，人工核实配准、弱纹理处理、方向与可见性，其他项照旧。工具只能检查文件存在性、散列独立性和已有指标，不能判别真实盘法。

协议 3 的复杂盘发若有多个相互遮挡的可见段，在 review_updo=true 的计划增加 updo_patches。每段声明 layer、min_coverage、min_visible、max_median 和 drift，比例为 0 到 1，角度为度。至少两个区。在 head_review.locks 同名记录 layer、coverage、visible、median 和固定掩膜 mask_sha256。coverage 是可比较暗纹像素比例，visible 是区域内预定层在最终曲线分色图可见的面积比例。提交独立 evidence.lock_id，其 SHA256 填入 head_review.lock_id_sha256。换掩膜后重新建立基线。旧版未设置此扩展时只运行原检查。

updo_patches 的任一局部项可附加 exposure，包含 roi、area、width。用 head_regions.exposure(固定布尔区域, 皮肤布尔图) 返回区域散列、区域内皮肤像素数、同一行中最多的皮肤像素数。计划的 area 和 width 为上限，报告中对应项填实测。区域、分辨率、肤色筛选和遮挡物需固定。上限根据参考中的自然分缝单独设定。
