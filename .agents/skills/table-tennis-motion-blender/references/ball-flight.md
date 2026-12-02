# 球路与相位校准

## 先用实拍约束可见球路

顺序从实拍确定。先确认离拍后先升还是先降，找到本方落台的 V 形拖影与网带附近球位，再检查动作在这几个事件处的姿态。单机位用球台端线、边线和网柱校准投影；绕台宽度方向的球深度、画外落点、旋量、摩擦和真实时间通常需要估计。改接发或回球时，按该任务的来球与回球规则设定目标。

通过碰撞求解器生成球路。对照球下沉和回弹，先校准本方落点和过网净空，再拟合画外对方落点。若已有拍面法线和拍头位置无法同时满足可见约束，可以在来源允许的误差内调整触球的深度、拍面或速度。在回放里检查拍心、柄与手腕关系，也检查触球面是否符合用户指定的技术。发现约束冲突时写明冲突来源，避免替换成与原片无关的漂亮弧线。

## 坐标与检验

本包回放与 HTML 使用米和秒。原点在台心对应的地面，`x` 正向指向发球方，`y` 为台宽方向，`z` 向上。原 C# 验证器的核心用 Y-up 和相反的纵向，转换为 `(-y, z, -x)`，转换时应同时处理位置、速度和拍面基向量。其他引擎以自己的入口定义为准，附着点、单位和旋转方向也一起验证。

`collision-replay.json` 收录碰撞时刻、参数、`bounces`、`net`、`apex`、每个球样本 `[t, x, y, z]` 和可选 `contact`。HTML 的 `data-motion` 包含 `times`、同长的 `points` 和 `flight` 元数据。各帧允许保留 `paddle`、`grip`、`basis` 等。基向量依次为拍柄方向、拍宽方向、投球侧已定义的拍面法线，需跟随同一右手坐标系。

- 本包发球检查按触球、本方一跳、过网、对方首次落台排列。这里的「二跳」指这次发球的第二个台面碰撞。Greg 回放还记录了对方半台的第二次落台，约在仿真钟 1.903 s。火柴人预览停在约 1.785 s，展示到对方首次落台后的弹起，第三次碰撞在回放的 `events` 中查看。
- 本方案台面高 0.76 m，样例球半径 0.02 m。台面碰撞时球心在台面之上一个半径。球底过网净空取球心高度减去台高、网高和球半径。场景更换规格时使用回放里的 `parameters`。
- 芯片或按钮跳到事件时显示对应的球心。记录反弹前后的竖直速度、过网 `x=0`、拍面到球心的间距及触球后的分离。审核工具能查输出是否忠实使用碰撞回放。再次求解接触或验证画面真实性是另一步。
- 换机位、改拍壳形状或改火柴人渲染取景时，可以重用姿态和球路。变了触球窗内的拍姿、速度或入射球时，重新求解。时序重排在触球窗内保留原拍速和时间，场景有提前触拍或第二次碰拍风险时要再用碰撞器跑一遍。

## Greg Letts 复跑

案例位置 `assets/cases/greg-letts/`。

| 文件 | 用途 |
| --- | --- |
| `landmarks.json` | 十个侧面实拍姿势和早期三维拟合 |
| `observations.json` | 实拍触球后的下沉、己方一跳和过网证据及遮挡说明 |
| `pose-before-retime.json` | 校准后的骨架与拍，尚未按球事件重排身体 |
| `anchors.json` | 展示秒数 `time` 与源姿态秒数 `sourceTime` 的成对锚点，另有原速区间 `keepTime` 和预览跳转阶段 `stages` |
| `collision-replay.json` | 身体重排后重新跑原生碰撞得到的回放 |
| `stick-serve.html` | 已验证的全身火柴人，包含一跳、收拍、过网、二跳的定格入口 |

在技能目录执行：

```bash
python3 scripts/sync_event_clock.py \
  assets/cases/greg-letts/pose-before-retime.json \
  assets/cases/greg-letts/collision-replay.json \
  assets/cases/greg-letts/anchors.json /private/tmp/greg-retimed-pose.json

python3 scripts/audit_serve.py \
  assets/cases/greg-letts/stick-serve.html \
  assets/cases/greg-letts/collision-replay.json

python3 scripts/audit_serve.py \
  /private/tmp/greg-retimed-pose.json \
  assets/cases/greg-letts/collision-replay.json

python3 scripts/sync_event_clock.py \
  assets/cases/greg-letts/pose-before-retime.json \
  assets/cases/greg-letts/collision-replay.json \
  assets/cases/greg-letts/anchors.json /private/tmp/greg-regenerated.html \
  --template assets/cases/greg-letts/stick-serve.html

python3 scripts/audit_serve.py /private/tmp/greg-regenerated.html \
  assets/cases/greg-letts/collision-replay.json
```

同步脚本调整身体帧的取样时间，球位读取提供的回放。默认输出运动 JSON。加 `--template` 则替换案例火柴人模板的 `data-motion`，输出可用于对话内可视化的 HTML 片段。手掌缺失时按腕与离手球位补绘简化轮廓。若输入已提供前臂、手掌和球拍的完整几何，优先保留现有姿态。审计命令核对球位、事件和接触几何。身体是否和关键姿势吻合还要单独比较该帧的头、肩、肘、腕、髋、脚和拍的位置。

本包附带回放和校验脚本，重新计算碰撞需要准备相应的求解器接口。Greg Letts 示例用 [tabletennis-simulator](https://github.com/willerhehehe/tabletennis-simulator) 的物理实现，回放记录的固定提交为 `780dbdc923265e3009c6e40e809f1cb758a1e3e2`。

这个案例用同一组照片约束了离拍后下沉、本方一跳和贴网过球。实拍收拍时已有一跳，开始还原时球过网。旧轨迹离拍后先往上拱，收拍和过网也晚于身体。已修正版在仿真钟约 0.951 s 触球、1.208 s 本方落台、1.418 s 过网、1.595 s 对方落台。第一落点离网约 69 cm，球底过网约 1.55 cm。触球高度和深度、仿真时间、对方落点和旋量都是模型值。拍和台的恢复系数分别读取样例记录的 0.8 与 0.88，属于该次仿真参数。

若换成用户的新片段，先重做可见事件标注和锚点，再校准碰撞。案例的数值和原速窗口只服务这次回放的复验。
