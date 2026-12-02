#!/usr/bin/env python3
"""按显式事件映射重排身体帧。球位来自已有回放，保留触球窗口内的原始姿态。"""

import argparse
from bisect import bisect_right
import json
import math
from pathlib import Path
import re


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def increasing(times, label):
    if not times or not all(math.isfinite(t) for t in times) or any(a >= b for a, b in zip(times, times[1:])):
        raise ValueError(f"{label}必须是严格递增的有限时间")


def lerp(a, b, fraction):
    return [x + (y - x) * fraction for x, y in zip(a, b)]


def norm(v):
    length = math.hypot(*v)
    if length < 1e-10:
        raise ValueError("拍面基向量长度过小")
    return [x / length for x in v]


def blend_basis(a, b, fraction):
    shaft = norm(lerp(a[0], b[0], fraction))
    width = lerp(a[1], b[1], fraction)
    projection = sum(x*y for x, y in zip(shaft, width))
    width = norm([x - projection*y for x, y in zip(width, shaft)])
    normal = [shaft[1]*width[2] - shaft[2]*width[1],
              shaft[2]*width[0] - shaft[0]*width[2],
              shaft[0]*width[1] - shaft[1]*width[0]]
    return [shaft, width, normal]


def blend_pose(a, b, fraction):
    if a.keys() != b.keys():
        raise ValueError("相邻姿态的字段不同")
    pose = {}
    for key in a:
        if key == "basis":
            pose[key] = blend_basis(a[key], b[key], fraction)
        elif isinstance(a[key], list) and isinstance(b[key], list) and len(a[key]) == len(b[key]) == 3:
            pose[key] = lerp(a[key], b[key], fraction)
        else:
            pose[key] = (a if fraction < .5 else b)[key]
    return pose


def sample(time, times, frames, blend):
    i = bisect_right(times, time)
    if i == 0:
        return frames[0]
    if i == len(times) or time == times[i-1]:
        return frames[i-1]
    weight = (time - times[i-1]) / (times[i] - times[i-1])
    return blend(frames[i-1], frames[i], weight)


def build_clock(view, source, lock):
    rates = [(q-p)/(b-a) for a, b, p, q in zip(view, view[1:], source, source[1:])]
    slopes = [rates[0]] + [2*a*b/(a+b) for a,b in zip(rates, rates[1:])] + [rates[-1]]
    if lock:
        for edge in lock:
            slopes[view.index(edge)] = 1.
    for i, rate in enumerate(rates):
        magnitude = math.hypot(slopes[i]/rate, slopes[i+1]/rate)
        if magnitude > 3.:
            adjust = 3. / magnitude
            slopes[i] *= adjust
            slopes[i+1] *= adjust

    def resolve(t):
        if lock and lock[0] <= t <= lock[1]:
            return t
        i = bisect_right(view, t) - 1
        if i == len(view) - 1:
            return source[-1]
        duration = view[i+1] - view[i]
        u = (t-view[i])/duration
        return ((2*u**3-3*u**2+1)*source[i] + (u**3-2*u**2+u)*duration*slopes[i]
                +(-2*u**3+3*u**2)*source[i+1] + (u**3-u**2)*duration*slopes[i+1])
    return resolve


def retime(pose, replay, plan, rate):
    source_times, source_poses = pose["times"], pose["points"]
    if len(source_poses) != len(source_times):
        raise ValueError("姿态和时间的数量不同")
    increasing(source_times, "源姿态时间")
    ball = replay["ball"]
    if any(len(row) != 4 for row in ball):
        raise ValueError("回放的 ball 行须为 [t,x,y,z]")
    ball_times = [row[0] for row in ball]
    ball_points = [row[1:] for row in ball]
    increasing(ball_times, "回放球时间")
    view = [a["time"] for a in plan["anchors"]]
    source = [a["sourceTime"] for a in plan["anchors"]]
    if len(view) < 2:
        raise ValueError("至少提供两个对齐锚点")
    increasing(view, "展示锚点")
    increasing(source, "源姿态锚点")
    if source[0] < source_times[0] or source[-1] > source_times[-1]:
        raise ValueError("源锚点超出骨架动作时段")
    begin, end = view[0], plan.get("end", view[-1])
    if not ball_times[0] <= begin < end <= min(view[-1], ball_times[-1]):
        raise ValueError("输出时段超出锚点或球回放")
    lock = plan.get("keepTime")
    hit = pose["hit"]
    release = pose["release"]
    if abs(hit - replay["hit"]) > 0.001 or abs(release - replay["release"]) > 0.001:
        raise ValueError("源姿态与回放的离手或触球时间不同")
    if not lock or len(lock) != 2 or not begin <= lock[0] < hit < lock[1] <= end:
        raise ValueError("keepTime 须给出包含触球的原速时段")
    for edge in lock:
        if edge not in view or source[view.index(edge)] != edge:
            raise ValueError("原速时段的两个边界须为同秒锚点")
    resolve = build_clock(view, source, lock)
    if abs(resolve(release)-release) > 1e-7:
        raise ValueError("离手时间须对齐到原始离手姿态")
    events = [begin, end, hit, release, *view, *(item["time"] for item in replay["bounces"]),
              replay["net"]["time"], replay["apex"]["time"], *plan.get("stages", {}).values()]
    events.extend(t for t in source_times if lock[0] <= t <= lock[1])
    exact = sorted({t for t in events if begin <= t <= end})
    grid = [round(begin+i/rate,9) for i in range(math.ceil((end-begin)*rate))]
    times = sorted(exact+[t for t in grid if all(abs(t-e)>2e-5 for e in exact)])
    frames = []
    for t in times:
        frame = sample(resolve(t), source_times, source_poses, blend_pose).copy()
        frame["ball"] = sample(t, ball_times, ball_points, lerp)
        frames.append(frame)
    return dict(pose, times=times, points=frames, eventClock=plan)


