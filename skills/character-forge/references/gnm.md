# GNM 与已有角色的对接

参考 [Google GNM](https://github.com/google/GNM/tree/69a73d4e70c0daacdb2af9e71cc8e52260868781) 的 [Head](https://github.com/google/GNM/blob/main/gnm/shape/README_HEAD.md)、[Body Preview](https://github.com/google/GNM/blob/main/gnm/shape/README_BODY.md)、[Prediction](https://github.com/google/GNM/blob/main/gnm/prediction/README.md)、[拟合损失](https://github.com/google/GNM/tree/main/gnm/prediction/fitter/losses) 和 [技术报告](https://arxiv.org/abs/2607.23687)。以下为本 Skill 的独立适配，未打包 Google 模型和代码。

## 选择参照物

- 只有图像时，先验证是人脸、姿态可用且没有严重遮挡，再以 GLR 帮助定位。具备官方完整环境时，可按 Prediction 文档执行 GMR 初值、相机与 Fitter。多帧共用身份，分开姿态、表情和相机。仅在真实连续运动时使用时序平滑。先验只约束看不见的深度，风格化脸部保留主设定的差异。
- 有认可的高模时优先用原网格、相机和表情作真值。按分区三维距离、轮廓、法线和接触误差选择减面档。关键点只做独立渲染复核。不要用 GLR 编号索引目标网格。重拓后，重新通过表面对应或重心坐标绑定。
- 身体路径分开骨骼尺度、软组织、姿态、表情。GNM Body Preview 当前为 74,000 三角面，整模导出前先算衣服和毛发余量。Head 与 Body 的身份参数不能直接复制，跨形体应在公共表面重新求解。不同 UDIM 分开处理或重排并重烘焙。不要在已穿衣高模上额外叠一整个人体。

## 轻量本地测量

可选 Python 3.12 环境，测试时 ai-edge-litert 2.5.0、NumPy 2.5.5、Pillow 13。按[官方目录](https://github.com/google/GNM/blob/main/gnm/prediction/models/catalog.py)从 [GLR v4 small](https://huggingface.co/google/glr-v4/tree/main/v4_0/tflite/glr_head_small) 取得同版本 model.tflite 和 metadata.json。仅对可信来源的本地模型运行。脚本不会上传图片。无需上传用户文件或为了普通操作强装整套框架。

```
python S/scripts/gnm_probe.py model.tflite metadata.json front.png reference.json --box 180 300 900 1060
python S/scripts/gnm_probe.py model.tflite metadata.json candidate.png probe.json --box 180 300 900 1060 --baseline reference.json
```

框为原图人脸像素左上、右下。换角色需重新定位，比较同机位使用相同框。脚本只对 v4 方形、uint8 输入的 GLR 适配。按元数据扩框，另做 ±4% 裁切，取三次位置中位数。结合预测方差与裁切波动给出相对权重。该权重为本工具启发式估计，无统计校准。先检查点分布，人工或由深度遮罩剔除刘海、口内、不可见侧及误检点。无脸也可能产生数值。只比较相同模型和同画幅结果。模型投影时将可见性、相机可信度与输出 weight 相乘，作为 geometry.triangulate 每个视图的第三项。单视图深度保持先验。不要把 crop_rms_px 当成准确度，比较值小于重复定位波动时，以模型截面和图像边缘复核。

## 接触差值检查

`python S/scripts/contact_guard.py pairs.json report.json`。JSON 的每个键为一个语义组，例如上睑与眼球、下睑与眼球、上唇与下唇。每组提供 base_a、base_b、new_a、new_b、normal 五个等长 N×3 数组，前四组分别是两版中同一对应位置的两个面上点，统一世界毫米。法向由 B 指向 A。另给 tolerance_mm，按项目标尺和允许变化指定。用各自对应的点对，不对整张脸盲搜最近点。睑缘法向取眼球向外。唇线取局部张口方向。分别在静止、闭眼、微笑和张口姿态与对应高模比较，保留自然的原始缝隙。脚本报告沿法向间隙变化及横向滑动，不能替代穿插检测或驱动表情。

## 预算决策

固定采样点和灯光。对每个部件至少两个档位，先排除接触退步、剪影破坏、变形翻面、材质错位，再比较每增加 1,000 三角面带来的可见误差下降。分别记录控制顶点、导出顶点、三角面、材质槽、骨骼和透明覆盖。UV 与法线拆点会增加 GPU 顶点。保留姿态和角度作为验证集。毛发、衣料和配件独立处理。GNM 本身不生成这些资产，也不能替代低模法线烘焙、蒙皮和引擎验收。
