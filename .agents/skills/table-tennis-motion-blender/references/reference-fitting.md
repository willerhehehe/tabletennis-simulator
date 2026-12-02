# 实拍对齐

## 先区分同一球、同类动作和模拟回放

- **同一球的实拍**用来跟踪人、拍、球、球台和球网。保存原链接、时间戳或图号，以及像素尺寸、坐标起点和可见性。逐帧检查是否遇到慢动作重复帧、剪辑、缩放或机位切换。慢动作的播放间隔本身不能用作击球真实计时。
- **同类动作教程**用来理解技术和动作顺序。换人、换机位后的另一次发球按阶段参考。用来估相机深度时只给弱约束，无法作为同步双机位动捕。
- **仿真或比赛策略**用来核对碰撞、肌骨控制或回球。核对任务的起始条件。MyoChallenge 乒乓球赛道是接来球，拍从手部附近初始化但没有刚性连接，策略学习握持和回击。它提供接球和接触研究参考，马龙发球仍需要真人发球来源。[MyoChallenge 2025 规则](https://myosuite.readthedocs.io/en/stable/challenge-doc2025.html#table-tennis-rally) · [参赛队回球演示](https://zchjo.github.io/assets/mc25_tt_1.gif)

## 标注与姿势拟合

先标关键阶段，再按差异补帧。发球通常可从持球、离掌、抛球最高点、后引拍、触球、收拍和还原入手。针对具体质疑可以只补肘、前臂、腕、拍柄、拍头轮廓和球心。球的拖影能证实方向或反弹，标注时把轨迹段、清晰球心和估计球心分开。原图网带斜着投影时，比较球和它对应深度处的带顶，像素差不能直接当作世界高度。

画面用像素坐标存证，骨架和球台用米制世界坐标。对单机位用同一相机重投影对照；再用其他视角检查估计的深度是否导致手指、球拍和身体相交。校准拍面时可以沿拍柄至拍头的轴比较方向、轮廓宽度和可见胶面。把中心和长度统一后计算的轮廓误差只检验形状与朝向，拍头位置与运动速度应另外检查。

以正手顺旋转侧下为例，可以用上肢近景检查擦球时使用的胶面以及球离拍后拍边和另一面出现的先后。颜色随视角改变，要回到有符号的拍面法线和球在拍面哪一侧。某次发球的具体翻转幅度、持续多久、何时还原，应由可见帧支撑。避免把看起来相似的随挥硬接到一段不同旋转的触球。

火柴人展示优先保留全身，同时突出持拍手与非持拍手。拍柄、拍头、胶面和拍边应在一个局部坐标系内。保持球和球台的比例真实可辨。逐帧比较时可另给原机位的描点或可切换的近景，用户明确要全身时用全身作主画面。

## 两个可复用的证据集

### Greg Letts 正手侧下旋

`assets/cases/greg-letts/landmarks.json` 是之前 Blender 全身版本的 10 个侧面实拍姿势及其拟合数据。它收录了 MediaPipe 初始关节点、手查的腕与拍头、分阶段的 3D 姿势。正面分解来自另一次拍摄，只用作姿态深度参考。记录的侧面平均误差约为右肘 6.25 px、右腕 3.51 px、拍头中心 2.86 px，这些数值是原工程的二维重投影结果。

`assets/cases/greg-letts/observations.json` 另存球迹证据。第 6 图球离拍后的残影略向下，第 7 图收拍时有本方落台的 V 形拖影，第 8 图开始还原时球擦近网带上方。第 9–10 图的对方台面在画外。对齐这三个事件后再看球和身体，别从原工程的插帧秒数反推真相机的拍摄时刻。[侧面实拍](https://gregsttpages.com/guide-to-table-tennis/beginners-guide-to-table-tennis/basic-concepts-for-table-tennis-beginners/how-to-play-the-basic-strokes-of-table-tennis/how-to-serve-in-table-tennis/forehand-pendulum-backspin-sidespin-serve-side-view/) · [触球图](https://gregsttpages.com/wp-content/uploads/2020/02/fhpend_bs_ss_side_6-JPG.jpg) · [一跳图](https://gregsttpages.com/wp-content/uploads/2020/02/fhpend_bs_ss_side_7-JPG.jpg) · [过网图](https://gregsttpages.com/wp-content/uploads/2020/02/fhpend_bs_ss_side_8-JPG.jpg)

握拍可看 Greg 自己的正面解说。他描述这次发球由拇指和食指控拍，其余三指较松。这个观察用于这次技术的复现，别把它套在所有运动员或所有拍法上。[正面分解](https://gregsttpages.com/guide-to-table-tennis/beginners-guide-to-table-tennis/basic-concepts-for-table-tennis-beginners/how-to-play-the-basic-strokes-of-table-tennis/how-to-serve-in-table-tennis/forehand-pendulum-backspin-sidespin-serve/)

### 马龙半高抛侧下旋

`assets/cases/ma-long/ball-pixels.json` 与 `paddle-pixels.json` 是同一触球近景 18 帧的二维描点。重复画面看作保持帧。球被挡住时留空，拍边在球衣或手指处遮挡的部分有估计；这组数据不提供完整抛球、实际帧间秒数、3D 手腕角度或两跳落点。

可见的顺序是红面触球附近、球离开后仍见红面、随挥经过拍边并露黑面。身体与抛球分别可参考同页的全身慢镜头，但机位不同、同一发球回合没有确认时，只用于动作阶段和观察线索。[乒乓网原集](https://www.sohu.com/a/128477692_161690) · [触球近景](https://img.mp.sohu.com/upload/20170310/59472b5f01734d83a51dca8d7746bea8.gif) · [抛球片段](https://img.mp.sohu.com/upload/20170310/f6ebb6e888b84cd48df62dff42660ec5.gif)
