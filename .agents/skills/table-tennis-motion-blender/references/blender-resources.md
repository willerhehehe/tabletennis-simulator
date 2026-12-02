# Blender 工程与来源

## 本包随附工程

| 工程 | 用途和判断范围 |
| --- | --- |
| [myoarm-anatomy-study.blend](../assets/blender/myoarm-anatomy-study.blend) | 原 MyoArm 右臂解剖工程，有 32 个源骨网格和 38 个关节控制。适合检查关节轴、腕屈伸、桡尺骨相对旋转。 |
| [myosuite-pendulum-serve.blend](../assets/blender/myosuite-pendulum-serve.blend) | 之前按 Greg Letts 侧面 10 个姿势拟合的全身工程。适合提取完整的人、拍姿态。工程里的球路是示意，校准后的物理数据在 [Greg 案例](ball-flight.md#greg-letts-复跑)。 |
| [myoarm-grip-serve-study.blend](../assets/blender/myoarm-grip-serve-study.blend) | 全身与手臂特写两场景，含 16 条随姿势变化的肌腱路径。该版腕指和拍柄为几何拟合，用户反馈动作生硬。用它看肌腱、掌骨绑定和视角，真人动作标准用实拍。 |
| [myosuite-hook-serve-v2.blend](../assets/blender/myosuite-hook-serve-v2.blend) | 含「勾手侧上旋」「勾手侧下旋」两个试片场景，适合查看握拍、拍面和对应相位。时序和旋量为模型值。 |
| [myosuite-hook-topspin.blend](../assets/blender/myosuite-hook-topspin.blend) | 勾手上旋试片，供分解用。挥拍方向和旋转应对照对应上旋参考，避免与顺旋转侧下混用。 |

已有渲染提供快速查看。[Greg 全身慢放](../assets/blender/myosuite-pendulum-serve.mp4) · [握拍与前臂特写](../assets/blender/myoarm-grip-serve-detail.png)

这些工程来自原工作区的 `stroke-preview/`，优先按名称查找更新后的用户文件。归档中原始数据、拟合参数和工程版本可以不同，使用时核对文件内的来源字段及保存时间。

## 获取和检查

用户需要后台可重复检查时，使用安装的 Blender 二进制与本包的检查脚本。指定已确认的对象名可以得到实际的世界定位和取向。只查帧范围、时间线和摄像机时省略对象选项。使用连接到用户界面的 Blender MCP 时先读插件状态和当前场景，再决定是否在副本或独立进程中工作。用户要求核对更新时，对照本次实际状态。

```bash
/Applications/Blender.app/Contents/MacOS/Blender --background --disable-autoexec \
  assets/blender/myosuite-pendulum-serve.blend --python-exit-code 2 \
  --python scripts/inspect_blender.py -- --frames 58,59,65,71,75 \
  --objects 'humerus_r,ulna_r,capitate,talus_r,Paddle centre · hand-constrained,Shakehand handle,40 mm ping-pong ball' \
  --output /private/tmp/table-tennis-blender-info.json
```

上例用 macOS 应用的二进制路径。其他系统换成本机的 Blender，输出用一个新文件。若后台进程卡在 GPU 探测，核对执行环境的权限和驱动。在本机测试中，默认沙箱内的 Metal 探测会失败，获准的后台读取已通过。

提取任一动作帧时，先调用该场景的 `frame_set` 并获取更新后的依赖图。读取评价后的 `matrix_world`，不要把对象局部旋转直接当世界拍面。检查握点与拍柄的相对矩阵，区分刚性附件与经过求解的手指碰撞。要接新动作优先保留骨架长度、原有关节轴、限位和层级。只换外观时，让火柴人追随现有骨节点与拍坐标。

### MyoArm 原始坐标

本地解剖工程来自 [MyoSim 固定版本](https://github.com/MyoHub/myo_sim/tree/5cd36ee4d823bced6cbd7c02424458ed0fefb2b2)。原始 MuJoCo 资产在这份导入工程里通过绕 X 轴 90°的父对象转成 Blender Z-up。使用原始 MuJoCo 姿态驱动网格时，还要核对已经应用过的坐标转换。保存的 Blender 第 1 帧可能有非零肘屈，和原生 `qpos0` 不能直接混用。

在旧工程中，源骨网格的直接父节点常是关节旋转后的 restore-source-basis 节点。计算网格在原生骨局部空间的偏移时，检查这个直接父亲的矩阵。把预关节 empty 当作网格绑定基准会重复应用一部分旋转。可用独立的前臂旋转和腕屈伸两组测试帧检查。[MyoArm 原始模型说明](https://github.com/MyoHub/myo_sim/blob/main/myo_sim/models/arm/README.md)

### 肌腱、肌力和接触

MyoArm 提供骨结构、关节自由度和肌腱-肌肉执行器。由姿态计算的肌腱走线路径、长度和矩臂可以做解剖观察。发球肌力、抓握压力、关节力矩和肌肉激活需要另外的动力学模型、外力、约束或实测数据。给不同肌群分颜色，说明颜色表示类别还是一项有单位的量。[MyoSuite 模型目录](https://myosuite.org/models/)

可看原版接球仿真如何保持拍柄接触和生成回球。本地试片没有复跑冠军策略。复用权重时沿用其提交环境及输入归一化，先在隔离环境中验证回球，再判断能否迁移。[ActingAI 提交与权重](https://github.com/TaoshuaiZ/Team_ActingAI_Submit) · [Diff-Muscle 方法](https://github.com/TaoshuaiZ/Diff-Muscle)

## 授权与原参考

随附 Blender 工程保留已有的来源说明和许可证文本。套件收录本地生成的工程、动画和标注数据，真人照片与视频使用原发布链接。勾手的两份工程参照局部技术讨论，观察旋转方向应按各自镜头检查。[随附 MyoSim 许可证](../assets/blender/MyoSim-LICENSE.txt) · [USATT 勾手技术](https://www.usatt.org/news/2021/march/09/coaches-corner---the-hook-serve) · [勾手示范](https://www.youtube.com/watch?v=CKeVFay_4_s)