def display_hands(frames, times, release, radius):
    if all({"palm", "palmDirection", "palmNormal"}.issubset(frame) for frame in frames):
        return
    launch=frames[times.index(release)]
    offset=[ball-wrist for ball,wrist in zip(launch["ball"],launch["lw"])]
    offset[2]-=radius
    launch_heading=norm(offset[:2]+[0.])
    for t,frame in zip(times,frames):
        wrist=frame["lw"]
        if t <= release:
            palm=list(frame["ball"])
            palm[2]-=radius
            heading=norm([palm[0]-wrist[0],palm[1]-wrist[1],0.])
        else:
            along=norm([a-b for a,b in zip(wrist,frame["le"])])
            fraction=min(1.,(t-release)/.17)
            weight=fraction*fraction*(3-2*fraction)
            shift=lerp(offset,[x*.075 for x in along],weight)
            palm=[x+y for x,y in zip(wrist,shift)]
            heading=norm(lerp(launch_heading,along,weight))
        up=[0.,0.,1.] if abs(heading[2])<.97 else [0.,1.,0.]
        projected=sum(x*y for x,y in zip(heading,up))
        normal=norm([x-projected*y for x,y in zip(up,heading)])
        frame.update(palm=palm,palmDirection=heading,palmNormal=normal)


def render_payload(motion, replay, plan):
    stages=dict(plan.get("stages", {}))
    required={"tossStart","opening","follow","ready"}
    if not required.issubset(stages):
        raise ValueError("火柴人模板需要 stages 的 tossStart、opening、follow、ready")
    stages["apex"]=replay["apex"]["time"]
    hit=replay["hit"]
    old_times=motion["times"]
    if not all(old_times[0] <= t <= old_times[-1] for t in stages.values()):
        raise ValueError("显示阶段超出演示时段")
    times=sorted([t for t in old_times if abs(t-hit)>2e-5]+[hit])
    ball_times=[row[0] for row in replay["ball"]]
    ball_points=[row[1:] for row in replay["ball"]]
    frames=[]
    for t in times:
        frame=sample(t,old_times,motion["points"],blend_pose).copy()
        frame["ball"]=sample(t,ball_times,ball_points,lerp)
        frames.append(frame)
    parameters=replay["parameters"]
    display_hands(frames,times,replay["release"],parameters["ballRadius"])
    flight={name:replay[name] for name in ("revision","bounces","net","apex","parameters","contact")}
    flight["displayEnd"]=times[-1]
    return dict(times=times,points=frames,hit=hit,release=replay["release"],stages=stages,flight=flight)


def fill_template(template, payload):
    pattern=r'(<script\s+type="application/json"\s+data-motion>)[^<]*(</script>)'
    data=json.dumps(payload,ensure_ascii=False,allow_nan=False,separators=(",",":")).replace("<","\\u003c")
    output,count=re.subn(pattern,lambda match:match[1]+data+match[2],template)
    if count != 1:
        raise ValueError("模板须有一个 data-motion JSON 脚本")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pose", type=Path)
    parser.add_argument("replay", type=Path)
    parser.add_argument("anchors", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--sample-rate", type=int, default=120)
    parser.add_argument("--template", type=Path, help="以随附的火柴人 HTML 为模板输出新片段")
    args = parser.parse_args()
    if not 1 <= args.sample_rate <= 500:
        parser.error("采样率须在 1 到 500 帧/秒之间")
    inputs=[args.pose,args.replay,args.anchors]
    if args.template:
        inputs.append(args.template)
    if args.output.resolve() in {p.resolve() for p in inputs}:
        parser.error("输出文件须与输入分开")
    try:
        pose,replay,plan=map(read,(args.pose,args.replay,args.anchors))
        result = retime(pose,replay,plan,args.sample_rate)
        if args.template:
            payload=render_payload(result,replay,plan)
            output=fill_template(args.template.read_text(encoding="utf-8"),payload)
        else:
            output=json.dumps(result,ensure_ascii=False,allow_nan=False,separators=(",",":"))+"\n"
        args.output.write_text(output,encoding="utf-8")
    except (ValueError, KeyError, IndexError, TypeError, OSError) as exc:
        parser.error(str(exc))
    print(f"已同步 {len(result['times'])} 帧。触球时段保留原时间，球位取自已提供的回放。")


if __name__ == "__main__":
    main()
